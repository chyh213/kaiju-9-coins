# 主流程：每日收入 -> 投币(选1台投任意金币) -> 结算 -> 过天；月初怪兽、选举、联盟奖励

import random
from config import (
    SLOT_MACHINES,
    ELECTION_WIN_DAILY_COINS,
    ALLIANCE_WIN_STREAK,
)
from state import get_state, add_log, get_base_config
from income import get_available_jobs, receive_daily_income, receive_monthly_alliance_bonus
from slot import run_slot
from alliance import get_simulated_alliance_bets, create_alliance, can_create_alliance
from monsters import check_monsters, apply_death_penalty
from election import check_election_eligible, run_election
from events import try_trigger_event


def resolve_day():
    s = get_state()
    job_id = s.get("job") or "work"
    receive_daily_income(job_id)

    if s.get("has_printing_rights"):
        s["coins"] += ELECTION_WIN_DAILY_COINS
        add_log(f"印制权收益 +{ELECTION_WIN_DAILY_COINS} 币。", "success")

    player_bet = s.get("today_bet") if (s.get("today_bet") and s["today_bet"].get("amount", 0) > 0) else None
    alliance_bets = []
    if s.get("alliance") and s["alliance"].get("is_leader") and player_bet:
        alliance_bets = get_simulated_alliance_bets(player_bet)

    slot_draw = s.get("slot_draw")
    winning_machine, player_won, player_reward, player_stake = run_slot(player_bet, alliance_bets, slot_draw=slot_draw)
    machine_name = SLOT_MACHINES[winning_machine]["name"]
    s["last_winning_machine"] = winning_machine

    # 四大家族当日投币汇总（按机台）
    if slot_draw and slot_draw.get("family_per"):
        family_per = slot_draw["family_per"]
        parts = []
        for i, amount in enumerate(family_per):
            if amount > 0:
                parts.append(f"{SLOT_MACHINES[i]['name']}{amount}币")
        if parts:
            add_log("四大家族本日下注分布：" + "，".join(parts) + "。", "info")

    if player_bet and player_stake > 0:
        s["coins"] -= player_stake
        if player_won:
            s["coins"] += player_stake + player_reward
            s["win_streak"] = s.get("win_streak", 0) + 1
            my_name = SLOT_MACHINES[player_bet["machine_id"]]["name"]
            add_log(f"投币获胜！{my_name} 中选，拿回 {player_stake} 币 + 利润 {player_reward} 币。", "success")
            if s.get("win_streak", 0) >= ALLIANCE_WIN_STREAK and not s.get("alliance"):
                add_log(f"已连胜 {s['win_streak']} 场，可创建联盟！", "info")
        else:
            s["win_streak"] = 0
            s["attribute"] = max(1, s["attribute"] - 2)
            add_log(f"投币未中，{machine_name} 获胜，损失 {player_stake} 币。", "danger")
    else:
        s["attribute"] = max(1, s["attribute"] + 1)
        add_log(f"本日投币机获胜：{machine_name}。（未参与投币）", "info")

    # 投币胜负统计 & 冷手连跪
    stats = s.get("month_stats") or {}
    stats.setdefault("bet_win_days", 0)
    stats.setdefault("bet_lose_days", 0)
    if player_bet and player_stake > 0:
        if player_won:
            stats["bet_win_days"] += 1
            s["bet_cold_streak"] = 0
        else:
            stats["bet_lose_days"] += 1
            s["bet_cold_streak"] = int(s.get("bet_cold_streak", 0)) + 1
    else:
        s["bet_cold_streak"] = 0
    s["month_stats"] = stats

    # 成就：连续3天投币全凉 -> 冷手大师
    if s.get("bet_cold_streak", 0) >= 3 and "cold_master" not in s.get("achievements", []):
        s.setdefault("achievements", []).append("cold_master")
        s.setdefault("city_titles", []).append("冷手大师")
        add_log("【成就达成】连续三天投币全凉，城中赌坊送你一个新绰号『冷手大师』。", "info")

    # 成就：百币富户 & 老衡城人 & 盟约之首
    ach = s.get("achievements") or []
    if s["coins"] >= 100 and "rich_100" not in ach:
        s.setdefault("achievements", []).append("rich_100")
        s.setdefault("city_titles", []).append("百币富户")
        add_log("【成就达成】你手中硬币一度破百，被邻里称作『百币富户』。", "success")
    if s.get("total_days_survived", 0) >= 365 and "long_runner" not in ach:
        s.setdefault("achievements", []).append("long_runner")
        s.setdefault("city_titles", []).append("老衡城人")
        add_log("【成就达成】你在衡城的足迹已满一年，人们开始称你为『老衡城人』。", "info")
    if s.get("alliance") and s["alliance"].get("is_leader") and "alliance_leader" not in ach:
        s.setdefault("achievements", []).append("alliance_leader")
        s.setdefault("city_titles", []).append("盟约之首")
        add_log("【成就达成】你成功创建联盟，众人推你为『盟约之首』。", "success")

    s["today_bet"] = None
    s["days_survived"] = s.get("days_survived", 0) + 1
    s["total_days_survived"] = s.get("total_days_survived", 0) + 1
    next_day()


