def flax_task_credit(node_id, completed_tasks, *, can_continue, success, credited) -> int:
    if node_id != "sandbox_2_node_14" or credited or not (can_continue or success):
        return 0
    if "quest_stage14_1" in completed_tasks:
        # Preserve the local two-unit proxy until actual flax harvests can be identified.
        return 2
    return 0
