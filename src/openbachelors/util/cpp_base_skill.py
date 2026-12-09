# SPDX-License-Identifier: AGPL-3.0-only
# Derived from SaionjiReisaki/cpp-data-worker @ c705d5606c3f6331a6f57976f17fe3492611c5c2,
# src/arknights-base-skill-effects.ts; ported from TypeScript to Python.
import re
import unicodedata
from functools import lru_cache

from .cpp_tables import _array, _boolean, _enum, _Invalid, _number, _object, _string, _union

# Base skill texts are parsed from zh_CN only, into effects that name their nouns by reference.


@lru_cache(maxsize=None)
def _rx(source: str) -> re.Pattern:
    """Compile a JavaScript regex source: `.` and `$` keep their JavaScript meaning, `\\d` is ASCII."""
    out = []
    in_class = False
    i = 0
    while i < len(source):
        ch = source[i]
        if ch == "\\":
            out.append(source[i : i + 2])
            i += 2
            continue
        if in_class:
            in_class = ch != "]"
        elif ch == "[":
            in_class = True
        elif ch == ".":
            ch = "[^\\n\\r\\u2028\\u2029]"
        elif ch == "$":
            ch = "\\Z"
        out.append(ch)
        i += 1
    return re.compile("".join(out), re.ASCII)


def _match(source: str, text: str):
    return _rx(source).match(text)


# ---------------------------------------------------------------------------------------------------------------
# Output schema (zod's Effect and what it is built from)


def _literal(expected):
    def parse(value):
        if value == expected and type(value) is type(expected):
            return value
        raise _Invalid("Invalid literal value")

    return parse


def _discriminated(key, options):
    def parse(value):
        if not isinstance(value, dict):
            raise _Invalid("Expected object")
        option = options.get(value.get(key)) if isinstance(value.get(key), str) else None
        if option is None:
            raise _Invalid("Invalid discriminator value", [key])
        return option(value)

    return parse


METRIC = _enum(
    "prod", "order", "charge", "clue", "contact", "train", "byprod", "recycle", "cap", "olimit", "cost", "recover"
)
WORD = _enum(
    "exp", "gold", "originium", "chip", "eliteMaterial", "skillSummary", "buildingMaterial", "anyMaterial",
    "sameRoomOthers", "emptyOrder", "hireSlot", "droneCap", "clue.penguin", "clue.karlan", "clue.rhodes",
    "prof.PIONEER", "prof.WARRIOR", "prof.TANK", "prof.SNIPER", "prof.CASTER", "prof.MEDIC", "prof.SUPPORT",
    "prof.SPECIAL",
)
_NOUN = _union(
    _object({"ref": _string, "text": _string}),
    _object({"room": _string}),
    _object({"word": WORD}),
)
_NOUNS = _array(_NOUN)
_TARGET = _union(
    _enum("self", "room", "one", "allDorms", "elsewhere"),
    _object({"all": _string}),
    _object({"at": _string}),
)
_EACH = _object(
    {"n": _number, "unit": _enum("op", "room", "level", "point", "line", "slot"), "what": _NOUNS}
)
_NOTE = _enum(
    "missingClue", "missingClueExchange", "ownedClue", "clueOf", "goldOrderUp", "fixedOrder", "goldPerOrder",
    "noMoodCost", "noMoodCostFor", "byproductIs", "lessGold",
)

_LEAVES = {
    "flat": _object(
        {"k": _literal("flat"), "m": METRIC, "v": _number, "of": _NOUNS, "to": _TARGET}, optional=("of", "to")
    ),
    "ramp": _object({"k": _literal("ramp"), "m": METRIC, "v0": _number, "v1": _number}),
    "per": _object(
        {
            "k": _literal("per"),
            "m": METRIC,
            "v": _number,
            "each": _EACH,
            "of": _NOUNS,
            "maxCount": _number,
            "maxValue": _number,
        },
        optional=("of", "maxCount", "maxValue"),
    ),
    "zero": _object({"k": _literal("zero"), "m": METRIC}),
    "res": _object({"k": _literal("res"), "what": _NOUN, "v": _number, "each": _EACH}, optional=("each",)),
    "conv": _object(
        {"k": _literal("conv"), "from": _NOUN, "fromN": _number, "to": _NOUN, "toN": _number}
    ),
    "note": _object({"k": _literal("note"), "note": _NOTE, "what": _NOUNS, "v": _number}, optional=("what", "v")),
}
_LEAF = _discriminated("k", _LEAVES)

_COND = _discriminated(
    "c",
    {
        "with": _object({"c": _literal("with"), "who": _NOUNS, "group": _boolean}),
        "at": _object(
            {
                "c": _literal("at"),
                "who": _NOUNS,
                "where": _union(_NOUN, _enum("base", "work", "here")),
                "min": _number,
            },
            optional=("min",),
        ),
        "mastery": _object({"c": _literal("mastery"), "level": _number}),
        "trainee": _object({"c": _literal("trainee"), "who": _NOUNS}),
        "alone": _object({"c": _literal("alone")}),
        "mood": _object({"c": _literal("mood"), "op": _enum(">", "<"), "v": _number}),
        "moodGap": _object({"c": _literal("moodGap"), "v": _number}),
        "hours": _object({"c": _literal("hours"), "v": _number}),
        "dormOthers": _object({"c": _literal("dormOthers")}),
        "recipeMood": _object(
            {"c": _literal("recipeMood"), "v": _number, "orMore": _boolean}, optional=("orMore",)
        ),
    },
)

EFFECT = _discriminated(
    "k",
    {
        **_LEAVES,
        "if": _object({"k": _literal("if"), "when": _COND, "then": _array(_LEAF)}),
    },
)

# ---------------------------------------------------------------------------------------------------------------
# Nouns