def next_day():
    s = get_state()
    s["day"] += 1
    s["coins"] = max(0, s["coins"])
    s["slot_draw"] = None
    s["slot_scene"] = None

    if s["day"] > 30:
        # 月末判定：先判断属性是否达标，再处理（此时仍在本月）
        safe, required = check_monsters()

        # 旧算盘：差一点点时有机会保底
        if not safe and "abacus" in (s.get("items") or []) and s["attribute"] >= required - 10:
            if random.random() < 0.3:
                safe = True
                add_log(
                    f"本月怪兽要求 ≥ {required}，本应被沙雕，但旧算盘帮你算错了一笔，侥幸躲过。",
                    "info",
                )

        if safe:
            if s["attribute"] >= required:
                add_log(f"月末判定：本月怪兽要求 ≥ {required}，属性达标，安全。", "success")
            else:
                add_log(f"月末判定：本月要求 ≥ {required}，未达标但侥幸躲过。", "info")
        else:
            add_log(f"月末判定：本月要求 ≥ {required}，当前 {s['attribute']}，未达标被沙雕。", "danger")
            apply_death_penalty()

        s["day"] = 1
        s["month"] += 1
        if s["month"] > 12:
            s["month"] = 1
            s["year"] += 1
        start_new_month()
    try_trigger_event()  # 每日有机会触发事件


