"""act1sandbox 沙中之火: first-day choices and voluntary resupply through map events."""
from ....push_message import toast
from . import endings, encounters, stamina, tech, visitors
from .goods import PREFIX, kind_of
from .map import COLLECT, market_node
from .parts import Part
from .table import rules, topic_data
from .world import _renew


SOURCE = "opening-preparation"
_START, _SUPPLY = "event_prepare", "event_supply"
# The two ending rewards follow their story chains. The other branches are independent.
_FOLLOWS = {6: (7, 8, 9, 10, 11), 7: (8,), 9: (10, 11), 10: (11,), 12: (13, 9, 10, 11)}
_KEEP = {n: f"{PREFIX}craft_{n}" for n in range(6, 15)}


def add_pages(detail):
    """Three choices at most per scene, like the original events."""
    def page(key, title, text, *buttons):
        scene, ids = "scene_" + key, []
        for action, label in buttons:
            choice = "choice_" + action
            ids.append(choice)
            detail["eventChoiceData"][choice] = {
                "choiceId": choice, "type": "NEXT", "costAction": 0, "title": label, "desc": "", "expeditionId": None,
            }
        detail["eventSceneData"][scene] = {
            "eventSceneId": scene, "title": title, "desc": text, "choiceIds": ids,
        }

    for key, title in ((_START, "开局整备"), (_SUPPLY, "饮料补给")):
        detail["eventData"][key] = {
            "eventId": key, "type": "EVENT", "iconId": "adventure", "iconName": title,
            "enterSceneId": "scene_" + key.removeprefix("event_"),
        }
    page("prepare", "开局整备", "首次行动或制作前，可调整跨域通讯物资、分配定向点数、整理奇缘信物。"
         "跳过时保留自动携带的物资，点亮未指定保留的研究项目，保留全部信物。",
         ("prepare_begin", "逐项查看"), ("prepare_skip", "按默认方案出发"))
    page("supply", "饮料补给 · 已关闭", "是否允许本局出击和派遣时为体力不足的干员自动使用高能有机饮料？"
         "每人每天限一次，每次恢复1点。可随时返回此处关闭。",
         ("supply_on", "允许本局按需饮用"), ("supply_leave", "暂不调整"))
    page("supply_on", "饮料补给 · 已开启", "本局出击和派遣时会为体力不足的干员按需补充饮料，每人每天限一次。",
         ("supply_off", "关闭自动饮用"), ("supply_leave", "暂不调整"))
    page("transfer", "跨域通讯", "已按装置优先、稀有度优先自动携带。重新选择后，只有确认清单才会替换。",
         ("transfer_start", "重新选择"), ("transfer_skip", "保留自动清单"))
    items = topic_data()["official"]["itemData"]
    for item, row in items:
        if row["itemType"] in ("BUILDING", "TACTICAL", "FOOD"):
            page("pack_" + item, "跨域通讯", row["itemName"] + "\n" + (row["itemUsage"] or ""),
                 ("pack_one", "带一件"), ("pack_all", "尽量带满"), ("pack_skip", "跳过余下的这一项"))
    page("packed", "跨域通讯", "已选物资暂存。继续挑选或确认清单，未选择的物资将留在上一局。",
         ("pack_more", "继续挑选"), ("pack_done", "确认清单"), ("pack_again", "清空重选"))
    page("packed_last", "跨域通讯", "已到容量上限或已看完所有物资。确认后替换自动清单。",
         ("pack_done", "确认清单"), ("pack_again", "清空重选"), ("transfer_skip", "保留自动清单"))
    for key, goal in rules()["research"]:
        name = detail["developmentData"][key]["techName"]
        page(key, "定向点数 · " + name, goal + "\n可直接点亮对应节点，无需满足前置条件或消耗建设点数。",
             ("light_" + key, "直接点亮"), ("later_" + key, "保留到下一局"))
    for n, key in _KEEP.items():
        title = items[key]["itemName"]
        after = "、".join(items[_KEEP[i]]["itemName"] for i in _FOLLOWS.get(n, ()))
        page(key, "奇缘信物 · " + title, items[key]["itemUsage"],
             ("keep_" + key, "保留"), ("ask_" + key, "查看丢弃影响"), ("keep_all", "保留余下信物"))
        page("drop_" + key, "丢弃" + title + "？", "将重置相关剧情进度，无法撤销。"
             + ("已持有的后续信物也会丢弃：" + after if after else ""),
             ("keep_" + key, "保留"), ("drop_" + key, "确认丢弃"))


def install_supply(world):
    if "autoDrink" in world.run:
        return
    world.run["autoDrink"] = False
    encounters.add_pin(world, market_node(world), _SUPPLY, SOURCE)
    stamina.show(world)


