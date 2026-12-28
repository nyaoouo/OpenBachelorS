from copy import deepcopy
from struct import unpack_from
from zipfile import BadZipFile

from ..const.filepath import CHAR_PATCH_TABLE, CHARACTER_TABLE, GAMEDATA_CONST, UNIEQUIP_TABLE
from . import stock_base as stock
from ..util.const_json_loader import const_json_loader
from .gacha_bundle import read_bundle
from .gacha_linkage_asset import object_rows
from ..char_build.upgrade_cost import GrowthCost
from .patch import FieldEdit, Patch, ResourcePatchError


PATCH_ID = "growth-cost"
COMPILER = "flatbuffer-fixed"
GROWTH_TABLES = {
    "character": ("角色表", CHARACTER_TABLE), "char_patch": ("角色形态表", CHAR_PATCH_TABLE),
    "uniequip": ("模组表", UNIEQUIP_TABLE), "gamedata_const": ("游戏常量表", GAMEDATA_CONST),
}
UNMATCHED = "成长消耗补丁未应用："
TEXT_ASSET = 49
SCRIPT_HEADER = 128
MAX_I32 = 2**31 - 1
# Slots of the 2.8.01 FlatBuffers (OpenArknightsFBS FBS/{character,char_patch,uniequip,gamedata_const}_table.fbs,
# "Update 2.8.01"). Dict entries are (key, value) tables at slots 0 and 1.
ENTRY_KEY, ENTRY_VALUE = 0, 1
ROOT_CHARACTERS, ROOT_PATCH_CHARS, ROOT_EQUIP_DICT = 0, 1, 0
CHAR_PHASES, CHAR_SKILLS, CHAR_ALL_SKILL_LVLUP = 29, 30, 35
PHASE_EVOLVE_COST, SKILL_COND, COND_LEVEL_UP_COST, SKILL_LVLUP_COST = 4, 3, 2, 1
ITEM_ID, ITEM_COUNT = 0, 1
EQUIP_ITEM_COST = 16
CONST_EXP_MAP, CONST_UPGRADE_COST, CONST_EVOLVE_GOLD, CONST_POTENTIAL_COUNT = 4, 5, 6, 58
LIST_VALUES = 0


class _Unmatched(Exception):
    pass


class _OutOfRange(Exception):
    pass


def growth_member_names(index) -> tuple[str, ...]:
    return tuple(index.locate(kind) for kind in GROWTH_TABLES)


def _table_flatbuffer(data):
    _, classes, first, count = object_rows(data)
    _, _, data_offset = unpack_from(">IQQ", data, 20)
    rows = [unpack_from("<qQIi", data, first + 24 * number) for number in range(count)]
    texts = [row for row in rows if classes[row[3]] == TEXT_ASSET]
    if len(texts) != 1:
        raise ResourcePatchError("客户端数据表没有唯一的文本资源。")
    _, begin, size, _ = texts[0]
    record = data_offset + begin
    cursor = record + 4 + unpack_from("<I", data, record)[0]
    cursor += -cursor % 4
    length = unpack_from("<I", data, cursor)[0]
    if cursor + 4 + length > record + size or length <= SCRIPT_HEADER:
        raise ResourcePatchError("客户端数据表的文本资源长度异常。")
    start = cursor + 4 + SCRIPT_HEADER
    return start, bytes(data[start:cursor + 4 + length])