def start_new_month():
    """进入新月后：更新当月怪兽要求（每月+rand(99,166)）、联盟奖励、选举等"""
    s = get_state()

    # 这里的 month_stats 记录的是“刚刚过去”的那个自然月
    stats = s.get("month_stats") or {}
    wins = int(stats.get("bet_win_days", 0) or 0)
    loses = int(stats.get("bet_lose_days", 0) or 0)
    deaths = int(stats.get("monster_deaths", 0) or 0)

    # 连续安全月 & 成就：护城者
    if deaths == 0:
        s["safe_month_streak"] = int(s.get("safe_month_streak", 0)) + 1
    else:
        s["safe_month_streak"] = 0

    if s.get("safe_month_streak", 0) >= 3 and "safe_3_months" not in s.get("achievements", []):
        s.setdefault("achievements", []).append("safe_3_months")
        s.setdefault("city_titles", []).append("护城者")
        add_log("【成就达成】连续三月怪兽未曾得逞，你被坊间称为『护城者』。", "success")

    # 年度统计：记录本月是安全还是被沙雕
    year_stats = s.get("year_stats") or {}
    if deaths == 0:
        year_stats["months_safe"] = int(year_stats.get("months_safe", 0)) + 1
    else:
        year_stats["months_unsafe"] = int(year_stats.get("months_unsafe", 0)) + 1
    s["year_stats"] = year_stats

    # 《城中小报》 + 月度简报
    snippets = []
    if wins >= 5:
        snippets.append(f"据不可靠统计，本月你有 {wins} 天押中投币机，附近摊贩开始把你当风向标。")
    if loses >= 3:
        snippets.append(f"坊间传言有人用硬币换教训多达 {loses} 次，疑似你本人。")
    if deaths > 0:
        snippets.append(f"怪兽专栏：本月怪兽成功沙雕你 {deaths} 次，城中孩童已将你的事迹编成歌谣。")
    if snippets:
        add_log("《城中小报》：" + " ".join(snippets), "info")
        # 存一份月度简报（概览页展示用）
        s["last_month_summary"] = " ".join(snippets)
    else:
        s["last_month_summary"] = None

    # 若刚刚跨年，生成上一年的年度简报
    # 这里的 s['year']、s['month'] 已是“新年新月”，year_stats 记录的是刚结束的那一年
    if s["month"] == 1:
        ys = s.get("year_stats") or {}
        safe_m = int(ys.get("months_safe", 0) or 0)
        unsafe_m = int(ys.get("months_unsafe", 0) or 0)
        deaths_y = int(ys.get("deaths", 0) or 0)
        parts_year = []
        if safe_m > 0:
            parts_year.append(f"全年共有 {safe_m} 个月怪兽无功而返")
        if unsafe_m > 0:
            parts_year.append(f"{unsafe_m} 个月曾被怪兽盯上")
        if deaths_y > 0:
            parts_year.append(f"全年被沙雕 {deaths_y} 次")
        summary = "，".join(parts_year) + "。" if parts_year else ""
        s["last_year_summary"] = summary or "这一年风平浪静，几乎没人提起怪兽的事。"

        # 成就：平安无事（一整年未被怪兽沙雕）
        if deaths_y == 0 and (safe_m + unsafe_m) > 0 and "no_death_year" not in s.get("achievements", []):
            s.setdefault("achievements", []).append("no_death_year")
            s.setdefault("city_titles", []).append("平安无事")
            add_log("【成就达成】你度过了一整年而未曾被怪兽沙雕，坊间敬你为『平安无事』之人。", "success")

        # 为新的一年重置统计
        s["year_stats"] = {"months_safe": 0, "months_unsafe": 0, "deaths": 0}

    # 重置当月统计，为新月准备
    s["month_stats"] = {
        "bet_win_days": 0,
        "bet_lose_days": 0,
        "monster_deaths": 0,
    }

    add_log(f"——— 第 {s['year']} 年 {s['month']} 月 ———", "info")

    cfg = get_base_config()
    prev = s.get("monster_required", cfg["monster_first_month_required"])
    inc_min = cfg["monster_month_inc_min"]
    inc_max = cfg["monster_month_inc_max"]
    stability = s.get("monster_stability", 0)
    if stability > 0:
        mid = (inc_min + inc_max) // 2
        s["monster_required"] = prev + mid
        s["monster_stability"] = stability - 1
        add_log(f"本月怪兽增幅受到观星影响，约稳定在 {mid} 点。", "info")
    else:
        s["monster_required"] = prev + random.randint(inc_min, inc_max)

    s["alliance_bonus_received_this_month"] = False
    receive_monthly_alliance_bonus()

    check_election_eligible()
    if s.get("election_eligible") and not s.get("election_done"):
        run_election()


def set_job(job_id):
    s = get_state()
    if job_id == "family" and not s.get("family_id"):
        return
    if s.get("alliance") and job_id == "family":
        return
    s["job"] = job_id


def set_family(family_id):
    s = get_state()
    if s.get("alliance"):
        return
    s["family_id"] = family_id


def place_bet(machine_id: int, amount: int):
    s = get_state()
    n = min(max(0, amount), s["coins"])
    if n <= 0:
        return
    s["today_bet"] = {"machine_id": machine_id, "amount": n}


def try_create_alliance():
    return create_alliance()
