# 多人同局：当日结算、过天、怪兽判定、选举（只能1人中举）

import random
from config import (
    SLOT_MACHINES,
    INCOME_WORK,
    INCOME_FAMILY_WORK,
    PAY_COST,
    MONTHLY_ALLIANCE_BONUS,
    ELECTION_WIN_DAILY_COINS,
    ALLIANCE_WIN_STREAK,
    MONSTER_DEATH_CHANCE_WHEN_BELOW,
    DEATH_ATTRIBUTE_RATIO,
    ELECTION_FAIL_ATTRIBUTE_RATIO,
    FAMILIES,
)
from room import get_room, add_room_log
from slot import get_or_create_slot_draw_for_room, run_slot_multi


def _apply_income_for_player(p, job_id, cfg, shared):
    """对单个玩家应用当日收入，修改 p/共享状态，并返回本条的 log 消息。"""
    pay_gain = cfg.get("pay_attribute_gain", 9)
    if job_id == "pay":
        if p["coins"] < PAY_COST:
            return None
        p["coins"] -= PAY_COST
        p["attribute"] += pay_gain
        return ("今日【氪金】，花费 %d 币，属性 +%d。" % (PAY_COST, pay_gain), "info")
    if job_id == "seer":
        # 观星师：多人局中略增自身属性，并提升房间共享的怪兽稳定度
        p["attribute"] += 1
        cur = shared.get("monster_stability", 0)
        shared["monster_stability"] = min(cur + 1, 5)
        return ("今日【观星师】，略增属性，并为本局积累稳定度。", "info")
    if job_id == "family" and p.get("family_id"):
        p["coins"] += INCOME_FAMILY_WORK
        return ("今日【家族工作】，获得 %d 币。" % INCOME_FAMILY_WORK, "info")
    p["coins"] += INCOME_WORK
    return ("今日【打工】，获得 %d 币。" % INCOME_WORK, "info")


def _check_monster_one(attribute, required):
    if attribute >= required:
        return True
    return random.random() >= MONSTER_DEATH_CHANCE_WHEN_BELOW


def resolve_day_room(room_id):
    """房主提交：结算本日（每人收入、投币结果），然后过天。"""
    room = get_room(room_id)
    if not room:
        return False

    shared = room["shared"]
    cfg = shared.get("config") or {}
    slot_draw, _ = get_or_create_slot_draw_for_room(room)

    # 1) 记录当日开始前的状态（用于计算净变化）
    before = {}
    for pid, p in room["players"].items():
        before[pid] = {
            "coins": p.get("coins", 0),
            "attribute": p.get("attribute", 0),
        }

    # 2) 每人当日收入
    for pid, p in room["players"].items():
        job_id = p.get("job") or "work"
        res = _apply_income_for_player(p, job_id, cfg, shared)
        if res:
            msg, typ = res
            add_room_log(room, "[%s] %s" % (p.get("name", pid), msg), typ)
        if p.get("has_printing_rights"):
            p["coins"] = p["coins"] + ELECTION_WIN_DAILY_COINS
            add_room_log(room, "[%s] 印制权收益 +%d 币。" % (p.get("name", pid), ELECTION_WIN_DAILY_COINS), "success")

    # 3) 收集所有下注并跑 slot
    player_bets = []
    for pid, p in room["players"].items():
        bet = p.get("today_bet")
        if bet and bet.get("amount", 0) > 0:
            player_bets.append((pid, bet["machine_id"], bet["amount"]))

    winning_machine, results, slot_draw = run_slot_multi(slot_draw, player_bets, alliance_bets_by_player=None)
    machine_name = SLOT_MACHINES[winning_machine]["name"]
    shared["last_winning_machine"] = winning_machine

    # 4) 应用投币结果到每人，并生成当日结果摘要（含净变化）
    day_result = []
    for pid, p in room["players"].items():
        r = results.get(pid, {"won": False, "reward": 0, "stake": 0})
        stake = r["stake"]
        if stake > 0:
            p["coins"] -= stake
            if r["won"]:
                p["coins"] += stake + r["reward"]
                p["win_streak"] = p.get("win_streak", 0) + 1
                add_room_log(room, "[%s] 投币获胜！拿回 %d 币 + 利润 %d 币。" % (p.get("name", pid), stake, r["reward"]), "success")
                if p.get("win_streak", 0) >= ALLIANCE_WIN_STREAK and not p.get("alliance"):
                    add_room_log(room, "[%s] 已连胜%d场，可创建联盟！" % (p.get("name", pid), ALLIANCE_WIN_STREAK), "info")
            else:
                p["win_streak"] = 0
                p["attribute"] = max(1, p["attribute"] - 2)
                add_room_log(room, "[%s] 投币未中，损失 %d 币。" % (p.get("name", pid), stake), "danger")
        else:
            p["attribute"] = max(1, p["attribute"] + 1)

        p["today_bet"] = None
        p["ready"] = False
        p["days_survived"] = p.get("days_survived", 0) + 1
        p["total_days_survived"] = p.get("total_days_survived", 0) + 1

        before_state = before.get(pid, {"coins": 0, "attribute": 0})
        coins_before = before_state["coins"]
        attr_before = before_state["attribute"]
        coins_delta = p["coins"] - coins_before
        attr_delta = p["attribute"] - attr_before

        day_result.append({
            "player_id": pid,
            "name": p.get("name", "?"),
            "coins": p["coins"],
            "attribute": p["attribute"],
            "slot_won": r["won"],
            "stake": stake,
            "reward": r["reward"],
            "coins_before": coins_before,
            "attribute_before": attr_before,
            "coins_delta": coins_delta,
            "attribute_delta": attr_delta,
        })

    add_room_log(room, "本日投币机获胜：%s。" % machine_name, "info")
    # 四大家族当日投币汇总
    if slot_draw and slot_draw.get("family_per"):
        family_per = slot_draw["family_per"]
        parts = []
        for i, amount in enumerate(family_per):
            if amount > 0:
                parts.append("%s%d币" % (SLOT_MACHINES[i]["name"], amount))
        if parts:
            add_room_log(room, "四大家族本日下注分布：" + "，".join(parts) + "。", "info")

    # 按硬币与属性排名（降序，同分并列名次）
    sorted_by_coins = sorted(day_result, key=lambda x: x["coins"], reverse=True)
    sorted_by_attr = sorted(day_result, key=lambda x: x["attribute"], reverse=True)
    coins_rank = {}
    last_coins = None
    last_rank = 0
    for idx, r in enumerate(sorted_by_coins, start=1):
        c = r["coins"]
        if c != last_coins:
            last_rank = idx
            last_coins = c
        coins_rank[r["player_id"]] = last_rank
    attr_rank = {}
    last_attr = None
    last_arank = 0
    for idx, r in enumerate(sorted_by_attr, start=1):
        a = r["attribute"]
        if a != last_attr:
            last_arank = idx
            last_attr = a
        attr_rank[r["player_id"]] = last_arank

    for r in day_result:
        pid = r["player_id"]
        r["coins_rank"] = coins_rank.get(pid)
        r["attribute_rank"] = attr_rank.get(pid)

    shared["day_result"] = day_result

    # 4) 过天
    shared["day"] = shared["day"] + 1
    shared["slot_draw"] = None
    shared["slot_scene"] = None

    if shared["day"] > 30:
        required = shared.get("monster_required", 222)
        for pid, p in room["players"].items():
            safe = _check_monster_one(p["attribute"], required)
            if not safe:
                p["attribute"] = max(1, int(p["attribute"] * DEATH_ATTRIBUTE_RATIO))
                p["days_survived"] = 0
                add_room_log(room, "[%s] 月末未达标被沙雕，属性降至1%%。" % p.get("name", pid), "danger")
            else:
                if p["attribute"] >= required:
                    add_room_log(room, "[%s] 月末判定达标，安全。" % p.get("name", pid), "success")

        shared["day"] = 1
        shared["month"] = shared["month"] + 1
        if shared["month"] > 12:
            shared["month"] = 1
            shared["year"] = shared["year"] + 1
        _start_new_month_room(room)

    shared["day_result"] = day_result
    return True