class NounTables:
    def __init__(self, terms, chars, rooms, items, branches) -> None:
        self.terms = terms
        self.chars = chars
        self.rooms = rooms
        self.items = items
        self.branches = branches


_ARRAY_INDEX = re.compile(r"(?:0|[1-9][0-9]*)\Z")


def js_entries(obj: dict) -> list:
    """Object.entries order: array-index keys ascending, then the rest in insertion order."""
    index = [(k, v) for k, v in obj.items() if _ARRAY_INDEX.match(k) and int(k) < 2**32 - 1]
    index.sort(key=lambda kv: int(kv[0]))
    rest = [(k, v) for k, v in obj.items() if not (_ARRAY_INDEX.match(k) and int(k) < 2**32 - 1)]
    return index + rest


def noun_tables(building_data, character_table, gamedata_const, item_table, uniequip_table) -> NounTables:
    terms_dict = js_entries(gamedata_const["termDescriptionDict"])
    term_count: dict = {}
    for _, term in terms_dict:
        term_count[term["termName"]] = term_count.get(term["termName"], 0) + 1
    terms = {term["termName"]: term_id for term_id, term in terms_dict if term_count[term["termName"]] == 1}

    chars: dict = {}
    for char_id, char in js_entries(character_table):
        if char_id.startswith("char_") and char["name"] not in chars:
            chars[char["name"]] = char_id

    # The texts also say 人力办公室 for 办公室 and 中枢 for 控制中枢.
    rooms = {"人力办公室": "HIRE", "中枢": "CONTROL"}
    for room_type, room in js_entries(building_data["rooms"]):
        rooms[room["name"]] = room_type

    items: dict = {}
    for item_id, item in js_entries(item_table["items"]):
        if item["name"] not in items:
            items[item["name"]] = item_id

    branches = {}
    for branch_id, branch in js_entries(uniequip_table["subProfDict"]):
        branches[branch["subProfessionName"]] = branch_id

    return NounTables(terms, chars, rooms, items, branches)


_WORDS = {
    "作战记录": "exp",
    "贵金属": "gold",
    "赤金": "gold",
    "源石": "originium",
    "芯片": "chip",
    "精英材料": "eliteMaterial",
    "技巧概要": "skillSummary",
    "基建材料": "buildingMaterial",
    "任意材料": "anyMaterial",
    "任意类材料": "anyMaterial",
    "招募位": "hireSlot",
    "无人机上限": "droneCap",
    "企鹅物流": "clue.penguin",
    "喀兰贸易": "clue.karlan",
    "罗德岛制药": "clue.rhodes",
    "先锋": "prof.PIONEER",
    "近卫": "prof.WARRIOR",
    "重装": "prof.TANK",
    "狙击": "prof.SNIPER",
    "术师": "prof.CASTER",
    "医疗": "prof.MEDIC",
    "辅助": "prof.SUPPORT",
    "特种": "prof.SPECIAL",
}


class _Unrecognized(Exception):
    pass


class _Run:
    """The parse state of one description (the worker's State and Run)."""

    def __init__(self, room: str, nouns: NounTables, marked: dict) -> None:
        self.room = room
        self.nouns = nouns
        self.marked = marked
        self.clauses: list = []
        self.i = 0
        self.of = None
        self.out: list = []


def _lookup(s: str, st: _Run, words_first: bool):
    forms = [s]
    bare = _rx(r"(?:干员|成员)$").sub("", _rx(r"^(?:其他|除自身以外的)").sub("", s, count=1), count=1)
    if bare != s:
        forms.append(bare)
    material = _rx(r"类?材料$").sub("", bare, count=1)
    if material != bare and material:
        forms.append(material)

    for form in forms:
        if words_first and form in _WORDS:
            return {"word": _WORDS[form]}
        marked = st.marked.get(form)
        if marked is None:
            marked = st.marked.get(form + "干员")
        if marked:
            return {"ref": "term:" + marked, "text": form}
        term = st.nouns.terms.get(form)
        if term:
            return {"ref": "term:" + term, "text": form}
        char = st.nouns.chars.get(form)
        if char:
            return {"ref": "char:" + char, "text": form}
        room_type = st.nouns.rooms.get(form)
        if room_type:
            return {"room": room_type}
        item = st.nouns.items.get(form)
        if item:
            return {"ref": "item:" + item, "text": form}
        branch = st.nouns.branches.get(form)
        if branch:
            return {"ref": "branch:" + branch, "text": form}
        if form in _WORDS:
            return {"word": _WORDS[form]}
    return None


def _nouns(s: str, st: _Run, words_first: bool = False) -> list:
    """One noun, or several joined by 与, 或, 、 or /; each has to be found."""
    one = _lookup(s, st, words_first)
    if one:
        return [one]
    parts = _rx(r"与|或|、|\/|和").split(s)
    if len(parts) < 2:
        raise _Unrecognized(s)
    out = []
    for part in parts:
        noun = _lookup(part, st, words_first)
        if not noun:
            raise _Unrecognized(part)
        out.append(noun)
    return out


def _resource_noun(s: str, st: _Run) -> dict:
    found = _nouns(s, st)
    if len(found) != 1:
        raise _Unrecognized(s)
    return found[0]


def _room(s: str, st: _Run) -> str:
    room_type = st.nouns.rooms.get(_rx(r"^当前").sub("", s, count=1))
    if not room_type:
        raise _Unrecognized(s)
    return room_type


# ---------------------------------------------------------------------------------------------------------------
# Text

_N = r"(\d+(?:\.\d+)?)"

