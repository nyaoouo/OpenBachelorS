"""act3autochess 卫戍协议:规程: socket frames and message layouts of client CN 2.8.01, every number big endian.

`MESSAGES` maps a message id to its body; `encode` and `decode` serve both ends of a connection.
"""

import struct


# A frame is the length of the body, the message id and the body.
HEAD = struct.Struct(">II")
MAX_BODY = 1 << 20


class Scalar:
    def __init__(self, code):
        self.packer = struct.Struct(">" + code)
        self.default = 0

    def write(self, out, value):
        out += self.packer.pack(value)

    def read(self, data, pos):
        return self.packer.unpack_from(data, pos)[0], pos + self.packer.size


u8, i8, flag = Scalar("B"), Scalar("b"), Scalar("?")
i16, i32, i64 = Scalar("h"), Scalar("i"), Scalar("q")
u16, u32 = Scalar("H"), Scalar("I")


class Text:
    default = ""

    def write(self, out, value):
        raw = value.encode("utf-8")
        u16.write(out, len(raw))
        out += raw

    def read(self, data, pos):
        size, pos = u16.read(data, pos)
        if pos + size > len(data):
            raise ValueError("A text runs past the end of the message")
        return str(data[pos:pos + size], "utf-8"), pos + size


class Array:
    default = ()

    def __init__(self, item):
        self.item = item

    def write(self, out, value):
        u16.write(out, len(value))
        for element in value:
            self.item.write(out, element)

    def read(self, data, pos):
        count, pos = u16.read(data, pos)
        value = []
        for _ in range(count):
            element, pos = self.item.read(data, pos)
            value.append(element)
        return value, pos


class Optional:
    """A nullable object: the client reads a list of which the last element counts."""

    default = None

    def __init__(self, item):
        self.item = item

    def write(self, out, value):
        u16.write(out, 0 if value is None else 1)
        if value is not None:
            self.item.write(out, value)

    def read(self, data, pos):
        count, pos = u16.read(data, pos)
        value = None
        for _ in range(count):
            value, pos = self.item.read(data, pos)
        return value, pos


class Record:
    """Fields in place, in reading order; a field left out takes its zero value, an unknown one is refused."""

    default = {}

    def __init__(self, *fields):
        self.fields = fields
        self.names = {name for name, _ in fields}

    def write(self, out, value):
        unknown = value.keys() - self.names
        if unknown:
            raise ValueError(f"Unknown fields {sorted(unknown)}")
        for name, kind in self.fields:
            kind.write(out, value.get(name, kind.default))

    def read(self, data, pos):
        value = {}
        for name, kind in self.fields:
            value[name], pos = kind.read(data, pos)
        return value, pos


text = Text()
texts, ints, shorts = Array(text), Array(i32), Array(i16)


class TeamState:
    INFO_SHOW = 5
    STRATEGY_CHOOSE = 6
    COUNT_DOWN = 7
    IN_BATTLE = 8
    DIY_CHOOSE = 10


class PlayerState:
    INFO_NOT_CONFIRM = 5
    INFO_CONFIRM = 6
    STRATEGY_NOT_CHOOSE = 7
    STRATEGY_CHOSEN = 8
    IN_BATTLE = 9
    DIY_NOT_CHOOSE = 11
    DIY_CHOSEN = 12


class GameState:
    LOADING = 1
    SP_PREPARE = 2
    PREPARE = 3
    BATTLE = 4
    BOSS_BATTLE = 6
    SETTLE = 7
    END = 8


class RuntimeState:
    LOADING_NOT_READY = 0
    PREPARATION_NOT_READY = 2
    BATTLE_NOT_COMPLETE = 4
    BATTLE_COMPLETE = 5


OWN_INDEX = 1  # the only player
ONLINE = 1  # connectState of a scene's runtime player; a team player's connState is 0
ITEM_CHAR, ITEM_EQUIP, ITEM_MAGIC, ITEM_TOKEN = 0, 1, 2, 3  # AutoChessItemType
GOODS_NORMAL, GOODS_REWARD, GOODS_EFFECT = 0, 1, 2  # AutoChessBattleShopGoodsType
SETTLE_FAILED, SETTLE_SUCCESS = 0, 1
READY = 1
BUY_OK, BUY_FAILED = 0, 1
CLOSED_QUIT = 7


