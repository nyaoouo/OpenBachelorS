"""`battle_fail_protect`: a held relic which keeps a run alive after a lost battle, once."""
from . import theme_of
from .effects import RelicEffect
from .game import opening_roguelike_theme
from .items import apply_run_resource
from .recruit import mark_relic_spent


KEY = "battle_fail_protect"


def _unspent_protection(theme, inventory):
    """(slot, blackboard) of the first held relic which can still protect, else None."""
    for slot, held in inventory["relic"]:
        if held["id"] not in theme["relics"] or "spent" in held and held["spent"]:
            continue
        for _, buff in theme["relics"][held["id"]]["buffs"]:
            if buff["key"] == KEY:
                return slot, {field["key"]: field for _, field in buff["blackboard"]}
    return None


def _zone_led_to(fields, zone_id):
    """The zone the `portal` blackboard names for this zone, `zone:target,...`."""
    if "portal" not in fields:
        return None
    return dict(pair.split(":") for pair in fields["portal"]["valueStr"].split(",")).get(zone_id)


def _spend(current, slot, fields, life_capped):
    apply_run_resource(current["player"]["property"], "HP", int(fields["hp"]["value"]), hp_cap=life_capped)
    mark_relic_spent(current, slot)
    # The client's relic row shows a used relic by this field.
    current["inventory"]["relic"][slot]["used"] = True


def survive_by_relic(route, current, stage):
    """After a lost battle which would end the run: spend a relic; never at a boss or a floor's last node."""
    if stage["isBoss"] or "zone_end" in route.get_current_node():
        return False
    found = _unspent_protection(opening_roguelike_theme(route.theme_id), current["inventory"])
    if found is None:
        return False
    slot, fields = found
    _spend(current, slot, fields, route.life_capped)
    if route.fail_protect_zones:
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        if target := _zone_led_to(fields, zone["id"]):
            route.enter_fail_protect_zone(current, target)
    return True


def _droppable(theme, fields, troop):
    """A relic which leads to a zone waits until its theme can take the run there."""
    theme_id = theme["gameConst"]["goldItemId"].removesuffix("_gold")
    return "portal" not in fields or theme_of(theme_id).manager.fail_protect_zones


EFFECTS = (RelicEffect(id=KEY, droppable=_droppable),)