def _start_new_month_room(room):
    shared = room["shared"]
    cfg = shared.get("config") or {}
    add_room_log(room, "——— 第 %d 年 %d 月 ———" % (shared["year"], shared["month"]), "info")

    prev = shared.get("monster_required", cfg.get("monster_first_month_required", 222))
    inc_min = cfg.get("monster_month_inc_min", 99)
    inc_max = cfg.get("monster_month_inc_max", 166)
    stability = shared.get("monster_stability", 0)
    if stability > 0:
        mid = (inc_min + inc_max) // 2
        shared["monster_required"] = prev + mid
        shared["monster_stability"] = stability - 1
        add_room_log(room, "本月怪兽增幅受到观星影响，约稳定在 %d 点。" % mid, "info")
    else:
        shared["monster_required"] = prev + random.randint(inc_min, inc_max)

    for pid, p in room["players"].items():
        p["alliance_bonus_received_this_month"] = False
        if p.get("alliance") and not p.get("family_id"):
            p["coins"] += MONTHLY_ALLIANCE_BONUS
            add_room_log(room, "[%s] 联盟月度奖励 +%d 币。" % (p.get("name", pid), MONTHLY_ALLIANCE_BONUS), "success")

    min_attr = cfg.get("election_attribute_min", 999)
    eligible = [
        (pid, p) for pid, p in room["players"].items()
        if shared["year"] >= 2 and p["attribute"] >= min_attr and not p.get("election_done")
    ]
    for pid, p in eligible:
        p["election_eligible"] = True

    if eligible:
        _run_election_room_one_winner(room, eligible)


def _run_election_room_one_winner(room, eligible):
    """多人选举：符合条件都可参加，只能1人中举。"""
    from config import ELECTION_FAIL_ATTRIBUTE_RATIO
    if not eligible:
        return
    shared = room["shared"]
    # 按属性加权随机选一名中举
    total_weight = sum(p["attribute"] for _, p in eligible)
    r = random.uniform(0, total_weight)
    for pid, p in eligible:
        r -= p["attribute"]
        if r <= 0:
            winner_id = pid
            break
    else:
        winner_id = eligible[-1][0]

    for pid, p in eligible:
        p["election_done"] = True
        if pid == winner_id:
            p["election_won"] = True
            p["has_printing_rights"] = True
            add_room_log(room, "[%s] 选举中举！获得印制权与每日9币。" % p.get("name", pid), "success")
        else:
            p["election_won"] = False
            p["attribute"] = max(1, int(p["attribute"] * ELECTION_FAIL_ATTRIBUTE_RATIO))
            add_room_log(room, "[%s] 选举未中，属性降至十分之一。" % p.get("name", pid), "danger")
