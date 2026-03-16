# 连胜9场可创建联盟(99人上限)，盟内跟盟主投币(每人至少3枚)，获胜3倍奖励

import random
from config import ALLIANCE_WIN_STREAK, ALLIANCE_MAX_MEMBERS, ALLIANCE_MIN_BET
from state import get_state, add_log


def can_create_alliance():
    s = get_state()
    return s.get("win_streak", 0) >= ALLIANCE_WIN_STREAK and not s.get("alliance")


def create_alliance():
    if not can_create_alliance():
        return False
    s = get_state()
    member_count = 10 + random.randint(0, 40)
    s["alliance"] = {
        "id": "a" + str(id(s)),
        "name": "我的联盟",
        "is_leader": True,
        "members": member_count,
        "win_streak": s["win_streak"],
    }
    s["win_streak"] = 0
    add_log(f"连胜{ALLIANCE_WIN_STREAK}场！已创建联盟，当前模拟成员 {member_count} 人。", "success")
    return True


def get_simulated_alliance_bets(player_bet):
    s = get_state()
    if not s.get("alliance") or not player_bet or player_bet.get("amount", 0) < ALLIANCE_MIN_BET:
        return []
    n = min(s["alliance"].get("members", 10), ALLIANCE_MAX_MEMBERS)
    return [
        {"machine_id": player_bet["machine_id"], "amount": ALLIANCE_MIN_BET + random.randint(0, 3)}
        for _ in range(n)
    ]
