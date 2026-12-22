from pydantic import BaseModel, ConfigDict, StrictBool

from ..base import Feature, SettingSpec


SETTING = "permanentSideStoryMedals"
SCOPE = "permanent-side-story-medals"


class PermanentMedalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


def _normalize(value):
    if type(value) is not bool:
        raise ValueError(f"资源设置 {SETTING} 必须是开关。")
    return value


def _stock_members(inputs):
    from .patch import phase_member_names

    return tuple(phase_member_names(inputs))


def _build(inputs, read_member):
    from .patch import build_phase_tables

    return build_phase_tables(inputs, read_member)


def _admin_view(desired, active_settings):
    settings = active_settings or {}
    active = settings.get(SETTING) is True
    state = settings.get(SETTING + "PhaseState")
    effective = active and state in ("exposed", "idle")
    return {
        "enabled": desired[SETTING], "active": active, "effective": effective,
        "reason": f"资源表未能写入（{state}）。" if active and not effective else None,
    }


def _resource_refresh_due(settings, timestamp):
    next_change = settings.get(SETTING + "NextChange")
    return next_change is not None and next_change <= timestamp


def _publish_battle_progress(player_data, suite, timestamp):
    from ...util.opening_medals import set_opening_medal_progress, show_opening_medal_zero
    from .battle_rules import progress_values

    for medal_id, (current, target) in progress_values(player_data, suite, timestamp).items():
        if current:
            set_opening_medal_progress(player_data, medal_id, current, target)
        else:
            show_opening_medal_zero(player_data, medal_id, target)


def _award_mechanic_progress(player_data, suite, timestamp):
    from .mechanics import qualifying_medals
    from .progress import award_suite_medals

    qualifying = qualifying_medals(player_data, suite)
    if qualifying:
        award_suite_medals(player_data, suite, qualifying, timestamp)


def _battle_started(player_data, attempt, request_json):
    from .battle_rules.deepsea_components import capture

    capture(player_data, attempt, request_json)


def _battle_settled(player_data, attempt, summary, timestamp):
    from ...util.opening_guide import STAGE_STATES
    from .availability import available_suite
    from .battle_rules import qualifying_medals
    from .events import record_event_battle
    from .progress import award_stage_medals, award_suite_medals

    if attempt["completeState"] < STAGE_STATES["PASS"]:
        return
    if "openedRetro" not in attempt:
        record_event_battle(player_data, attempt, summary, timestamp)
        return
    suite = available_suite(attempt["openedRetro"]["retroId"], timestamp)
    if suite is not None:
        award_stage_medals(player_data, suite, timestamp)
        _award_mechanic_progress(player_data, suite, timestamp)
        qualifying = qualifying_medals(player_data, suite, attempt, summary, timestamp)
        award_suite_medals(player_data, suite, qualifying, timestamp)
        _publish_battle_progress(player_data, suite, timestamp)


def _retro_reward_claimed(player_data, retro_id, reward_id, timestamp):
    from .claims import award_claimed_retro_medals

    award_claimed_retro_medals(player_data, retro_id, timestamp, reward_id=reward_id)


def _retro_reward_requested(player_data, retro_id, reward_id, timestamp):
    from .claims import claim_phase_row

    return claim_phase_row(player_data, retro_id, reward_id, timestamp)


def _retro_story_finished(player_data, retro_id, stage_id, timestamp):
    from .mechanics import record_story_finish

    record_story_finish(player_data, retro_id, stage_id, timestamp)


def _retro_progressed(player_data, retro_id, timestamp):
    from ...util.opening_retro import opening_retro_opened
    from .availability import available_suite
    from .claims import sync_phase_state

    suite = available_suite(retro_id, timestamp)
    if suite is not None and opening_retro_opened(player_data, retro_id, timestamp):
        sync_phase_state(player_data, retro_id, timestamp)
        _award_mechanic_progress(player_data, suite, timestamp)


def _retro_synced(player_data, timestamp, include_progress):
    from ...util.opening_retro import opening_retro_opened
    from .availability import available_suite
    from .claims import award_claimed_retro_medals, sync_phase_state
    from .progress import award_stage_medals

    for retro_id, _ in player_data["retro"]["block"]:
        if not opening_retro_opened(player_data, retro_id, timestamp):
            continue
        suite = available_suite(retro_id, timestamp)
        if suite is not None:
            award_stage_medals(player_data, suite, timestamp)
            award_claimed_retro_medals(player_data, retro_id, timestamp)
            sync_phase_state(player_data, retro_id, timestamp)
            _award_mechanic_progress(player_data, suite, timestamp)
            if include_progress:
                _publish_battle_progress(player_data, suite, timestamp)


FEATURE = Feature(
    id=SCOPE,
    setting=SettingSpec(SCOPE, SETTING, False, PermanentMedalInput, lambda data: data["enabled"], _normalize),
    generator_tables=("activity_table.json", "item_table.json", "medal_table.json", "retro_table.json", "zone_table.json"),
    stock_members=_stock_members,
    build=_build,
    admin_view=_admin_view,
    battle_started=_battle_started,
    battle_settled=_battle_settled,
    retro_reward_claimed=_retro_reward_claimed,
    retro_reward_requested=_retro_reward_requested,
    retro_synced=_retro_synced,
    retro_progressed=_retro_progressed,
    retro_story_finished=_retro_story_finished,
    resource_refresh_due=_resource_refresh_due,
)