choice = Record(("uid", text), ("bandId", text), ("passCnt", i32))
brief = Record(("roundFinTs", i64), ("canSkip", flag), ("currUid", text), ("choices", Array(choice)))
banned_unit = Record(("bondId", text), ("chessIdentifiers", shorts))
banned_option = Record(("optionId", i8), ("banned", Array(banned_unit)))
scene_address = Record(("sceneId", text), ("address", text), ("token", text))
team_player = Record(
    ("uid", text), ("nickName", text), ("nickNumber", text), ("avatarType", text), ("avatarId", text),
    ("secretary", text), ("secretarySkinId", text), ("secretarySkinSp", flag), ("nameCardSkinId", text),
    ("nameCardSkinTmpl", i8), ("titles", texts), ("bandId", text), ("level", i32), ("state", i8),
    ("connState", i8), ("joinTs", i32), ("medalCount", i32), ("channel", u8), ("currentOptionId", i8),
    ("bannedOptions", Array(banned_option)), ("diyChessIdentifiers", shorts),
)
team_status = Record(
    ("endTs", i64), ("state", i8), ("matchFlag", flag), ("modeRange", i8), ("modeId", text), ("ownerUid", text),
    ("enemyTypes", texts), ("bossId", text), ("players", Array(team_player)), ("scene", scene_address),
    ("strategy", brief), ("stageId", text),
)

squad_slot = Record(
    ("chessId", text), ("charId", text), ("tmplId", text), ("cultivateEffectId", text), ("currentEquip", text),
    ("skinId", text), ("type", u8), ("potentialRank", i8), ("skillIndex", i8), ("bonds", texts), ("banned", flag),
)
card = Record(
    ("nickName", text), ("nickNumber", text), ("avatarType", text), ("avatarId", text), ("secretary", text),
    ("secretarySkinId", text), ("secretarySkinSp", flag), ("level", i32), ("nameCardSkinId", text),
    ("nameCardSkinTmpl", u8),
)
static_player = Record(
    ("uid", text), ("index", i8), ("squad", Array(squad_slot)), ("bandId", text), ("card", card), ("skin", text),
    ("banned", Array(banned_unit)),
)
runtime_player = Record(
    ("uidIndex", u8), ("gameFinish", flag), ("connectState", u8), ("shopLevel", u8), ("hp", i16), ("state", u8),
    ("streak", u8), ("hpNotChangedStreak", u8), ("hpChangedStreak", u8), ("bossDamage", i32),
)
round_enemy = Record(("enemyType", u8), ("enemyKey", text), ("actionIndex", i8), ("count", u8), ("round", u8))

good = Record(("slotId", u8), ("price", u8), ("chessIdentifier", i16), ("isFrozen", flag))
store = Record(
    ("level", u8), ("coin", u8), ("upgradePrice", u8), ("refreshPrice", u8), ("goodsType", u8),
    ("freeRefreshCnt", i8), ("specialRefresh", flag), ("goods", Array(good)), ("refreshSeq", u8),
)
char_chess = Record(
    ("instId", i32), ("equipInstIds", ints), ("chessIdentifier", i16), ("bondMaxAdd", i16), ("soldPrice", u8),
)
item_chess = Record(("instId", i32), ("chessIdentifier", i16))
position = Record(("instId", i32), ("position", i32), ("direction", u8), ("chessType", u8))
bond = Record(("isActive", flag), ("layers", i16), ("tmpLayers", i16), ("identifier", u8), ("charCnt", u8))
slot = Record(("unitId", text), ("slotId", u8), ("price", u8))
self_choice = Record(("slots", Array(slot)), ("id", text))
effect_enemy = Record(
    ("effectInstId", i32), ("enemyId", text), ("count", u8), ("fixedPosition", i32), ("coin", u8),
)
chess_count = Record(("chessIdentifier", i16), ("count", u8))
analytics = Record(("chessCounts", Array(chess_count)), ("coinCost", u8))
progress = Record(("instId", i32), ("instType", u8), ("tag", text), ("values", ints))
effect_status = Record(("progress", Array(progress)))
special_effect = Record(("effectId", text), ("param", i32))
skill = Record(
    ("skillId", text), ("isActive", flag), ("cost", u8), ("usedCount", u8), ("limitedCount", u8),
    ("availableRound", u8), ("unlockValue", i32), ("unlockTarget", i32),
)
preparation = Record(
    ("uidIndex", u8), ("hp", i16), ("round", u8), ("store", store), ("chars", Array(char_chess)),
    ("equips", Array(item_chess)), ("traps", Array(item_chess)), ("positions", Array(position)),
    ("bonds", Array(bond)), ("selfChoice", Optional(self_choice)), ("maxDeployment", u8),
    ("effectEnemies", Array(effect_enemy)), ("analytics", analytics), ("effectStatus", effect_status),
    ("specialEffects", Array(special_effect)), ("skill", skill),
)

