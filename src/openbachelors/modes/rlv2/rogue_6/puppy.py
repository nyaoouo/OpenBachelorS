"""独活: the dog leads to the 应急助力 of the floor, or tells where it stands."""
from .employ import EMPLOY


FOLLOW, ASK = "choice_ro6_task2_3", "choice_ro6_task2_4"


class PuppyMixin:
    def heed_puppy(self, current, choice):
        """After the event is closed: uncover the open 应急助力, and walk there for free; nothing without one."""
        if choice not in (FOLLOW, ASK) or current["player"]["state"] != "WAIT_MOVE":
            return
        zone = current["map"]["zones"][str(current["player"]["cursor"]["zone"])]
        camp = next(
            (node for _, node in zone["nodes"] if node["type"] == EMPLOY and not self.node_completed(node)),
            None,
        )
        if camp is None:
            return
        self.uncover_node(current, camp)
        if choice == FOLLOW:
            self.stand_on_node(current, camp)
            if self.nonempty_resident(camp):
                self.offer_battle(current, self.node_stage(camp))
            else:
                self.enter_employ_node()
