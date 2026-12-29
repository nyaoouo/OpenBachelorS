"""Register the local operator folders and expose the ones the publication in play carries."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re

from ..const.filepath import (
    CHARACTER_TABLE, CHARWORD_TABLE, CHAR_PATCH_TABLE, HANDBOOK_INFO_TABLE, RES_EXCEL_DIRPATH, SKIN_TABLE,
)
from ..util.helper import get_char_num_id
from . import local_operator_blocks
from .local_operator_blocks import merge


ROOT = Path("admin_data/custom_operators")
SHIPPED = Path("data/custom_operators")
# Publication settings: the switches saved by the admin page, and the digest of each operator's definition.
CHOICES = "customOperators"
DIGESTS = "customOperatorFiles"
OWNED = "opening_local_operator"
STAND_IN = "opening_local_operator_stand_in"
ROWS = {"skill": (RES_EXCEL_DIRPATH + "skill_table.json", "skills", "skillId")}
# The hub through which the client finds the card named by each of these skin fields.
CARD_HUBS = {"avatarId": "arts/charavatars/avatar_hub", "portraitId": "arts/charportraits/portraits_hub"}


@dataclass
class Operator:
    folder: Path
    building: bool
    rows: dict
    bundles: list
    # Her ids -> those of the base operator, who takes her place in runs and records while she is withdrawn.
    stand_in: dict
    # Skin fields her own images took over -> the values they had before.
    borrowed: dict
    # On without a saved switch: "enabled": true in operator.json.
    default: bool
    digest: str

    def server_rows(self, tables):
        yield tables[CHARACTER_TABLE].json_obj, self.rows["character"]["characters"]
        for table, path in (("skin", SKIN_TABLE), ("handbook_info", HANDBOOK_INFO_TABLE), ("charword", CHARWORD_TABLE)):
            for name, additions in self.rows.get(table, {}).items():
                if name == "voiceLangDict":
                    # The client model lists an enum-keyed dictionary as pairs, the server's JSON as an object.
                    additions = {
                        key: row | {"dict": {pair["key"]: pair["value"] for pair in row["dict"]}}
                        for key, row in additions.items()
                    }
                yield tables[path][name].json_obj, additions
        for table, (path, collection, _) in ROWS.items():
            if table in self.rows:
                yield tables[path].json_obj, self.rows[table][collection]


class Registry(dict):
    """The operators exposed in the server tables; `configured` holds every valid folder, on or off."""

    def __init__(self, tables):
        super().__init__()
        self.tables = tables
        self.configured, self.issues, self.settings = {}, {}, {}
        # Called after the exposed operators changed, to drop what was derived from the tables.
        self.watchers = []

    def rescan(self):
        """Read the folders again; the server tables change at the next select."""
        # Ids which the exposed operators put into the tables themselves.
        hidden = {name for operator in self.values() for name in operator.stand_in}
        found, issues, claimed = {}, {}, set()
        for root in (ROOT, SHIPPED):
            for path in sorted(root.glob("*/operator.json")):
                try:
                    source = path.read_bytes()
                    definition = json.loads(source)
                    key = definition["id"]
                    # A user's folder wins over the shipped one of the same id, also while it is faulty.
                    if root == SHIPPED and key in claimed:
                        continue
                    if root == ROOT:
                        claimed.add(key)
                    operator = _read(path.parent, source, definition, self.tables, hidden, found.values())
                except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
                    issues[path.parent] = f"找不到 {error}" if isinstance(error, KeyError) else str(error)
                    continue
                previous = self.configured.get(key)
                unchanged = previous and (previous.folder, previous.digest) == (operator.folder, operator.digest)
                found[key] = previous if unchanged else operator
        self.configured, self.issues = found, issues

    def on(self, settings):
        """The operators switched on under these publication settings."""
        choices = settings.get(CHOICES, {})
        return {key: operator for key, operator in self.configured.items() if choices.get(key, operator.default)}

    def in_use(self, publication):
        """Whether profiles may own a local operator under this publication."""
        settings = publication.settings if publication else {}
        return bool(settings.get("customOperatorIds") or self.on(settings))

    def select(self, publication):
        """Expose only rows present in the publication selected for play."""
        self.settings = publication.settings if publication else {}
        digests, wanted = self.settings.get(DIGESTS, {}), {}
        for key in self.settings.get("customOperatorIds", ()):
            operator = self.configured.get(key)
            # A changed or removed folder keeps serving what was published until a rebuild replaces it.
            if key in self and (operator is None or operator.digest != digests.get(key)):
                operator = self[key]
            if operator is not None:
                wanted[key] = operator
        self.expose(wanted)

    def expose(self, wanted):
        gone = [key for key, operator in self.items() if wanted.get(key) is not operator]
        new = [key for key, operator in wanted.items() if self.get(key) is not operator]
        if not gone and not new:
            return
        # Removals first: a newcomer can take over the number of one which leaves.
        for key in gone:
            for target, additions in self.pop(key).server_rows(self.tables):
                for name in additions:
                    del target[name]
        for key in new:
            self[key] = wanted[key]
            for target, additions in wanted[key].server_rows(self.tables):
                target.update(additions)
        for watcher in self.watchers:
            watcher()

    def overview_items(self):
        for folder, error in self.issues.items():
            yield {"id": f"custom-operator:{folder.name}", "state": "off", "reason": f"本地干员 {folder.name}：{error}"}
        for key in self.on(self.settings).keys() - self.keys():
            folder = self.configured[key].folder.name
            yield {"id": f"custom-operator:{folder}", "state": "off", "reason": f"当前资源未包含本地干员 {folder}。"}


def _section(title, content):
    direct = isinstance(content, str)
    story = {
        "storyText": content if direct else content["text"], "unLockType": "DIRECT" if direct else "FAVOR",
        "unLockParam": "" if direct else str(content["trust"]), "showType": "DIRECT", "showParam": "",
        "unLockString": "", "patchIdList": None,
    }
    return {"stories": [story], "storyTitle": title, "unLockorNot": True}


def _voice(key, base, voice, words):
    """charword_table rows of the lines given, each made from the base's line of the same title."""
    lines = {}
    for title, line in (voice.get("lines") or {}).items():
        line = {"text": line} if isinstance(line, str) else line or {}
        if line.get("text") or line.get("audio"):
            lines[title] = line
    if not lines:
        return {}
    source = {row["voiceTitle"]: row for _, row in words if row["wordKey"] == base}
    rows = {}
    for title, line in lines.items():
        if title not in source:
            raise ValueError(f"基础干员没有语音“{title}”")
        row = source[title].copy()
        name, asset = f"{key}_{row['voiceId']}", f"{key}/{row['voiceId']}"
        row.update(charWordId=name, wordKey=key, charId=key, voiceText=line.get("text") or "", voiceAsset=asset)
        rows[name] = row
    language = voice.get("language") or "CN_MANDARIN"
    info = {
        "wordkey": key, "voiceLangType": language, "cvName": [voice["cv"]] if voice.get("cv") else [],
        "voicePath": None,
    }
    return {
        "charWords": rows,
        "voiceLangDict": {key: {"wordkeys": [key], "charId": key, "dict": [{"key": language, "value": info}]}},
        "charDefaultTypeDict": {key: language},
    }