_METRICS = [
    ("prod", r"^(?:生产力)$"),
    ("order", r"^(?:订单获取效率|获取效率|订单效率)$"),
    ("charge", r"^(?:无人机充能速度|充能速度)$"),
    ("clue", r"^(?:会客室)?(?:线索搜集速度)$"),
    ("contact", r"^(?:人脉资源的联络速度|联络速度)$"),
    ("train", r"^(?:专精技能训练速度|训练速度)$"),
    ("byprod", r"^(?:副产品的产出概率)$"),
    ("recycle", r"^(?:材料转化效率)$"),
    ("cap", r"^(?:仓库容量上限|仓库容量|仓库上限容量)$"),
    ("olimit", r"^(?:订单上限)$"),
    ("cost", r"^(?:心情每小时消耗|每小时心情消耗)$"),
    ("recover", r"^(?:心情每小时恢复速度|心情每小时恢复|每小时恢复|恢复效果)$"),
]


def _metric(s: str):
    for name, source in _METRICS:
        if _rx(source).search(s):
            return name
    return None


_MAIN_METRIC = {
    "MANUFACTURE": "prod",
    "TRADING": "order",
    "POWER": "charge",
    "MEETING": "clue",
    "HIRE": "contact",
    "TRAINING": "train",
    "WORKSHOP": "byprod",
    "RECYCLE": "recycle",
    "DORMITORY": "recover",
}


def _num(text: str):
    """Number(text), as an int when it is whole (JSON prints 5, not 5.0)."""
    x = float(text)
    return int(x) if x.is_integer() else x


class _Clause:
    __slots__ = ("text", "end", "max_count", "max_value")

    def __init__(self, text: str, end: bool) -> None:
        self.text = text
        self.end = end
        self.max_count = None
        self.max_value = None


def _read_markup(description: str):
    """Strips the rich text tags, and notes which text each <$termId> tag wraps."""
    marked: dict = {}
    stack: list = []
    text = ""
    last = 0
    for m in _rx(r"<([@$])([^>]*)>|<\/>").finditer(description):
        text += description[last : m.start()]
        last = m.end()
        if m.group(1):
            stack.append((m.group(2) if m.group(1) == "$" else None, len(text)))
        else:
            opened = stack.pop() if stack else None
            if opened and opened[0]:
                marked[text[opened[1] :]] = opened[0]
    text += description[last:]
    # One zh_CN text has a stray < before a noun.
    return text.replace("<", ""), marked


def _split_clauses(text: str) -> list:
    """Splits at ，；。 outside brackets, and reads each clause's bracketed remarks."""
    clauses: list = []

    def push(raw: str, end: bool) -> None:
        c = _clause(raw, end)
        # 「…，（与控制中枢加成有特殊比较规则）」: a remark standing alone belongs to the clause before it.
        last = clauses[-1] if clauses else None
        if c.text or last is None:
            clauses.append(c)
        else:
            last.end = last.end or end
            last.max_count = last.max_count if last.max_count is not None else c.max_count
            last.max_value = last.max_value if last.max_value is not None else c.max_value

    depth = 0
    current = ""
    for ch in text:
        if ch in "（(":
            depth += 1
        if ch in "）)":
            depth -= 1
        if depth == 0 and ch in "，；。":
            if current:
                push(current, ch != "，")
            current = ""
        else:
            current += ch
    if current:
        push(current, True)
    return clauses


def _clause(raw: str, end: bool) -> _Clause:
    c = _Clause("", end)

    def remark(whole_match) -> str:
        whole = whole_match.group(0)
        inner = whole_match.group(1)
        if inner is None:
            inner = whole_match.group(2)
        if inner is None:
            inner = ""
        if _rx(r"^(?:叠加后的最终值)?同种效果取最高$").search(inner):
            return ""
        m = _rx(r"^最多(?:生效)?(\d+)(?:名|间)(?:，且同种效果取最高)?$").search(inner)
        if m:
            c.max_count = _num(m.group(1))
            return ""
        m = _rx(rf"^最多\+?{_N}%$").search(inner)
        if m:
            c.max_value = _num(m.group(1))
            return ""
        # Remarks on what counts, how effects stack, or what the duration affects
        if _rx(r"不包含|最少为|工作时长|不视作|仅影响|特殊|无法与|影响概率").search(inner):
            return ""
        return whole

    c.text = _rx(r"（([^（）]*)）|\(([^()]*)\)").sub(remark, raw)
    return c


def _strip_lead(s: str) -> str:
    return _rx(r"^(?:同时|且|则|但|并)").sub("", s, count=1)


def _value(sign, n: str):
    return _num(n) * (-1 if sign == "-" else 1)


# ---------------------------------------------------------------------------------------------------------------
# Leaves read from a single clause

_VAL = rf"(?:额外)?(?:提升)?([+-]?){_N}(%)?"

_TARGETS = [
    (r"^自身", lambda m, st: "self"),
    (r"^该宿舍内(?:除自身以外)?所有干员的?", lambda m, st: "room"),
    (r"^使该宿舍内(?:除自身以外)?心情未满的某个干员", lambda m, st: "one"),
    (r"^控制中枢内所有干员的?", lambda m, st: "room"),
    (r"^(?:当前)?(?:贸易站|制造站)内(?:全体)?(?:所有)?干员", lambda m, st: "room"),
    (r"^当前(?:制造站|贸易站)", lambda m, st: None),
    (r"^所有宿舍内所有干员的", lambda m, st: "allDorms"),
    (r"^所有(制造站|贸易站)", lambda m, st: {"all": _room(m.group(1), st)}),
    (r"^(会客室|人力办公室)", lambda m, st: {"at": _room(m.group(1), st)}),
    (r"^其他设施内处于工作状态的干员", lambda m, st: "elsewhere"),
    (r"^全体", lambda m, st: "room"),
]