def _created(world):
    install_supply(world)
    held = world.theme["bag"]["craft"].copy()
    queue = [key for key in _KEEP.values() if key in held]
    if "transfer" in world.run or tech.pending(world) or queue:
        node = next(key for key, row in world.main["map"]["node"]
                    if row["type"] == COLLECT and row["relate"]["depth"] == 1)
        world.run["prepare"] = {"node": node, "keepsakes": queue, "later": []}
        encounters.add_pin(world, node, _START, SOURCE)


def _close(world):
    state = world.run.pop("prepare")
    for key in list(tech.pending(world)):
        if key not in state["later"]:
            tech.use_point(world, key)
    world.run.pop("transfer", None)
    pins, node = world.main["event"]["node"], state["node"]
    pins[node] = [row for row in pins[node].copy() if row["id"] != _START]


def before_action(world, name, request):
    if "prepare" not in world.run or name in ("createGame", "setSquad", "settleDay"):
        return
    if name == "eventChoice" and request.get("eventId") in (_START, _SUPPLY):
        return
    _close(world)


def _apply_transfer(world, picked):
    # No spending or production is allowed between the preview and this replacement.
    food, goods = {}, {"building": {}, "tactical": {}}
    for row in picked:
        if "sub" in row:
            food[f"f_{len(food) + 1}"] = row
        else:
            goods[kind_of(row["id"]).lower()][row["id"]] = row["count"]
    kitchen, build = world.theme["cook"]["food"], world.theme["build"]
    _renew(kitchen, food, kitchen.copy())
    for kind, items in goods.items():
        _renew(build[kind], items, build[kind].copy())


def _pack(plan, name):
    items = topic_data()["official"]["itemData"]
    if name in ("transfer_start", "pack_again"):
        plan.pop("taken", None)
        plan.update(index=0, picked=[], room=plan["slots"])
    if name in ("pack_one", "pack_all", "pack_skip"):
        stack = plan["stock"][plan["index"]]
        left = stack["count"] - plan.get("taken", 0)
        if name != "pack_skip":
            count = 1 if name == "pack_one" else min(left, plan["room"])
            if "taken" in plan:
                plan["picked"][-1]["count"] += count
            else:
                plan["picked"].append({**stack, "count": count})
            plan["room"] -= count
            plan["taken"] = plan["picked"][-1]["count"]
            left -= count
        if not left or name == "pack_skip":
            plan.pop("taken", None)
            plan["index"] += 1
        last = not plan["room"] or plan["index"] == len(plan["stock"])
        return ("packed_last" if last else "packed"), f"已选{plan['slots'] - plan['room']}件，还可带{plan['room']}件。"
    stack = plan["stock"][plan["index"]]
    sub = "、".join(items[key]["itemName"] for key in stack.get("sub", []))
    return "pack_" + stack["id"], f"{sub} 可选{stack['count'] - plan.get('taken', 0)}件，剩余{plan['room']}格。"


def choose(world, rows, row, name):
    message = ""
    if row["id"] == _SUPPLY:
        if name != "supply_leave":
            world.run["autoDrink"] = name == "supply_on"
            stamina.show(world)
            row["scene"] = "scene_supply_on" if world.run["autoDrink"] else "scene_supply"
            world.main["event"]["node"][market_node(world)] = rows
        return {"success": True, "items": [], "finish": True}
    state = world.run["prepare"]
    if name in ("prepare_skip", "keep_all"):
        _close(world)
        return {"success": True, "items": [], "finish": True}
    scene = None
    if name in ("transfer_skip", "pack_done"):
        plan = world.run.pop("transfer")
        if name == "pack_done":
            _apply_transfer(world, plan["picked"])
    elif name == "transfer_start" or name.startswith("pack_"):
        scene, message = _pack(world.run["transfer"], name)
    elif name.startswith("light_"):
        tech.use_point(world, name.removeprefix("light_"))
    elif name.startswith("later_"):
        state["later"].append(name.removeprefix("later_"))
    elif name.startswith("ask_"):
        scene = "drop_" + state["keepsakes"][0]
    elif name.startswith("keep_"):
        state["keepsakes"].pop(0)
    elif name.startswith("drop_"):
        key = state["keepsakes"][0]
        number = int(key.rsplit("_", 1)[1])
        removed = {key, *(_KEEP[i] for i in _FOLLOWS.get(number, ()))} & set(world.theme["bag"]["craft"].copy())
        visitors.forget(world, removed)
        endings.discard_keepsakes(world, removed)
        state["keepsakes"] = [item for item in state["keepsakes"] if item not in removed]
    if not scene:
        pending = [key for key in tech.pending(world) if key not in state["later"]]
        pages = (["transfer"] if "transfer" in world.run else []) + pending + state["keepsakes"]
        scene = pages[0] if pages else None
    if scene:
        row["scene"] = "scene_" + scene
        world.main["event"]["node"][state["node"]] = rows
    else:
        _close(world)
    reply = {"success": True, "items": [], "finish": not scene}
    return toast(message, **reply) if message else reply


ENTRY = Part(id="preparation", created=_created)