def _read(folder, source, definition, tables, hidden, others):
    from ..resource import table_data

    key, base = definition["id"], definition["base"]
    if not re.fullmatch(r"char_90[0-9]{4}_[a-zA-Z0-9_]+", key):
        raise ValueError("干员编号须在 900000 至 909999 之间")
    chars, skins = tables[CHARACTER_TABLE], tables[SKIN_TABLE]
    number = get_char_num_id(key)
    taken = [(k, row) for k, row in chars if k not in hidden]
    taken += [item for other in others for item in other.rows["character"]["characters"].items()]
    for rows in (taken, tables[CHAR_PATCH_TABLE]["patchChars"]):
        if any(k.startswith("char_") and get_char_num_id(k) == number for k, _ in rows):
            raise ValueError(f"干员编号 {number} 重复")
    if not base.startswith("char_") or base in hidden or chars[base]["isNotObtainable"]:
        raise ValueError("基础干员无效")
    index = folder / "bundles.json"
    listed = index.read_bytes() if index.exists() else b"[]"
    bundles = json.loads(listed)
    if local_operator_blocks.is_quick(definition):
        definition = local_operator_blocks.expand(definition, chars, tables[ROWS["skill"][0]], hidden)
        # The library and the official rows are part of a quick definition.
        source = json.dumps(definition, sort_keys=True).encode()
        combat = definition.get("combat")
        if combat and local_operator_blocks.fingerprint(combat) not in [entry.get("parts") for entry in bundles]:
            raise ValueError("战斗部件还没有按现在的积木打包，请运行 kit.py build")
    char = merge(chars[base].copy(), {"sortIndex": number} | definition.get("character", {}))
    if any(other["sortIndex"] == char["sortIndex"] for _, other in taken):
        raise ValueError("干员排序编号重复")
    char.update(classicPotentialItemId=None, potentialItemId=None, canUseGeneralPotentialItem=False,
                maxPotentialLevel=0, potentialRanks=[])
    skin_id, base_skin = key + "#1", skins["buildinEvolveMap"][base]["0"]
    stand_in = {key: base, skin_id: base_skin}
    # A voice or template id of the base's skin would bring back the base's own lines.
    skin = merge(skins["charSkins"][base_skin].copy() | {"voiceId": None, "tmplId": None}, definition.get("skin", {}))
    skin.update(charId=key, skinId=skin_id)
    for entry in bundles:
        entry["member"] = (folder / entry["file"]).read_bytes()
        if sha256(entry["member"]).hexdigest() != entry["sha256"]:
            raise ValueError(f"{entry['file']} 与记录的校验值不符")
    # Her own images and building figure take the place of whatever the skin row named.
    addresses, borrowed = {address["address"] for entry in bundles for address in entry["addresses"]}, {}
    for field, name, directory in (
        ("avatarId", key, "arts/charavatars/"), ("portraitId", f"{key}_1", "arts/charportraits/"),
        ("illustId", f"illust_{key}_own", f"arts/characters/{key}/"),
        ("buildingId", key, "building/vault/characters/build_"),
    ):
        if (directory + name).lower() in addresses:
            borrowed[field], skin[field] = skin.get(field), name
    rows = {
        "character": {"characters": {key: char}},
        "skin": {"charSkins": {skin_id: skin}, "buildinEvolveMap": {key: {"0": skin_id, "2": skin_id}}},
    }
    if "handbook" in definition:
        book = tables[HANDBOOK_INFO_TABLE]["handbookDict"][base].copy()
        sections = [_section(title, text) for title, text in definition["handbook"].items()]
        book.update(charID=key, storyTextAudio=sections, handbookAvgList=[])
        rows["handbook_info"] = {"handbookDict": {key: book}}
    if words := _voice(key, base, definition.get("voice") or {}, tables[CHARWORD_TABLE]["charWords"]):
        rows["charword"] = words
    for table, copies in definition.get("rows", {}).items():
        path, collection, field = ROWS[table]
        official, additions = tables[path], {}
        for name, spec in copies.items():
            if name in official and name not in hidden or any(name in other.stand_in for other in others):
                raise ValueError(f"{table} 编号 {name} 重复")
            row = official[spec["base"]].copy()
            if table == "skill":
                row["iconId"] = row["iconId"] or spec["base"]
            additions[name] = merge(row, spec.get("set", {})) | {field: name}
            stand_in[name] = spec["base"]
        if additions:
            rows[table] = {collection: additions}
    # The base lacks her own skills, whatever row they were copied from: her stand-in takes the skill of the same slot.
    for own, theirs in zip(char["skills"], chars[base].copy()["skills"]):
        if own["skillId"] in rows.get("skill", {}).get("skills", {}):
            stand_in[own["skillId"]] = theirs["skillId"]
    for table, data in rows.items():
        decoded = table_data.decode(table_data.encode(data, table), table)
        rows[table] = {k: decoded[k] for k in data}
    return Operator(
        folder, definition.get("building") is True, rows, bundles, stand_in, borrowed,
        definition.get("enabled") is True, sha256(source + listed).hexdigest(),
    )