def _flat(c: str, st: _Run, of=None):
    """「[谁的][哪类的]指标+N」"""
    c = _strip_lead(c)
    to = None
    m = _match(r"^所有宿舍内(?!所有)(.+?)干员的", c)
    if m:
        to = "allDorms"
        of = _nouns(m.group(1), st)
        c = c[len(m.group(0)) :]
    else:
        m = _match(r"^所有生产(.+?)类配方的(制造站)", c)
        if m:
            to = {"all": _room(m.group(2), st)}
            of = _nouns(m.group(1), st, True)
            c = c[len(m.group(0)) :]
        else:
            for source, target in _TARGETS:
                m = _match(source, c)
                if m:
                    to = target(m, st)
                    c = c[len(m.group(0)) :]
                    break

    scope = None
    mt = None
    m = _match(rf"^(.+?){_VAL}$", c)
    if m:
        mt = _metric(m.group(1))
    if not mt:
        m = _match(rf"^(.+)的(.+?){_VAL}$", c)
        if not m:
            return None
        mt = _metric(m.group(2))
        scope = _rx(r"类配方$").sub("", m.group(1), count=1)
        if _rx(r"每|为|当前|如果|当").search(scope):
            return None
    if not mt or not m:
        return None
    n = 3 if m.re.groups == 5 else 2
    leaf = {"k": "flat", "m": mt, "v": _value(m.group(n), m.group(n + 1))}
    if scope and scope != "干员":
        of = _nouns(scope, st, True)
    if of:
        leaf["of"] = of
    if to is not None:
        leaf["to"] = to
    return leaf


# A clause that adds nothing to the summary (the worker's null), against None for "not read".
_SKIP = object()


def _single(c: str, st: _Run, of=None):
    """Leaves a condition can carry: a number, a resource, or a note (_SKIP for a clause that adds nothing)."""
    leaf = _flat(c, st, of)
    if leaf is None:
        leaf = _resource(c, st)
    if leaf is None:
        leaf = _note(c, st)
    return leaf


def _resource(c: str, st: _Run):
    c = _strip_lead(c)
    m = _match(rf"^(.+?)\+{_N}$", c)
    if not m:
        return None
    what = _lookup(m.group(1), st, False)
    if not what or "ref" not in what or not what["ref"].startswith("term:"):
        return None
    return {"k": "res", "what": what, "v": _num(m.group(2))}


def _note_of(name, **extra):
    return {"k": "note", "note": name, **extra}


_NOTES = [
    (r"^处于线索交流时更容易获得线索板上尚未拥有的线索$", lambda m, st: _note_of("missingClueExchange")),
    (r"^更容易获得线索板上尚未拥有的线索$", lambda m, st: _note_of("missingClue")),
    (r"^更容易获得线索板上已经拥有的线索$", lambda m, st: _note_of("ownedClue")),
    (r"^(?:小幅)?提升当前贸易站高品质贵金属订单的出现概率$", lambda m, st: _note_of("goldOrderUp")),
    (r"^更容易获得(.+?)线索$", lambda m, st: _note_of("clueOf", what=_nouns(m.group(1), st))),
    (r"^消除自身心情消耗的影响$", lambda m, st: _note_of("noMoodCost")),
    (
        r"^消除当前(?:制造站|控制中枢)内所有(.*?)干员自身心情消耗的影响$",
        lambda m, st: _note_of("noMoodCostFor", what=_nouns(m.group(1), st) if m.group(1) else []),
    ),
    (r"^固定获取(.+)$", lambda m, st: _note_of("fixedOrder", what=_nouns(m.group(1), st))),
    # What a fixed order is spared; the summary already says it is fixed.
    (r"^该类订单不受任何订单获取效率的影响$", lambda m, st: _SKIP),
    (r"^副产品必定为(.+)$", lambda m, st: _note_of("byproductIs", what=_nouns(m.group(1), st))),
    (r"^减免龙门币消耗$", lambda m, st: _note_of("lessGold")),
    (rf"^当前贸易站赤金订单的赤金交付数必定为{_N}$", lambda m, st: _note_of("goldPerOrder", v=_num(m.group(1)))),
]


def _note(c: str, st: _Run):
    """A note, _SKIP for a clause that adds nothing to the summary, None when no note reads it."""
    c = _strip_lead(c)
    for source, take in _NOTES:
        m = _match(source, c)
        if m:
            return take(m, st)
    return None


# ---------------------------------------------------------------------------------------------------------------
# Rules: each looks at the clause at run.i and may eat the ones after it.

_UNITS = {
    "名": "op",
    "台": "op",
    "个": "op",
    "条": "line",
    "间": "room",
    "一间": "room",
    "点": "point",
    "瓶": "point",
    "架": "point",
    "层": "point",
    "笔": "slot",
}


def _each_what(s: str, run: _Run, metric_name) -> list:
    """「X」 for a 每…X header, with the place it names when the place goes without saying for the metric."""
    r = _match(r"^进驻在(.+?)的(.+)$", s) or _match(r"^(.+?)进驻(.+)$", s)
    if r:
        place, who = (r.group(1), r.group(2)) if s.startswith("进驻在") else (r.group(2), r.group(1))
        if not metric_name or _MAIN_METRIC.get(_room(place, run)) != metric_name:
            raise _Unrecognized(s)
        return _nouns(who, run)
    if _match(r"^当前(?:制造站|贸易站)内(?:干员)?$", s):
        return [{"room": run.room}]
    return _nouns(s, run)


def _each_unit(u, what: list) -> str:
    unit = _UNITS.get(u if u is not None else "个", "op")
    # 每有1个木天蓼: a resource counts in points
    if unit == "op" and all("ref" in n and n["ref"].startswith("term:cc.bd") for n in what):
        return "point"
    return unit


def _per_of(f: dict, each: dict, clauses: list) -> dict:
    leaf = {"k": "per", "m": f["m"], "v": f["v"], "each": each}
    if f.get("of") is not None:
        leaf["of"] = f["of"]
    for x in clauses:
        if x.max_count is not None:
            leaf["maxCount"] = x.max_count
        if x.max_value is not None:
            leaf["maxValue"] = x.max_value
    return leaf


