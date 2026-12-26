"""rogue_6 沉沦者的黑流树海: what the MASTER nodes (特勤培训) of 机械师 give a run, by the items rogue_6_somaster_*."""
from ....special_operator.in_run import reached_items, squad_source
from ....util.player_data import player_data_template
from ..game import RUN_PROGRESS, roguelike_theme
from ..relics import relic_fields
from .employ import EMPLOY_CHAR_TYPE, ZONE_GRANT_KEY
from .scrap import current_scrap


MCNIST = "char_4230_mcnist"
# master -> the number of its item at each level; the table links them by the texts of the items only.
HELD = {"master_mcnist_1": (1, 2, 3), "master_mcnist_4": (4, 5, 6), "master_mcnist_6": (7,)}
RECRUITED, PROMOTED = "recruit_reward", "upgrade_reward"
PAID = "masterRewards"


class MasterMixin:
    """The items of 机械师, held from the squad on; the Blackflow manager calls the other two."""

    def squad_chosen(self, current):
        super().squad_chosen(current)
        for item_id in reached_items(self.player_data, MCNIST, HELD):
            self.add_run_relic(item_id)

    def master_fields(self, current, key):
        return list(relic_fields(roguelike_theme(self.theme_id), current["inventory"], key, types=("FEATURE",)))

    def pay_master_rewards(self, current):
        """What he brings, each once; before the first floor there is no parts box to put it in."""
        # LOCAL: hired for one battle he brings nothing.
        joined = next((
            char for _, char in current["troop"]["chars"]
            if char["charId"] == MCNIST and char["type"] != EMPLOY_CHAR_TYPE
        ), None)
        if joined is None or current_scrap(self.player_data) is None:
            return
        paid = self.player_data.extra_save.save_obj[RUN_PROGRESS].setdefault(PAID, [])
        for key in (RECRUITED, PROMOTED) if joined["upgradePhase"] else (RECRUITED,):
            if key in paid:
                continue
            paid.append(key)
            for fields in self.master_fields(current, key):
                # Such a row repeats the reward of the promotion for one recruited promoted.
                if "upgrade_phase" not in fields:
                    self.grant_event_reward(current, fields["id"]["valueStr"], int(fields["count"]["value"]))

    def hire_master_support(self, current):
        """On the first floor he comes along for one battle, unless the squad has him."""
        for fields in self.master_fields(current, ZONE_GRANT_KEY):
            char_id = fields["id"]["valueStr"]
            if all(char["charId"] != char_id for _, char in current["troop"]["chars"]):
                # LOCAL: in the growth of the player's own copy, as 特勤分队 brings him.
                source = squad_source(self.player_data, char_id, player_data_template["troop"]["chars"])
                inst_id = self.hire_operator(current, char_id, source)
                self.record_node_fact("employ_hire", charId=char_id, charInstId=inst_id, source=ZONE_GRANT_KEY)