def register(tables):
    registry = Registry(tables)
    registry.rescan()
    # Until a publication is selected, the folders which are on by themselves.
    registry.expose({key: operator for key, operator in registry.configured.items() if operator.default})
    return registry


def remove_dex(view, char_id, inst_id):
    dex = view["dexNav"]
    if char_id in dex["character"]:
        del dex["character"][char_id]
    for _, members in dex["teamV2"]:
        if inst_id in members:
            del members[inst_id]


def _is_place_of(row, inst_id):
    return isinstance(row, dict) and str(row.get("charInstId")) == inst_id


def replace_operator(value, inst_id, names=()):
    """Empty the squad places of one roster operator and exchange the ids in `names`, in place."""
    if isinstance(value, dict):
        for key, child in value.items():
            # The rows of a running game carry its own numbers.
            number = None if key == "current" else inst_id
            if key == "relation" and number and child == number:
                child = ""
            elif isinstance(child, list):
                # Squads of a fixed length keep the empty place.
                child = [None if _is_place_of(row, number) else row for row in child
                         if key == "slots" or not _is_place_of(row, number)]
            value[key] = replace_operator(child, number, names)
    elif isinstance(value, list):
        value[:] = [replace_operator(child, inst_id, names) for child in value]
    elif isinstance(value, str) and value in names:
        return names[value]
    return value