def _following(run: _Run, read) -> list:
    """Consumes the clauses after a header until the sentence ends."""
    out = []
    while run.i < len(run.clauses) and not run.clauses[run.i - 1].end:
        x = read(run.clauses[run.i])
        if x is None:
            break
        out.append(x)
        run.i += 1
    return out


def _last_flat(run: _Run):
    last = run.out[-1] if run.out else None
    return last if last is not None and last["k"] == "flat" else None


def _clause_at(run: _Run, index: int):
    return run.clauses[index] if 0 <= index < len(run.clauses) else None


def _place(s: str, st: _Run) -> str:
    """训练室协助位 is a place in the training room."""
    return _room(_rx(r"协助位$").sub("", s, count=1), st)


_CONDS = [
    (
        r"^当与(.+?)在同一个(?:贸易站|制造站)时$",
        lambda m, st: {"c": "with", "who": _nouns(m.group(1), st), "group": False},
    ),
    (
        r"^(?:当)?与(?:其他)?(.+?)(?:一起)?进驻(?:会客室|控制中枢)一起工作时$",
        lambda m, st: {"c": "with", "who": _nouns(m.group(1), st), "group": True},
    ),
    (r"^当(.+?)在基建内时$", lambda m, st: {"c": "at", "who": _nouns(m.group(1), st), "where": "base"}),
    (
        r"^如果有(\d+)台以上(.+?)进驻在(.+)$",
        lambda m, st: {
            "c": "at",
            "who": _nouns(m.group(2), st),
            "where": {"room": _room(m.group(3), st)},
            "min": _num(m.group(1)),
        },
    ),
    (
        r"^(?:如果|若)(.+?)进驻(?:在)?(.+)$",
        lambda m, st: {"c": "at", "who": _nouns(m.group(1), st), "where": {"room": _place(m.group(2), st)}},
    ),
    (
        r"^若(.+?)在(.+)$",
        lambda m, st: {"c": "at", "who": _nouns(m.group(1), st), "where": {"room": _room(m.group(2), st)}},
    ),
    (
        r"^当前贸易站内存在(.+?)干员时$",
        lambda m, st: {"c": "at", "who": _nouns(m.group(1), st), "where": "here"},
    ),
    (r"^当(.+?)入驻工作场所时$", lambda m, st: {"c": "at", "who": _nouns(m.group(1), st), "where": "work"}),
    (
        r"^当(.+?)入驻(.+?)时$",
        lambda m, st: {"c": "at", "who": _nouns(m.group(1), st), "where": {"room": _room(m.group(2), st)}},
    ),
    (r"^如果本次训练专精技能至(\d)级$", lambda m, st: {"c": "mastery", "level": _num(m.group(1))}),
    (r"^如果训练位干员分支为(.+)$", lambda m, st: {"c": "trainee", "who": _nouns(m.group(1), st)}),
    (r"^如果目标是(.+)$", lambda m, st: {"c": "trainee", "who": _nouns(m.group(1), st)}),
    (r"^如果会客室内只有自身处于工作状态时$", lambda m, st: {"c": "alone"}),
    (r"^当自身心情落差大于(\d+)时$", lambda m, st: {"c": "moodGap", "v": _num(m.group(1))}),
    (r"^当自身心情大于(\d+)时$", lambda m, st: {"c": "mood", "op": ">", "v": _num(m.group(1))}),
    (r"^当自身心情处于(\d+)以下时$", lambda m, st: {"c": "mood", "op": "<", "v": _num(m.group(1))}),
    (r"^若单次工作时长达到(\d+)小时$", lambda m, st: {"c": "hours", "v": _num(m.group(1))}),
    (r"^如果该宿舍内有其他干员$", lambda m, st: {"c": "dormOthers"}),
]


def _more(c: str, run: _Run):
    """「额外-0.01」 after a header: more of the number just before it."""
    m = _match(rf"^额外(?:提升)?([+-]?){_N}(%?)$", _strip_lead(c))
    f = _last_flat(run) if m else None
    if f is None:
        return None
    return {"k": "flat", "m": f["m"], "v": _value(m.group(1), m.group(2))}


def _take_recipe(m, run: _Run):
    run.of = _nouns(m.group(1), run, True)
    run.i += 1
    return []


def _take_flat(m, run: _Run):
    leaf = _flat(m.group(0), run, run.of)
    if leaf is None:
        return None
    run.i += 1
    return [leaf]


def _take_ramp(m, run: _Run):
    a, b = _clause_at(run, run.i + 1), _clause_at(run, run.i + 2)
    mt = _metric(m.group(1))
    if not mt or a is None or b is None:
        return None
    if not _match(rf"^此后每小时(?:\+|提升){_N}%$", _strip_lead(a.text)):
        return None
    end = _match(rf"^最终达到\+?{_N}%$", _strip_lead(b.text))
    if not end:
        return None
    run.i += 3
    return [{"k": "ramp", "m": mt, "v0": _num(m.group(2)), "v1": _num(end.group(1))}]


def _take_ramp_from_zero(m, run: _Run):
    mt = _metric(m.group(1))
    nxt = _clause_at(run, run.i + 1)
    end = _match(rf"^最终达到\+?{_N}%$", nxt.text) if nxt is not None else None
    if not mt or not end:
        return None
    run.i += 2
    return [{"k": "ramp", "m": mt, "v0": 0, "v1": _num(end.group(1))}]


def _take_ramp_after_flat(m, run: _Run):
    f = _last_flat(run)
    nxt = _clause_at(run, run.i + 1)
    end = _match(rf"^最终达到\+?{_N}%$", nxt.text) if nxt is not None else None
    if f is None or f.get("of") or f.get("to") or not end:
        return None
    run.out.pop()
    run.i += 2
    return [{"k": "ramp", "m": f["m"], "v0": f["v"], "v1": _num(end.group(1))}]


def _take_zero(m, run: _Run):
    mt = _metric(m.group(1))
    if not mt:
        return None
    run.i += 1
    return [{"k": "zero", "m": mt}]


