# 每月4只怪兽：达标一定安全；不达标有概率被沙雕（只有4只，未必遇上致命的）

import random
from config import (
    MONSTERS_PER_MONTH,
    MONSTER_DEATH_CHANCE_WHEN_BELOW,
)
from state import get_state, add_log


def get_month_threshold():
    """当月怪兽属性要求：由 state.monster_required 决定（第1月=222，之后每月+rand(99,166)）。"""
    s = get_state()
    required = s.get("monster_required", 222)
    thresholds = [required] * MONSTERS_PER_MONTH
    return required, thresholds


def check_monsters():
    """返回 (是否安全, 本月要求属性). 达标一定安全；不达标则按概率判定是否被沙雕。"""
    required, _ = get_month_threshold()
    s = get_state()
    if s["attribute"] >= required:
        return True, required  # 达标一定安全
    # 不达标：只有4只怪兽，有概率躲过
    death_chance = MONSTER_DEATH_CHANCE_WHEN_BELOW

    # 主线抉择对怪兽威胁的长期影响
    choice = s.get("ledger_choice")
    if choice == "break_ledger":
        # 公布账本真相后，月行兽的“权柄”被削弱
        death_chance *= 0.6
    elif choice == "keep_ledger":
        # 继续让月行兽按旧规则择人，稍微更严苛
        death_chance *= 1.1

    survived = random.random() >= death_chance

    # 都市传说：若已见证完整事件链，偶尔会在命悬一线时再给一次机会
    if not survived and s.get("urban_legend_stage", 0) >= 3:
        # 额外的一次“被谁替你挡了一次”的机会
        if random.random() < 0.25:
            survived = True
            add_log("本月巡城的怪兽似乎在关键时刻犹豫了一瞬，像是看见了什么熟悉的影子。", "info")

    return survived, required


def apply_death_penalty():
    from config import DEATH_ATTRIBUTE_RATIO
    s = get_state()

    # 记录当月被沙雕一次
    stats = s.get("month_stats") or {}
    stats["monster_deaths"] = int(stats.get("monster_deaths", 0)) + 1
    s["month_stats"] = stats

    # 当年被沙雕次数（年度统计）
    year_stats = s.get("year_stats") or {}
    year_stats["deaths"] = int(year_stats.get("deaths", 0)) + 1
    s["year_stats"] = year_stats

    # 第1年沙雕计数，用于「练习生」成就
    if s.get("year") == 1:
        s["death_count_year1"] = int(s.get("death_count_year1", 0)) + 1
        if (
            s["death_count_year1"] >= 2
            and "rookie" not in s.get("achievements", [])
        ):
            s.setdefault("achievements", []).append("rookie")
            s.setdefault("city_titles", []).append("练习生")
            add_log("【成就达成】第1年就被怪兽沙雕两次，你被戏称为『练习生』。", "info")

    s["attribute"] = max(1, int(s["attribute"] * DEATH_ATTRIBUTE_RATIO))
    s["days_survived"] = 0
    add_log("你被怪兽沙雕了！次日复活，已度天数清零，属性降至原来的1%。", "danger")
