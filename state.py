# 游戏状态

from config import (
    get_default_base_config,
)

_game_state = None


def get_state():
    global _game_state
    if _game_state is None:
        reset_game()
    return _game_state


def get_base_config():
    """当前生效的基础数值：state 中的 config 与默认合并，供 income/election/monsters/game 使用。"""
    s = get_state()
    cfg = s.get("config")
    if cfg is not None:
        return {**get_default_base_config(), **cfg}
    return get_default_base_config()


def reset_game(overrides=None):
    """overrides: 可选 dict，如 { "start_coins": 9, ... }，新游戏时生效；None 时使用 pending_config 或当前 config。"""
    global _game_state
    default = get_default_base_config()
    prev_config = _game_state.get("config") if _game_state else None
    pending = _game_state.get("pending_config") if _game_state else None
    if overrides:
        config = {k: v for k, v in {**default, **overrides}.items() if k in default}
    elif pending:
        config = {k: v for k, v in {**default, **pending}.items() if k in default}
    else:
        config = prev_config if prev_config else default

    _game_state = {
        "day": 1,
        "month": 1,
        "year": 1,
        "coins": config["start_coins"],
        "attribute": config["start_attribute"],
        "days_survived": 0,
        "total_days_survived": 0,
        "job": "work",
        "family_id": None,
        "has_printing_rights": False,
        "alliance": None,
        "alliance_bonus_received_this_month": False,
        "election_eligible": False,
        "election_done": False,
        "election_won": False,
        "today_bet": None,
        "win_streak": 0,
        "last_winning_machine": None,
        "current_event": None,
        "log": [],
        "monster_required": config["monster_first_month_required"],
        "monster_stability": 0,  # 观星获得的稳定度，用于平滑未来若干个月的怪兽增长
        "config": config,
        "pending_config": None,  # 新游戏后清空待用配置
        # 小道具 & 成就相关
        "items": [],  # 拥有的小道具 id 列表，例如 ["abacus", "bell"]
        "city_titles": [],  # 民间称号（给成就/反成就用）
        "month_stats": {  # 当月统计，用于八卦报/成就
            "bet_win_days": 0,
            "bet_lose_days": 0,
            "monster_deaths": 0,
        },
        "death_count_year1": 0,  # 第1年被怪兽沙雕次数（成就用）
        "bet_cold_streak": 0,  # 连续投币全凉天数
        "safe_month_streak": 0,  # 连续怪兽安全的月数
        "achievements": [],  # 已解锁成就 id 列表
        "last_month_summary": None,  # 上个月简报文本
        "last_year_summary": None,  # 上一年简报文本
        "year_stats": {  # 当年统计，用于年度简报
            "months_safe": 0,
            "months_unsafe": 0,
            "deaths": 0,
        },
        # 都市传说事件链阶段 & 主线
        "urban_legend_stage": 0,
        "main_story_stage": 0,  # 主线阶段（0=未开始，1=已做最终抉择）
        "ledger_choice": None,  # 主线结局选择：keep_ledger / break_ledger
    }
    return _game_state


def add_log(msg: str, log_type: str = "info"):
    s = get_state()
    s["log"].append(
        {
            "msg": msg,
            "type": log_type,
            "day": s["day"],
            "month": s["month"],
            "year": s["year"],
        },
    )
    if len(s["log"]) > 50:
        s["log"].pop(0)
