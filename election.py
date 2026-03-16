# 属性达到界限时第二年起可参加选举；失败属性1/10，成功获得印制权+每日9币

from config import ELECTION_FAIL_ATTRIBUTE_RATIO
from state import get_state, add_log, get_base_config


def check_election_eligible():
    s = get_state()
    min_attr = get_base_config()["election_attribute_min"]
    if s["year"] >= 2 and s["attribute"] >= min_attr and not s["election_done"]:
        s["election_eligible"] = True


def run_election():
    s = get_state()
    if not s.get("election_eligible") or s.get("election_done"):
        return
    win_chance = min(0.75, 0.3 + s["attribute"] / 2000 * 0.4)
    import random
    won = random.random() < win_chance
    s["election_done"] = True
    s["election_won"] = won
    if won:
        s["has_printing_rights"] = True
        add_log("选举成功！获得奖励印制权与每日9硬币。", "success")
    else:
        s["attribute"] = max(1, int(s["attribute"] * ELECTION_FAIL_ATTRIBUTE_RATIO))
        add_log("选举失败，属性变为原来的十分之一。", "danger")