def replace_in_profile(deltas, extra, inst_id, names):
    """The same in the saved squads, runs and records; `names` is empty for an official operator."""
    from ..admin.mail import ADMIN_MAIL_KEY
    from ..modes.sandbox_perm.withdrawn import forget_in_profile, is_roster_state
    from ..quest.stage import BATTLE_ATTEMPT_KEY

    # Her mail waits for her, and a battle she is in settles as it was started.
    kept = {OWNED, STAND_IN, ADMIN_MAIL_KEY, BATTLE_ATTEMPT_KEY}
    for delta in deltas:
        replace_operator(delta, inst_id, names)
    for key, state in extra.items():
        # Other states also number the members of runs from 1, like the first official operators.
        if key not in kept and (names or is_roster_state(key)):
            replace_operator(state, inst_id, names)
    forget_in_profile(deltas, extra, inst_id)


def sync_owned(player_data, timestamp):
    """Keep inactive operators in private save metadata, outside the client roster."""
    extra = player_data.extra_save.save_obj
    if not extra.get(OWNED):
        return False
    from ..admin.players import clear_building, clear_profile_references
    from ..util.const_json_loader import const_json_loader
    from .template import building_operator, record_opening_operator_groups

    active = const_json_loader.local_operator
    chars = player_data["troop"]["chars"]
    groups = player_data["troop"]["charGroup"]
    building = player_data["building"]
    dex = player_data["dexNav"]
    changed = False
    # Vacate a shared numeric slot before restoring another definition in it.
    for char_id, stored in extra[OWNED].items():
        if stored or char_id in active:
            continue
        inst_id = str(get_char_num_id(char_id))
        if inst_id not in chars or chars[inst_id]["charId"] != char_id:
            continue
        stored.update(char=chars[inst_id].copy(), group=groups[char_id].copy(), dex=dex["character"][char_id].copy())
        del chars[inst_id]
        clear_profile_references(player_data, extra, inst_id, char_id)
        remove_dex(player_data, char_id, inst_id)
        deltas = (player_data.sav_delta_json.modified_dict, player_data.sav_pending_delta_json.modified_dict)
        replace_in_profile(deltas, extra, inst_id, extra.get(STAND_IN, {}).get(char_id, {}))
        changed = True

    for char_id, stored in extra[OWNED].items():
        if char_id not in active:
            continue
        # The folder can be gone by the time she is withdrawn.
        if extra.setdefault(STAND_IN, {}).get(char_id) != active[char_id].stand_in:
            extra[STAND_IN][char_id] = active[char_id].stand_in.copy()
            changed = True
        inst_id = str(get_char_num_id(char_id))
        if stored and inst_id not in chars:
            chars[inst_id] = stored["char"]
            groups[char_id] = stored["group"]
            dex["character"][char_id] = stored["dex"]
            record_opening_operator_groups(dex, inst_id, const_json_loader[CHARACTER_TABLE][char_id])
            stored.clear()
            changed = True
        if inst_id not in chars or chars[inst_id]["charId"] != char_id:
            continue
        if active[char_id].building and inst_id not in building["chars"]:
            building["chars"][inst_id] = building_operator(char_id, timestamp)
            changed = True
        elif not active[char_id].building and inst_id in building["chars"]:
            clear_building(building, extra, inst_id)
            changed = True
    return changed