def _take_per_resource_point(m, run: _Run):
    # 「每1点情报储备额外提升5%」 goes on with the number before it.
    if m.group(5):
        mt = _metric(_rx(r"^的").sub("", m.group(5), count=1))
    else:
        last = _last_flat(run)
        mt = last["m"] if last else None
    if not mt:
        return None
    what = _nouns(m.group(3), run)
    f = {"k": "flat", "m": mt, "v": _num(m.group(4))}
    run.i += 1
    each = {"n": _num(m.group(1)), "unit": _each_unit(m.group(2), what), "what": what}
    return [_per_of(f, each, [run.clauses[run.i - 1]])]


def _take_per_room_this_room(m, run: _Run):
    mt = _metric(m.group(4))
    # 「每个当前制造站内干员」 counts operators, not rooms.
    if not mt or m.group(1).startswith("当前"):
        return None
    f = {"k": "flat", "m": mt, "v": _num(m.group(3))}
    scope = _rx(r"类配方的$").sub("", m.group(2), count=1)
    if scope:
        f["of"] = _nouns(scope, run, True)
    what = _nouns(m.group(1), run)
    run.i += 1
    return [_per_of(f, {"n": 1, "unit": "room", "what": what}, [])]


def _take_per_room_recipe_after(m, run: _Run):
    mt = _metric(m.group(3))
    if not mt:
        return None
    f = {"k": "flat", "m": mt, "v": _num(m.group(4)), "of": _nouns(m.group(2), run, True)}
    what = _nouns(m.group(1), run)
    run.i += 1
    return [_per_of(f, {"n": 1, "unit": "room", "what": what}, [])]


def _take_per_operator_oneself(m, run: _Run):
    mt = _metric(m.group(2) or m.group(6))
    if not mt or (m.group(2) and m.group(6)):
        return None
    what = _each_what(_rx(r"干员$").sub("", m.group(1), count=1), run, mt)
    each = {"n": 1, "unit": "op", "what": what}
    header = run.clauses[run.i]
    run.i += 1

    def read(c):
        f = _flat(c.text, run)
        return f if f is not None and "to" not in f and "of" not in f else None

    # 「…为当前制造站+10%生产力，仓库容量上限+5」: the rest of the sentence is per operator too.
    rest = _following(run, read)
    first = {"k": "flat", "m": mt, "v": _value(m.group(3), m.group(4))}
    return [_per_of(f, each, [header]) for f in [first, *rest]]


def _take_per_other_operator(m, run: _Run):
    mt = _metric(m.group(2))
    if not mt:
        return None
    run.i += 1
    each = {"n": 1, "unit": "op", "what": [{"word": "sameRoomOthers"}]}
    return [_per_of({"k": "flat", "m": mt, "v": _num(m.group(1))}, each, [])]


def _take_per_operator_here(m, run: _Run):
    mt = _metric(m.group(2))
    if not mt:
        return None
    run.i += 1
    each = {"n": 1, "unit": "op", "what": [{"room": run.room}]}
    return [_per_of({"k": "flat", "m": mt, "v": _num(m.group(1))}, each, [])]


def _take_per_empty_order(m, run: _Run):
    nxt = _clause_at(run, run.i + 1)
    f = _flat(nxt.text, run) if nxt is not None else None
    if f is None:
        return None
    run.i += 2
    return [_per_of(f, {"n": 1, "unit": "slot", "what": [{"word": "emptyOrder"}]}, [])]


def _take_per_hire_slot(m, run: _Run):
    mt = _metric(m.group(1) or m.group(5))
    if not mt or (m.group(1) and m.group(5)):
        return None
    run.i += 1
    return [
        _per_of(
            {"k": "flat", "m": mt, "v": _value(m.group(2), m.group(3))},
            {"n": 1, "unit": "slot", "what": [{"word": "hireSlot"}]},
            [],
        )
    ]


def _take_per_level(m, run: _Run):
    of = None
    inner = _rx(r"额外$").sub("", m.group(2) or "", count=1)
    r = _match(r"^(.+?)类配方的(.+)$", inner)
    if r:
        of = _nouns(r.group(1), run, True)
        inner = r.group(2)
    inner = _rx(r"^当前(?:制造站|贸易站)$").sub("", inner, count=1)
    rest = _rx(r"^(?:个|的)").sub("", m.group(5), count=1)
    mt = _metric(inner) or _metric(rest)
    if not mt and rest == "获取效率":
        mt = "order"
    if not mt and not inner and not rest and m.group(4):
        mt = _MAIN_METRIC.get(run.room)
    if not mt or (inner and rest):
        return None
    f = {"k": "flat", "m": mt, "v": _num(m.group(3))}
    if of:
        f["of"] = of
    leaf = _per_of(f, {"n": 1, "unit": "level", "what": [{"room": _room(m.group(1), run)}]}, [])
    run.i += 1
    nxt = _clause_at(run, run.i)
    cap = _match(rf"^最多(?:提供)?{_N}%(?:效率|生产力)?$", nxt.text) if nxt is not None else None
    if cap:
        leaf["maxValue"] = _num(cap.group(1))
        run.i += 1
    return [leaf]


def _take_conversion(m, run: _Run):
    source = _resource_noun(m.group(2), run)
    target = _resource_noun(m.group(4), run)
    run.i += 1
    return [{"k": "conv", "from": source, "fromN": _num(m.group(1)), "to": target, "toN": _num(m.group(3))}]


def _take_resource_per_dorm_operator(m, run: _Run):
    what = _resource_noun(m.group(1), run)
    run.i += 1
    each = {"n": 1, "unit": "op", "what": [{"room": "DORMITORY"}]}
    return [{"k": "res", "what": what, "v": _num(m.group(2)), "each": each}]