pick = Record(("uidIndex", u8), ("choice", i8))
sp_preparation = Record(
    ("slots", Array(slot)), ("players", Array(pick)), ("spId", text), ("finTs", i64), ("queueIndex", i8),
    ("isCoop", flag),
)
boss_group = Record(("group", u8), ("players", Array(u8)))
boss_round = Record(("isHidden", flag), ("bossId", text), ("hp", i16), ("groups", Array(boss_group)))
self_enemy = Record(("enemyId", text), ("actionIndex", i8), ("effectInstId", i32), ("instIds", ints))
self_battle = Record(("uidIndex", u8), ("enemies", Array(self_enemy)))
deployment = Record(
    ("uidIndex", u8), ("chars", Array(char_chess)), ("equips", Array(item_chess)), ("traps", Array(item_chess)),
    ("positions", Array(position)), ("bonds", Array(bond)),
)
char_status = Record(("instId", i32), ("hpRatio", u8), ("spRatio", u8), ("respawnRatio", u8))
escaped_enemy = Record(
    ("ownerIndex", u8), ("enemyId", text), ("instId", i32), ("isToken", flag), ("isSpecial", flag),
)
help_player = Record(("deployment", deployment), ("charStatus", Array(char_status)))
help_battle = Record(("escaped", Array(escaped_enemy)), ("players", Array(help_player)))
boss_enemy = Record(
    ("group", u8), ("enemyId", text), ("actionIndex", i8), ("effectInstId", i32), ("instIds", ints),
)
boss_battle = Record(
    ("group", u8), ("bossHp", i32), ("enemyCount", i16), ("enemies", Array(boss_enemy)),
    ("players", Array(deployment)),
)
last_result = Record(("uidIndex", u8), ("hpCost", i16))
boss_record = Record(("bossId", text), ("isDead", flag), ("isHidden", flag))
settle = Record(("settleState", u8), ("bossRecords", Array(boss_record)))
scene_status = Record(
    ("watchIndex", i8), ("state", u8), ("round", u8), ("forceEndTs", i64), ("players", Array(runtime_player)),
    ("roundEnemies", Array(round_enemy)), ("spPreparation", Optional(sp_preparation)),
    ("preparation", Array(preparation)), ("bossRound", Optional(boss_round)), ("selfBattles", Array(self_battle)),
    ("helpBattle", Optional(help_battle)), ("bossBattle", Optional(boss_battle)),
    ("lastResults", Array(last_result)), ("settle", Optional(settle)), ("effects", Array(special_effect)),
)
scene_state = Record(
    ("modeId", text), ("stageId", text), ("bossId", text), ("hiddenBossId", text), ("seed", i32),
    ("uidIndex", u8), ("bannedBonds", texts), ("players", Array(static_player)), ("status", scene_status),
    ("enemyTypes", texts),
)

kill = Record(("enemyInstId", i32), ("attackerInstId", i32), ("damageSrc", u8))
bond_add = Record(("isTemp", flag), ("identifier", u8), ("added", i16), ("total", i16))
battle_info = Record(("instId", i32), ("atk", i32), ("atkSpeed", i32))
action = Record(("kind", u8), ("params", ints))
# `duration` in milliseconds
step = Record(("seq", i32), ("duration", i32), ("actions", Array(action)))
quick_view = Record(
    ("uidIndex", i8), ("chars", Array(char_chess)), ("equips", Array(item_chess)), ("bonds", Array(bond)),
)
empty = Record()

HEARTBEAT_UP, HEARTBEAT_DOWN = 1, 2
JOIN_UP, JOIN_DOWN = 5, 6
GIVE_UP, SCENE_CLOSED = 105, 110
SCENE_STATE, SCENE_STATUS, LOADED = 300, 302, 303
PREPARATION, READY_UP, PLAYERS, BATTLE_OVER = 306, 307, 310, 311
REFRESH, BUY, FREEZE, FROZEN, UPGRADE, EQUIP, SELL = 315, 317, 319, 320, 321, 323, 325
MOVE, MOVED, SP_PICK, SP_PICKED, FREE_PICK = 327, 328, 331, 332, 333
ENEMY_KILLED, ENEMY_ESCAPED, LAYERS_ADDED = 335, 337, 339
ACTIONS, HISTORY, HISTORY_STEPS, STEP, USE_MAGIC, BOUGHT = 341, 343, 344, 348, 351, 354
WATCH, STOP_WATCH, WATCH_DEAD, WATCHED_DEAD, LIKE, CHAT = 355, 357, 359, 360, 361, 363
BATTLE_REPORT, PAUSE, RESUME, USE_SKILL, QUICK_VIEW, QUICK_VIEWS = 371, 372, 374, 376, 378, 379
LEAVE, LEFT = 603, 604
TEAM_STATUS, BRIEF_READY, CHOOSE_BAND, BAND_CHOSEN = 802, 807, 809, 810
CHOOSE_BONDS, BONDS_CHOSEN, OWN_CHARS, OWN_CHARS_CHOSEN, OWN_CHARS_REVOKE = 829, 830, 831, 832, 833

