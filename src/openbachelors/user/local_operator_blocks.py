"""Turn the quick form of a local operator (stats, talents and skills made of named blocks) into the manual form."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re


LIBRARY = Path("data/custom_operator_blocks.json")
QUICK = ("stats", "body", "talents", "skills")
STATS = {
    "hp": "maxHp", "atk": "atk", "def": "def", "res": "magicResistance", "cost": "cost", "block": "blockCnt",
    "interval": "baseAttackTime", "redeploy": "respawnTime",
}
TALENT_KEYS = {"name", "text", "elite", "numbers", "blocks"}
SKILL_KEYS = {
    "id", "name", "from", "body", "icon", "sp", "start", "duration", "range", "type", "spType", "charges", "text",
    "numbers", "blocks", "swing",
}
# The row of a block-made skill before its own numbers.
BODY_LEVEL = {
    "rangeId": None, "description": "", "skillType": "MANUAL", "durationType": "NONE", "duration": 0.0,
    "spData": {
        "spType": "INCREASE_WITH_TIME", "levelUpCost": None, "maxChargeTime": 1, "spCost": 0, "initSp": 0,
        "increment": 1.0,
    },
    "blackboard": [],
}


def merge(row, changes):
    if not isinstance(changes, dict) or not isinstance(row, (dict, list)):
        return deepcopy(changes)
    for key, value in changes.items():
        if isinstance(row, dict):
            row[key] = merge(row.get(key), value)
        else:
            for index in range(len(row)) if key == "*" else (int(key),):
                row[index] = merge(row[index], value)
    return row


def is_quick(definition):
    return any(key in definition for key in QUICK)


def fingerprint(combat):
    """What ties a built combat bundle to the parts it was built from."""
    return sha256(json.dumps(combat, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _known(given, allowed, place):
    if unknown := sorted(set(given) - set(allowed)):
        raise ValueError(f"{place}：不认识 {'、'.join(unknown)}；可写：{'、'.join(sorted(allowed))}")


def _fill(value, values):
    """A library value with {name} replaced; a key whose whole value comes out empty is left out."""
    if isinstance(value, str):
        if (whole := re.fullmatch(r"\{(\w+)\}", value)) and whole[1] in values:
            return deepcopy(values[whole[1]])
        return re.sub(r"\{(\w+)\}", lambda match: str(values.get(match[1], match[0])), value)
    if isinstance(value, list):
        return [_fill(item, values) for item in value]
    if not isinstance(value, dict):
        return value
    if "$each" in value:
        return [_fill(value["do"], values | {"item": item}) for item in values[value["$each"]]]
    filled = {}
    for key, item in value.items():
        result = _fill(item, values)
        if not (isinstance(item, str) and item.startswith("{") and result in (None, "")):
            filled[_fill(key, values)] = result
    return filled


def _curve(value, place):
    """Ten skill levels from one value, [1, M3], [1, 7, M3] or all ten."""
    if not isinstance(value, list):
        return [value] * 10
    if len(value) == 10:
        return value
    points = {2: (0, 9), 3: (0, 6, 9)}.get(len(value))
    if not points:
        raise ValueError(
            f"{place}：写 1 个数，或 2 个（1级、专三）、3 个（1级、7级、专三）、10 个数；现在是 {len(value)} 个"
        )
    digits = None if all(isinstance(item, int) for item in value) else 2
    result = []
    for level in range(10):
        right = next(index for index in range(1, len(points)) if level <= points[index])
        start, end = points[right - 1], points[right]
        number = value[right - 1] + (value[right] - value[right - 1]) * (level - start) / (end - start)
        result.append(round(number, digits))
    return result


def _elites(value, place):
    """A talent value of elite 0, 1 and 2; null where it is still locked."""
    if not isinstance(value, list):
        return [value] * 3
    if len(value) != 3:
        raise ValueError(f"{place}：写 1 个数，或 3 个（精英0、1、2，未解锁写 null）；现在是 {len(value)} 个")
    return value


def _blocks(entry, context, library, place):
    """The blocks of a talent or skill as (name, parts in this context, parameters)."""
    found, groups = [], {}
    for item in entry.get("blocks", []):
        if not isinstance(item, dict) or len(item) != 1:
            raise ValueError(f"{place}：每个积木单独写成 {{\"名字\": 数值}}")
        (name, given), = item.items()
        block = library["blocks"].get(name)
        if block is None:
            names = "、".join(key for key, row in library["blocks"].items() if context in row)
            raise ValueError(f"{place}：没有名为 {name} 的积木；可用：{names}")
        if context not in block:
            raise ValueError(f"{place}：积木 {name} 只能用在{'技能' if context == 'talent' else '天赋'}里")
        if any(name == other for other, _, _ in found):
            raise ValueError(f"{place}：积木 {name} 写了两次")
        group = block.get("group")
        if group in groups:
            raise ValueError(f"{place}：积木 {groups[group]} 和 {name} 只能选一个")
        if group:
            groups[group] = name
        params = block["params"]
        if not isinstance(given, dict):
            given = {next(iter(params)): given}
        _known(given, params, f"{place} 积木 {name}")
        values = params | given
        if missing := [key for key, value in values.items() if value is None]:
            raise ValueError(f"{place}：积木 {name} 缺少 {'、'.join(missing)}")
        found.append((name, block[context], values))
    return found


def _params(part, params, convert, place):
    """Values for the parts: a number of the blackboard may change by level, one inside a part may not."""
    live = {expression.partition("+")[0] for expression in part.get("blackboard", {}).values()}
    result = {}
    for key, value in params.items():
        if key in live:
            value = max((item for item in convert(value, f"{place}.{key}") if item is not None), default=None)
        elif isinstance(value, list) and any(isinstance(item, (int, float)) for item in value):
            raise ValueError(f"{place}.{key}：这个数写在部件里，只能写一个")
        result[key] = value
    return result


def _text(template, values, place):
    """A talent text with {key} and {key:0%} written out; the client only does that for skills."""
    def number(match):
        if match[1] not in values:
            raise ValueError(f"{place}：说明里的 {{{match[1]}}} 没有对应的数值")
        value, form = values[match[1]], match[2]
        if form is None:
            return f"{value:g}" if isinstance(value, float) else str(value)
        digits = len(form.partition(".")[2].rstrip("%"))
        return f"{value:.{digits}%}" if form.endswith("%") else f"{value:.{digits}f}"

    return re.sub(r"\{([\w@.]+)(?::([^{}]*))?\}", number, template)


def _talent(number, entry, library, common):
    """The character row of one talent, its steps in the character prefab and its buffs on every attack."""
    place = f"天赋 {entry.get('name') or number}"
    _known(entry, TALENT_KEYS, place)
    blocks = _blocks(entry, "talent", library, place)
    board = {key: _elites(value, f"{place} {key}") for key, value in entry.get("numbers", {}).items()}
    given = list(entry.get("numbers", {}).values())
    for name, part, params in blocks:
        for key, param in part.get("blackboard", {}).items():
            if key in board:
                raise ValueError(f"{place}：两处都写了数值 {key}")
            board[key] = _elites(params[param], f"{place} {name}.{param}")
            given.append(params[param])
    first = entry.get("elite", 0)
    elites = [first]
    if any(isinstance(value, list) for value in given):
        elites = [e for e in range(first, 3) if all(values[e] is not None for values in board.values())]

    candidates = []
    for elite in elites:
        names = {}
        for _, _, params in blocks:
            for key, value in params.items():
                names[key] = value[elite] if isinstance(value, list) else value
        names |= {key: values[elite] for key, values in board.items()}
        candidates.append({
            "unlockCondition": {"phase": f"PHASE_{elite}", "level": 1}, "requiredPotentialRank": 0,
            "prefabKey": str(number), "name": entry["name"],
            "description": _text(entry.get("text", ""), names, place), "rangeId": None,
            "blackboard": [{"key": key, "value": values[elite], "valueStr": None} for key, values in board.items()],
            "tokenKey": None, "isHideTalent": False,
        })

    values = common | {"o": f"t_{number}", "n": str(number)}
    steps, passive, attack, index = [], [], [], 0
    for name, part, params in blocks:
        own = values | _params(part, params, _elites, f"{place} {name}")
        if "attach" in part:
            buffs = None if part["attach"] == "keep" else _fill(part["attach"], own)
            steps += _fill(library["parts"]["attach"], own | {"index": index, "buffs": buffs})
            index += 1
        passive += _fill(part.get("passive", []), own)
        attack += _fill(part.get("onAttack", []), own)
    if passive:
        steps += _fill(library["parts"]["passive"], values | {"index": index, "buffs": passive})
    return {"candidates": candidates}, steps, attack


def _find_skill(wanted, skills, hidden, place):
    if wanted in skills and wanted not in hidden:
        return wanted
    found = [key for key, row in skills if key not in hidden and row["levels"][0]["name"] == wanted]
    if len(found) != 1:
        problem = f"叫“{wanted}”的技能有多个，请写编号：{'、'.join(found)}" if found else f"没有官方技能 {wanted}"
        raise ValueError(f"{place}：{problem}")
    return found[0]


def _skill(number, spec, library, skills, hidden, common, manual):
    """The skill table row of one skill and, when it needs a prefab of its own, how to compose that.

    Also the character path and effect of its swing, when one is named.
    """
    place = f"技能 {spec.get('name') or spec.get('from') or number}"
    _known(spec, SKILL_KEYS, place)
    if "id" not in spec:
        raise ValueError(f"{place}：缺少 id")
    if ("from" in spec) == ("body" in spec):
        raise ValueError(f"{place}：from（照抄官方技能）和 body（积木技能）要写一个，也只能写一个")
    blocks = _blocks(spec, "skill", library, place)
    body = None
    if "body" in spec:
        body = library["skillBodies"].get(spec["body"])
        if body is None:
            raise ValueError(f"{place}：body 只能是 {'、'.join(library['skillBodies'])}")
        if missing := [key for key in ("name", "sp") if key not in spec]:
            raise ValueError(f"{place}：积木技能缺少 {'、'.join(missing)}")
        donor = body["donor"]
    else:
        donor = _find_skill(spec["from"], skills, hidden, place)
    for name, part, _ in blocks:
        if "body" in part and spec.get("body") != part["body"]:
            raise ValueError(f"{place}：积木 {name} 要用在 \"body\": \"{part['body']}\" 的技能里")

    official = skills[donor].copy()["levels"]
    prefab = official[0]["prefabId"] or donor
    swing = None
    if "swing" in spec:
        if body or prefab not in library["swings"]:
            raise ValueError(f"{place}：swing 只能用在照抄这些技能时：{'、'.join(library['swings'])}")
        swing = library["swings"][prefab], spec["swing"]
    levels = [deepcopy(official[min(level, len(official) - 1)]) for level in range(10)]
    if body:
        for level in levels:
            level.update(deepcopy(BODY_LEVEL))
    curves = {
        key: _curve(spec[key], f"{place} {key}") for key in ("sp", "start", "duration", "text") if key in spec
    }
    for index, level in enumerate(levels):
        for key, field in (("sp", "spCost"), ("start", "initSp")):
            if key in curves:
                level["spData"][field] = curves[key][index]
        for key, field in (("spType", "spType"), ("charges", "maxChargeTime")):
            if key in spec:
                level["spData"][field] = spec[key]
        for key, field in (("name", "name"), ("range", "rangeId"), ("type", "skillType")):
            if key in spec:
                level[field] = spec[key]
        for key, field in (("duration", "duration"), ("text", "description")):
            if key in curves:
                level[field] = curves[key][index]

    board = {
        library["aliases"].get(key, key): _curve(value, f"{place} {key}")
        for key, value in spec.get("numbers", {}).items()
    }
    own = {entry["key"] for entry in official[0]["blackboard"]}
    # Nothing reads a misspelt number; one added for hand-written parts is allowed.
    if not body and spec["id"] not in manual and (unknown := sorted(set(board) - own)):
        raise ValueError(f"{place}：所抄的技能没有数值 {'、'.join(unknown)}；它有：{'、'.join(sorted(own))}")
    taken = set(board) if body else set(board) | own
    for name, part, params in blocks:
        for key, expression in part.get("blackboard", {}).items():
            if key in taken:
                problem = "两处都写了" if body or key in board else "所抄的技能本来就有，请用 numbers 改"
                raise ValueError(f"{place}：积木 {name} 的数值 {key} {problem}")
            taken.add(key)
            param, _, extra = expression.partition("+")
            values = _curve(params[param], f"{place} {name}.{param}")
            if extra == "duration":
                values = [value + level["duration"] for value, level in zip(values, levels)]
            board[key] = values
    for index, level in enumerate(levels):
        entries = {entry["key"]: entry for entry in level["blackboard"]}
        for key, values in board.items():
            entry = entries.setdefault(key, {"key": key})
            text = isinstance(values[index], str)
            entry.update(value=0.0 if text else values[index], valueStr=values[index] if text else None)
        level["blackboard"] = list(entries.values())

    sid = spec["id"]
    composed = body or sid in manual or any(set(part) - {"blackboard", "body"} for _, part, _ in blocks)
    for level in levels:
        level["prefabId"] = sid if composed else level["prefabId"] or donor
    row = {"base": donor, "set": {"levels": levels}}
    if "icon" in spec:
        row["set"]["iconId"] = spec["icon"]
    if not composed:
        return row, None, {}, swing

    values = common | {"o": f"s_{number}", "range": levels[0]["rangeId"]}
    steps = deepcopy(body["steps"]) if body else []
    buffs = {"during": [], "onStart": [], "onCast": []}
    actions, effects = [], {}
    for name, part, params in blocks:
        own = values | _fill(_params(part, params, _curve, f"{place} {name}"), values)
        steps += _fill(part.get("main", []), own)
        for moment, rows in buffs.items():
            rows += _fill(part.get(moment, []), own)
        actions += _fill(part.get("actions", []), own)
        effects |= _fill(part.get("effects", {}), own)
    if body and body.get("during") == "replace":
        during = buffs["during"] or [_fill(body["idle"], values)]
        steps.append({"set": {"ActiveBuffAbility": {"_buffs": during}}})
    else:
        buffs["onCast"] = buffs["during"] + buffs["onCast"]
    for event, moment in ((2, "onStart"), (4, "onCast")):
        if buffs[moment]:
            steps.append(_fill(library["parts"]["buffToOwner"], {"event": event, "buffs": buffs[moment]}))
    for action in actions:
        steps += _fill(library["parts"]["action"], action)
    settings = deepcopy(body["castSkill"]) if body else {}
    if actions:
        settings["_extraAbilities"] = [
            {"$ref": action["name"], "component": "InstantActionToOwnerAbility"} for action in actions
        ]
    if settings:
        steps.append({"set": {"CastSkill": settings}})
    return row, {"from": "battle/prefabs/[uc]skills/" + prefab, "steps": steps}, effects, swing


def _stats(stats, base):
    """phases and favorKeyFrames changes of the character row."""
    _known(stats, set(STATS) | {"range", "trust"}, "stats")
    count = len(base["phases"])

    def phases(key):
        value = stats[key]
        if not isinstance(value, list):
            return [value] * count
        if len(value) != count:
            raise ValueError(f"stats.{key}：基础干员有 {count} 个精英阶段，这里写了 {len(value)} 个")
        return value

    changes = {}
    for index in range(count):
        frames = [{}, {}]
        for key, field in STATS.items():
            if key not in stats:
                continue
            value = phases(key)[index]
            pair = value if isinstance(value, list) else [value, value]
            if len(pair) != 2:
                raise ValueError(f"stats.{key}：每个精英阶段写一个数，或 [1级, 满级]")
            for frame, number in zip(frames, pair):
                frame[field] = number
        phase = {"attributesKeyFrames": {str(number): {"data": data} for number, data in enumerate(frames)}}
        if "range" in stats:
            phase["rangeId"] = phases("range")[index]
        changes[str(index)] = phase
    character = {"phases": changes}
    if "trust" in stats:
        _known(stats["trust"], ("hp", "atk", "def"), "stats.trust")
        data = {"maxHp": 0, "atk": 0, "def": 0} | {STATS[key]: value for key, value in stats["trust"].items()}
        character["favorKeyFrames"] = {"1": {"data": data}}
    return character


def expand(definition, characters, skills, hidden=()):
    """The same operator written by hand: character changes, table rows and combat steps."""
    library = json.loads(LIBRARY.read_text("utf-8"))
    key, base_id = definition["id"], definition["base"]
    base = characters[base_id].copy()
    common = {"p": key.split("_", 2)[2], "base": base_id}
    manual = deepcopy(definition.get("combat", {}))

    talents = definition.get("talents", [])
    needs_body = any(entry.get("blocks") for entry in talents)
    needs_body = needs_body or any("swing" in spec for spec in definition.get("skills", []))
    body_name = definition.get("body") or ("base" if needs_body else None)
    body = None
    if body_name:
        body = library["bodies"].get(body_name)
        if body is None:
            raise ValueError(f"body 只能是 {'、'.join(library['bodies'])}")
    common["talents"] = (body or {}).get("talents")

    rows, talent_steps, attack = [], [], []
    for number, entry in enumerate(talents, 1):
        row, steps, buffs = _talent(number, entry, library, common)
        rows.append(row)
        talent_steps += steps
        attack += buffs

    character = deepcopy(body.get("character", {})) if body else {}
    if "stats" in definition:
        character = merge(character, _stats(definition["stats"], base))
    if "talents" in definition:
        character["talents"] = rows

    skill_rows, composed, effects, swings = {}, {}, {}, []
    if "skills" in definition:
        slots = base["skills"]
        if len(definition["skills"]) > len(slots):
            raise ValueError(f"基础干员只有 {len(slots)} 个技能位置")
        character["skills"] = []
        for number, spec in enumerate(definition["skills"], 1):
            row, prefab, extra, swing = _skill(
                number, spec, library, skills, hidden, common, manual.get("skills", {})
            )
            skill_rows[spec["id"]] = row
            character["skills"].append(slots[number - 1] | {"skillId": spec["id"]})
            if prefab:
                composed[spec["id"]] = prefab
            effects |= extra
            if swing:
                swings.append(swing)

    generated = {}
    if body:
        steps = []
        if body_name == "base":
            # The base's own objects of a talent which blocks replace, or which she no longer has.
            for index, talent in enumerate(base["talents"] or []):
                if "talents" in definition and (index >= len(talents) or talents[index].get("blocks")):
                    steps.append({"at": f"@talent:{talent['candidates'][0]['prefabKey']}", "remove": True})
        for step in body["steps"]:
            if step.get("slot") == "talents":
                steps += talent_steps
            elif step.get("slot") == "onAttack":
                if buffs := attack + _fill(step.get("also", []), common):
                    part = _fill(library["parts"]["buffToOwner"], {"event": 4, "buffs": buffs})
                    steps.append({"at": step["at"]} | part)
            else:
                steps.append(_fill(step, common))
        for path, effect in swings:
            step = next((row for row in steps if row.get("at") == path and "UberEffectEmitter" in row.get("set", {})),
                        None)
            if step is None:
                step = {"at": path, "set": {"UberEffectEmitter": {}}}
                steps.append(step)
            step["set"]["UberEffectEmitter"]["_castEffects"] = [
                {"$effect": effect, "_oneshot": 1, "_startEvent": 4}
            ]
        generated["character"] = {"from": _fill(body["from"], common), "steps": steps}

    def joined(own, added):
        # Steps written by hand follow those of the blocks.
        return {"from": added.get("from", own["from"]), "steps": own["steps"] + added.get("steps", [])}

    combat = manual
    if "character" in generated:
        combat["character"] = joined(generated["character"], manual.get("character", {}))
    if composed:
        others = manual.get("skills", {})
        combat["skills"] = others | {name: joined(spec, others.get(name, {})) for name, spec in composed.items()}
    if effects:
        if clash := sorted(effects.keys() & manual.get("effects", {}).keys()):
            raise ValueError(f"combat.effects.{clash[0]}：积木已经用了这个名字")
        combat["effects"] = effects | manual.get("effects", {})
    if "character" in combat:
        for index in range(len(base["phases"])):
            character = merge(character, {"phases": {str(index): {"characterPrefabKey": key}}})

    tables = deepcopy(definition.get("rows", {}))
    for name, row in skill_rows.items():
        written = tables.setdefault("skill", {}).get(name)
        if written and "base" in written:
            continue
        if written:
            row["set"] = merge(row["set"], written.get("set", {}))
        tables["skill"][name] = row

    result = {name: value for name, value in definition.items() if name not in QUICK}
    result["character"] = merge(character, definition.get("character", {}))
    if tables:
        result["rows"] = tables
    if combat:
        result["combat"] = combat
    return result