def _take_resource_per_level_or_slot(m, run: _Run):
    what = _resource_noun(m.group(3), run)
    if m.group(1).startswith("当前宿舍"):
        each = {"n": 1, "unit": "level", "what": [{"room": "DORMITORY"}]}
    else:
        each = {"n": 1, "unit": "slot", "what": [{"word": "hireSlot"}]}
    run.i += 1
    return [{"k": "res", "what": what, "v": _num(m.group(2)), "each": each}]


def _take_per_then_numbers(m, run: _Run):
    header = run.clauses[run.i]
    run.i += 1

    def read(c):
        x = _flat(c.text, run, run.of)
        if x is None:
            x = _more(c.text, run)
        if x is None:
            x = _resource(c.text, run)
        return x

    leaves = _following(run, read)
    first = next((x for x in leaves if x["k"] == "flat"), None)
    # The worker steps back one clause here, not over everything it read.
    if not leaves or (first is None and len(leaves) > 1):
        run.i -= 1
        return None
    # 「宿舍内每有1名干员」: the place is what is counted.
    if m.group(4) == "干员" and m.group(1):
        what = [{"room": _room(_rx(r"^该|内$").sub("", m.group(1)), run)}]
    else:
        what = _each_what(m.group(4), run, first["m"] if first else None)
    each = {"n": _num(m.group(2)) if m.group(2) is not None else 1, "unit": _each_unit(m.group(3), what), "what": what}
    return [
        _per_of(x, each, [header, run.clauses[run.i - 1]]) if x["k"] == "flat" else {**x, "each": each}
        for x in leaves
    ]


def _take_each_at_work(m, run: _Run):
    nxt = _clause_at(run, run.i + 1)
    r = _match(rf"^(.+?)分别额外\+{_N}%$", nxt.text) if nxt is not None else None
    mt = _metric(r.group(1)) if r else None
    if not mt:
        return None
    what = _nouns(m.group(1), run)
    run.i += 2
    return [_per_of({"k": "flat", "m": mt, "v": _num(r.group(2))}, {"n": 1, "unit": "op", "what": what}, [])]


def _take_recipe_mood_cost(m, run: _Run):
    leaf = {"k": "flat", "m": "cost", "v": _value(m.group(3), m.group(4))}
    if run.of is not None:
        leaf["of"] = run.of
    run.i += 1
    if not m.group(1):
        return [leaf]
    when = {"c": "recipeMood", "v": _num(m.group(1))}
    if m.group(2):
        when["orMore"] = True
    return [{"k": "if", "when": when, "then": [leaf]}]


def _take_condition(m, run: _Run):
    for source, read in _CONDS:
        r = _match(source, m.group(0))
        if not r:
            continue
        when = read(r, run)
        run.i += 1

        def read_leaf(c):
            x = _single(c.text, run, run.of)
            if x is None or x is _SKIP:
                x = _more(c.text, run)
            return x

        then = _following(run, read_leaf)
        if not then:
            raise _Unrecognized(m.group(0))
        return [{"k": "if", "when": when, "then": then}]
    return None


def _take_resource_or_note(m, run: _Run):
    leaf = _resource(m.group(0), run)
    if leaf is None:
        leaf = _note(m.group(0), run)
    if leaf is None:
        return None
    run.i += 1
    return [] if leaf is _SKIP else [leaf]


_RULES = [
    (_rx(r"^生产(.+?)类配方时$"), _take_recipe),
    (_rx(r"^.+$"), _take_flat),
    (_rx(rf"^(.+?)首小时\+{_N}%$"), _take_ramp),
    (_rx(rf"^(.+?)每小时\+{_N}%$"), _take_ramp_from_zero),
    (_rx(rf"^此后每小时(?:\+|提升){_N}%$"), _take_ramp_after_flat),
    (_rx(r"^当前(?:制造站|贸易站)内其他干员提供的(.+?)全部归零$"), _take_zero),
    (_rx(rf"^每(?:拥有)?{_N}(点|个|瓶|架)(.+?)(?:额外)?(?:\+|提升){_N}%(.*)$"), _take_per_resource_point),
    (_rx(rf"^每(?:个|间)(.+?)为当前(?:制造站|贸易站)(.*?)\+{_N}%的?(.+)$"), _take_per_room_this_room),
    (_rx(rf"^每个(.+?)为当前制造站(.+?)类配方的(.+?)\+{_N}%$"), _take_per_room_recipe_after),
    (
        _rx(
            rf"^(?:基建内)?(?:当前(?:制造站|贸易站)内)?每(?:个|名)(.+?)为(?:自身|当前干员的?|当前制造站|当前贸易站|该宿舍内所有干员)(.*?)([+-]){_N}(%?)的?(.*)$"
        ),
        _take_per_operator_oneself,
    ),
    (_rx(rf"^(?:贸易站内)?除自身以外每名处于工作状态的干员\+{_N}%(.+)$"), _take_per_other_operator),
    (_rx(rf"^每人为自身\+{_N}%(.+)$"), _take_per_operator_here),
    (_rx(r"^当前订单数与订单上限每差1笔订单$"), _take_per_empty_order),
    (_rx(rf"^每个招募位(?:额外)?(?:使)?(?:\+|提升)?(.*?)([+-]?){_N}(%?)(.*)$"), _take_per_hire_slot),
    (
        _rx(rf"^(?:每间)?(宿舍|会客室|训练室|当前宿舍|当前贸易站)每级(?:额外)?(?:为(.*?))?(?:提供)?\+?{_N}(%?)(.*)$"),
        _take_per_level,
    ),
    (_rx(rf"^每{_N}(?:点|个|层)(.+?)转化为{_N}点(.+)$"), _take_conversion),
    (_rx(rf"^(?:宿舍内)?每有1名干员则(.+?)\+{_N}$"), _take_resource_per_dorm_operator),
    (_rx(rf"^(当前宿舍每级提供|每个招募位\+?){_N}(?:点|层|个)?(.+)$"), _take_resource_per_level_or_slot),
    (
        _rx(
            r"^(?:基建内)?(同个贸易站中|同一贸易站中|该宿舍内|宿舍内|控制中枢内|制造站|自身)?每(?:拥有|有)?(?:一)?(\d+)?(名|个|条|间|点|台|架|瓶|笔|层)?(.+?)(?:干员)?$"
        ),
        _take_per_then_numbers,
    ),
    (_rx(r"^当(.+?)入驻工作场所时$"), _take_each_at_work),
    (_rx(r"^(?:(?:心情消耗为(\d+)(以上)?的配方全部)|相应配方全部)([+-])(\d+)心情消耗$"), _take_recipe_mood_cost),
    (_rx(r"^.+$"), _take_condition),
    (_rx(r"^.+$"), _take_resource_or_note),
]