class _Walk:
    def __init__(self, name, start, fb, cost):
        self.name, self.start, self.fb, self.cost = name, start, fb, cost
        self.edits = []

    def i32(self, pos):
        return unpack_from("<i", self.fb, pos)[0] if pos is not None else 0

    def tables(self, field_pos):
        return [stock.target(self.fb, slot) for slot in stock.vector_slots(self.fb, field_pos)]

    def entries(self, field_pos, key_of, expected, path):
        rows = {}
        slots = stock.vector_slots(self.fb, field_pos)
        for slot in slots:
            entry = stock.target(self.fb, slot)
            value = stock.field(self.fb, entry, ENTRY_VALUE)
            if value is None:
                raise _Unmatched(path)
            rows[key_of(entry)] = stock.target(self.fb, value)
        if rows.keys() != expected.keys() or len(rows) != len(slots):
            raise _Unmatched(path)
        return rows

    def string_entries(self, field_pos, expected, path):
        return self.entries(
            field_pos, lambda entry: stock.string(self.fb, stock.field(self.fb, entry, ENTRY_KEY)), expected, path,
        )

    def value(self, pos, expected, path):
        actual = self.i32(pos)
        if actual != expected:
            raise _Unmatched(path)
        new = self.cost.scale(actual)
        if new == actual:
            return
        if new > MAX_I32:
            raise _OutOfRange(path)
        self.edits.append(FieldEdit(self.name, COMPILER, (self.start + pos, "i32"), actual, new))

    def items(self, slots, expected, path):
        expected = expected or []
        if len(slots) != len(expected):
            raise _Unmatched(path)
        for number, (slot, row) in enumerate(zip(slots, expected)):
            bundle = stock.target(self.fb, slot)
            if stock.string(self.fb, stock.field(self.fb, bundle, ITEM_ID)) != row["id"]:
                raise _Unmatched(f"{path}[{number}].id")
            self.value(stock.field(self.fb, bundle, ITEM_COUNT), row["count"], f"{path}[{number}].count")

    def ints(self, field_pos, expected, path):
        expected = expected or []
        vector = stock.target(self.fb, field_pos) if field_pos is not None else None
        if (stock.uint(self.fb, vector) if vector is not None else 0) != len(expected):
            raise _Unmatched(path)
        for number, value in enumerate(expected):
            self.value(vector + 4 + 4 * number, value, f"{path}[{number}]")

    def int_lists(self, field_pos, expected, path):
        rows = self.tables(field_pos)
        if len(rows) != len(expected):
            raise _Unmatched(path)
        for number, (row, values) in enumerate(zip(rows, expected)):
            self.ints(stock.field(self.fb, row, LIST_VALUES), values, f"{path}[{number}]")

    def nested(self, table, slot, expected, path):
        rows = self.tables(stock.field(self.fb, table, slot))
        expected = expected or []
        if len(rows) != len(expected):
            raise _Unmatched(path)
        return zip(rows, expected)

    def character(self, table, expected, path):
        fb = self.fb
        for number, (phase, row) in enumerate(self.nested(table, CHAR_PHASES, expected.get("phases"), f"{path}.phases")):
            self.items(
                stock.vector_slots(fb, stock.field(fb, phase, PHASE_EVOLVE_COST)), row.get("evolveCost"),
                f"{path}.phases[{number}].evolveCost",
            )
        for number, (skill, row) in enumerate(self.nested(table, CHAR_SKILLS, expected.get("skills"), f"{path}.skills")):
            prefix = f"{path}.skills[{number}].levelUpCostCond"
            for level, (cond, cond_row) in enumerate(self.nested(skill, SKILL_COND, row.get("levelUpCostCond"), prefix)):
                self.items(
                    stock.vector_slots(fb, stock.field(fb, cond, COND_LEVEL_UP_COST)), cond_row.get("levelUpCost"),
                    f"{prefix}[{level}].levelUpCost",
                )
        for number, (lvlup, row) in enumerate(
            self.nested(table, CHAR_ALL_SKILL_LVLUP, expected.get("allSkillLvlup"), f"{path}.allSkillLvlup")
        ):
            self.items(
                stock.vector_slots(fb, stock.field(fb, lvlup, SKILL_LVLUP_COST)), row.get("lvlUpCost"),
                f"{path}.allSkillLvlup[{number}].lvlUpCost",
            )

    def characters(self, root_slot, expected, path):
        root = stock.target(self.fb, 0)
        for key, table in self.string_entries(stock.field(self.fb, root, root_slot), expected, path).items():
            self.character(table, expected[key], f"{path}.{key}")

    def equipment(self, expected):
        root = stock.target(self.fb, 0)
        expected = expected["equipDict"]
        for key, table in self.string_entries(stock.field(self.fb, root, ROOT_EQUIP_DICT), expected, "equipDict").items():
            path, costs = f"equipDict.{key}.itemCost", expected[key].get("itemCost") or {}
            levels = self.entries(
                stock.field(self.fb, table, EQUIP_ITEM_COST),
                lambda entry: str(self.i32(stock.field(self.fb, entry, ENTRY_KEY))), costs, path,
            )
            for level, vector in levels.items():
                slots = range(vector + 4, vector + 4 + 4 * stock.uint(self.fb, vector), 4)
                self.items(slots, costs[level], f"{path}.{level}")

    def constants(self, expected):
        root = stock.target(self.fb, 0)
        for slot, key in ((CONST_EXP_MAP, "characterExpMap"), (CONST_UPGRADE_COST, "characterUpgradeCostMap"),
                          (CONST_EVOLVE_GOLD, "evolveGoldCost")):
            self.int_lists(stock.field(self.fb, root, slot), expected[key], key)
        self.value(
            stock.field(self.fb, root, CONST_POTENTIAL_COUNT), expected["commonPotentialLvlUpCount"],
            "commonPotentialLvlUpCount",
        )


def _walk(kind, walk, expected):
    if kind == "character":
        walk.characters(ROOT_CHARACTERS, expected, "characters")
    elif kind == "char_patch":
        walk.characters(ROOT_PATCH_CHARS, expected["patchChars"], "patchChars")
    elif kind == "uniequip":
        walk.equipment(expected)
    else:
        walk.constants(expected)


def scaled_character(row, cost: GrowthCost):
    """Apply the same costs to a new character with no stock field offsets."""
    row = deepcopy(row)
    costs = [phase["evolveCost"] for phase in row["phases"] or ()]
    costs.extend(level["lvlUpCost"] for level in row["allSkillLvlup"] or ())
    for skill in row["skills"] or ():
        costs.extend(level["levelUpCost"] for level in skill["levelUpCostCond"] or ())
    for items in costs:
        for item in items or ():
            item["count"] = cost.scale(item["count"])
    return row


def growth_cost_patch(index, read_member, cost: GrowthCost | None) -> tuple[Patch | None, str | None]:
    if cost is None:
        return None, None
    try:
        names = {kind: index.locate(kind) for kind in GROWTH_TABLES}
    except stock.StockError as error:
        return None, UNMATCHED + str(error)
    edits = []
    for kind, (label, path) in GROWTH_TABLES.items():
        try:
            _, _, data = read_bundle(read_member(names[kind]))
            start, fb = _table_flatbuffer(data)
            walk = _Walk(names[kind], start, fb, cost)
            expected = const_json_loader[path].copy()
            if kind == "character":
                for key in const_json_loader.local_operator:
                    expected.pop(key)
            _walk(kind, walk, expected)
        except _Unmatched as error:
            return None, f"{UNMATCHED}客户端{label}与服务端数据不一致（{error}）。"
        except _OutOfRange as error:
            return None, f"{UNMATCHED}倍率后的数值超出客户端范围（{error}）。"
        except (stock.StockError, ResourcePatchError, *stock.PARSE_ERRORS, UnicodeDecodeError, IndexError, BadZipFile):
            return None, f"{UNMATCHED}无法读取客户端{label}。"
        edits.extend(walk.edits)
    return (Patch(PATCH_ID, tuple(edits)), None) if edits else (None, None)