heartbeat = Record(("seq", u32), ("time", i64))
positions = (("deployCount", u8), ("positions", Array(position)))

MESSAGES = {
    HEARTBEAT_UP: heartbeat,
    HEARTBEAT_DOWN: heartbeat,
    JOIN_UP: Record(("uid", text), ("svrId", text), ("svrToken", text)),
    JOIN_DOWN: Record(("time", i64), ("code", i32), ("reason", text)),
    GIVE_UP: empty,
    SCENE_CLOSED: Record(("reason", u8)),
    SCENE_STATE: scene_state,
    SCENE_STATUS: scene_status,
    LOADED: Record(("roundEnemies", Array(round_enemy))),
    PREPARATION: preparation,
    READY_UP: Record(("readyType", u8)),
    PLAYERS: Record(("players", Array(runtime_player))),
    BATTLE_OVER: Record(
        ("round", u8), ("fromRejoin", flag), ("escaped", ints), ("escapedTokens", ints), ("kills", Array(kill)),
        ("charStatus", Array(char_status)),
    ),
    REFRESH: empty,
    BUY: Record(("requestId", i32), ("slotId", u8), ("special", flag)),
    FREEZE: Record(("isFrozen", flag)),
    FROZEN: Record(("uidIndex", i8), ("isFrozen", flag)),
    UPGRADE: empty,
    EQUIP: Record(("charInstId", i32), ("equipInstId", i32), ("replace", flag), ("unloadInstId", i32)),
    SELL: Record(("instId", i32), ("chessType", u8)),
    MOVE: Record(*positions),
    MOVED: Record(("uidIndex", u8), ("positions", Array(position)), ("bonds", Array(bond))),
    SP_PICK: Record(("slotId", u8)),
    SP_PICKED: Record(("pick", pick), ("finTs", i64), ("queueIndex", i8)),
    FREE_PICK: Record(("slotId", u8)),
    ENEMY_KILLED: kill,
    ENEMY_ESCAPED: Record(("enemyInstId", i32), ("isToken", flag)),
    LAYERS_ADDED: Record(("sourceInstId", i32), ("reqSeq", i16), ("layers", Array(bond_add))),
    ACTIONS: Record(("seq", i32), ("uidIndex", u8), ("actions", Array(action))),
    HISTORY: Record(("seq", i32)),
    HISTORY_STEPS: Record(("steps", Array(step))),
    STEP: step,
    USE_MAGIC: Record(("instId", i32), *positions),
    BOUGHT: Record(("requestId", i32), ("code", u8), ("preparation", Optional(preparation))),
    WATCH: Record(("uidIndex", u8)),
    STOP_WATCH: empty,
    WATCH_DEAD: Record(("requestId", i32)),
    WATCHED_DEAD: Record(("requestId", i32), ("uidIndex", u8), ("state", u8), ("preparation", preparation)),
    LIKE: Record(("uid", text)),
    CHAT: Record(("emojiGroup", text), ("emojiId", text)),
    BATTLE_REPORT: Record(
        ("round", u8), ("charStatus", Array(char_status)), ("infos", Array(battle_info)),
    ),
    PAUSE: empty,
    RESUME: empty,
    USE_SKILL: Record(("targetType", u8), ("params", ints)),
    QUICK_VIEW: empty,
    QUICK_VIEWS: Record(("views", Array(quick_view))),
    LEAVE: empty,
    LEFT: empty,
    TEAM_STATUS: team_status,
    BRIEF_READY: Record(("ready", flag)),
    CHOOSE_BAND: Record(("skip", flag), ("bandId", text)),
    BAND_CHOSEN: brief,
    CHOOSE_BONDS: Record(("optionId", i8)),
    BONDS_CHOSEN: Record(("optionId", i8)),
    OWN_CHARS: Record(("chessIdentifiers", shorts)),
    OWN_CHARS_CHOSEN: Record(("chessIdentifiers", shorts)),
    OWN_CHARS_REVOKE: empty,
}


def encode(message_id, value=None):
    """The whole frame of one message."""
    body = bytearray()
    MESSAGES[message_id].write(body, value or {})
    return HEAD.pack(len(body), message_id) + bytes(body)


def decode(message_id, body):
    value, end = MESSAGES[message_id].read(body, 0)
    if end != len(body):
        raise ValueError(f"Message {message_id} has {len(body) - end} bytes too many")
    return value


async def read_frame(reader):
    """The id and body of the next frame."""
    size, message_id = HEAD.unpack(await reader.readexactly(HEAD.size))
    if size > MAX_BODY:
        raise ValueError(f"Message {message_id} of {size} bytes is too long")
    return message_id, await reader.readexactly(size)