# ---------------------------------------------------------------------------------------------------------------


def parse_buff(description: str, room_type: str, tables: NounTables) -> dict:
    """Reads a zh_CN base skill description: {"effects": [...]}, or {"failed": the first clause no rule reads}."""
    text, marked = _read_markup(description)
    st = _Run(room_type, tables, marked)
    rest = text
    of = None
    whole = None

    def failed() -> dict:
        clauses = _split_clauses(text)
        return {"failed": clauses[0].text if clauses else text}

    try:
        m = _match(r"^进驻([^，]+?)(?:加工(.+?))?(?:时|后)，", rest)
        if m:
            rest = rest[len(m.group(0)) :]
            # 「加工精英材料产出T3品质的副产品时」 is said by a note on which by-product it is.
            what = m.group(2)
            if what is not None:
                what = _rx(r"产出T3品质的副产品$").sub("", what, count=1)
            r = _match(r"^原始心情消耗为(\d+)的(.+)$", what) if what is not None else None
            if r:
                whole = {"c": "recipeMood", "v": _num(r.group(1))}
                what = r.group(2)
            if what:
                of = _nouns(what, st, True)
            r = _match(r"^训练室协助(.+?)干员训练专精技能至(\d)级$", m.group(1))
            if r:
                of = _nouns(r.group(1), st, True)
                whole = {"c": "mastery", "level": _num(r.group(2))}
        else:
            m = _match(
                r"^当与(.+?)(?:在同一个(?:贸易站|制造站)|(?:一起)?进驻(?:控制中枢|会客室)一起工作|一起进驻控制中枢)时，",
                rest,
            )
            if not m:
                return failed()
            rest = rest[len(m.group(0)) :]
            whole = {"c": "with", "who": _nouns(m.group(1), st), "group": "同一个" not in m.group(0)}
    except _Unrecognized:
        return failed()

    run = st
    run.clauses = _split_clauses(rest)
    run.of = of
    while run.i < len(run.clauses):
        c = run.clauses[run.i]
        clause_text = _strip_lead(c.text)
        read = None
        try:
            for pattern, take in _RULES:
                m = pattern.match(clause_text)
                if not m:
                    continue
                read = take(m, run)
                if read is not None:
                    break
        except _Unrecognized:
            return {"failed": c.text}
        if read is None:
            return {"failed": c.text}
        run.out.extend(read)

    if not run.out:
        return {"failed": text}
    # A remark nothing consumed, such as a cap on a plain number, would go missing from the summary.
    for c in run.clauses:
        if (c.max_count is not None or c.max_value is not None) and not any(_uses_cap(e, c) for e in run.out):
            return {"failed": c.text}
    if whole is not None:
        then = [e for e in run.out if e["k"] != "if"]
        if len(then) < len(run.out):
            return {"failed": text}
        return {"effects": [{"k": "if", "when": whole, "then": then}]}
    return {"effects": run.out}


def _uses_cap(e: dict, c: _Clause) -> bool:
    if e["k"] == "if":
        return any(_uses_cap(x, c) for x in e["then"])
    if e["k"] != "per":
        return False
    return (c.max_count is not None and e.get("maxCount") == c.max_count) or (
        c.max_value is not None and e.get("maxValue") == c.max_value
    )


# ---------------------------------------------------------------------------------------------------------------
# Regions


def region_names(gamedata_const, character_table, item_table, uniequip_table) -> dict:
    def get(table, key, field):
        entry = table.get(key) if isinstance(table, dict) else None
        return entry.get(field) if isinstance(entry, dict) else None

    return {
        "term": lambda i: get(gamedata_const["termDescriptionDict"], i, "termName"),
        "char": lambda i: get(character_table, i, "name"),
        "item": lambda i: get(item_table["items"], i, "name"),
        "branch": lambda i: get(uniequip_table["subProfDict"], i, "subProfessionName"),
    }


def localize_effects(effects: list, names: dict):
    """The same effects with the region's names, or None when the region lacks one of them."""
    missing = False

    def walk(x):
        nonlocal missing
        if isinstance(x, list):
            return [walk(y) for y in x]
        if not isinstance(x, dict):
            return x
        if isinstance(x.get("ref"), str):
            kind, _, ident = x["ref"].partition(":")
            lookup = names.get(kind)
            text = lookup(ident) if lookup else None
            if text is None:
                missing = True
            return {"ref": x["ref"], "text": text if text is not None else ""}
        return {k: walk(v) for k, v in x.items()}

    out = walk(effects)
    return None if missing else out


def same_numbers(zh: str, local: str) -> bool:
    """Whether two texts carry the same numbers once tags go and full-width digits narrow; 0 and 1 do not count."""

    def numbers(s: str) -> list:
        found = re.findall(r"\d+(?:\.\d+)?", unicodedata.normalize("NFKC", _read_markup(s)[0]), re.ASCII)
        return sorted(x for x in found if _num(x) not in (0, 1))

    return numbers(zh) == numbers(local)
