#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
开局9个币 - Flask 后端，供前端页面调用
"""

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import os
import random

from config import (
    SLOT_MACHINES,
    FAMILIES,
    ALLIANCE_WIN_STREAK,
    get_default_base_config,
    INCOME_WORK,
    INCOME_FAMILY_WORK,
    PAY_COST,
)
from state import get_state, reset_game, add_log, get_base_config
from income import get_available_jobs
from game import (
    set_job,
    set_family,
    place_bet,
    try_create_alliance,
    resolve_day,
)
from alliance import can_create_alliance
from events import choose_option
from slot import get_or_create_slot_draw
from room import (
    create_room,
    get_room,
    join_room,
    join_by_code,
    list_rooms_with_space,
    set_player_ready,
    set_player_job,
    set_player_family,
    place_bet_room,
    add_chat,
    get_room_state_for_api,
    MAX_ROOM_PLAYERS,
)
from game_room import resolve_day_room

ACHIEVEMENTS = [
    {
        "id": "safe_3_months",
        "name": "护城者",
        "hint": "连续三个月怪兽未曾得逞。",
    },
    {
        "id": "cold_master",
        "name": "冷手大师",
        "hint": "连续三天投币全凉。",
    },
    {
        "id": "rookie",
        "name": "练习生",
        "hint": "第1年就被怪兽沙雕两次。",
    },
    {
        "id": "urban_legend_witness",
        "name": "见闻者",
        "hint": "亲历一整条都市传说事件链的真相。",
    },
    {
        "id": "rich_100",
        "name": "百币富户",
        "hint": "某一时刻手持硬币达到或超过 100 枚。",
    },
    {
        "id": "long_runner",
        "name": "老衡城人",
        "hint": "总存活天数累计达到 365 天。",
    },
    {
        "id": "alliance_leader",
        "name": "盟约之首",
        "hint": "成功创建联盟并成为盟主。",
    },
    {
        "id": "no_death_year",
        "name": "平安无事",
        "hint": "度过一个整年而未被怪兽沙雕。",
    },
]


app = Flask(__name__, static_folder="static")
CORS(app)


def _state_for_api():
    s = get_state()
    cfg = get_base_config()
    est = s.get("monster_required", 222)
    out = {
        "day": s["day"],
        "month": s["month"],
        "year": s["year"],
        "coins": s["coins"],
        "attribute": s["attribute"],
        "days_survived": s["days_survived"],
        "total_days_survived": s.get("total_days_survived", 0),
        "job": s.get("job", "work"),
        "family_id": s.get("family_id"),
        "has_printing_rights": s.get("has_printing_rights", False),
        "alliance": s.get("alliance"),
        "election_eligible": s.get("election_eligible", False),
        "election_done": s.get("election_done", False),
        "election_won": s.get("election_won", False),
        "today_bet": s.get("today_bet"),
        "win_streak": s.get("win_streak", 0),
        "last_winning_machine": s.get("last_winning_machine"),
        "current_event": s.get("current_event"),
        "log": s.get("log", [])[:50],
        "estimated_monster_requirement": est,
        "election_attribute_min": cfg["election_attribute_min"],
        "alliance_win_streak": ALLIANCE_WIN_STREAK,
        "base_config": s.get("config") or get_default_base_config(),
        "pending_config": s.get("pending_config"),
        # 小道具 & 成就相关
        "items": s.get("items", []),
        "city_titles": s.get("city_titles", []),
        "achievements": s.get("achievements", []),
        "achievement_defs": ACHIEVEMENTS,
        # 简报
        "last_month_summary": s.get("last_month_summary"),
        "last_year_summary": s.get("last_year_summary"),
    }
    return out


@app.route("/")
def index():
    return send_from_directory("templates", "index.html")


@app.route("/api/state")
def api_state():
    room_id = request.args.get("room_id")
    player_id = request.args.get("player_id")
    if room_id and player_id:
        state = get_room_state_for_api(room_id, player_id)
        if state is None:
            # 房间不存在（如服务器重启后内存清空），返回单人状态并标记，让前端清除房间缓存
            full = _full_state()
            full["room_expired"] = True
            return jsonify(full)
        state["slot_machines"] = SLOT_MACHINES
        state["families"] = FAMILIES
        state["jobs"] = _room_jobs(state.get("family_id"), state.get("config"))
        return jsonify(state)
    return jsonify(_full_state())


def _room_jobs(family_id, config):
    from config import INCOME_WORK, INCOME_FAMILY_WORK, PAY_COST, FAMILIES
    cfg = config or get_default_base_config()
    pay_gain = cfg.get("pay_attribute_gain", 9)
    jobs = [
        {"id": "work", "name": "打工", "coins": INCOME_WORK, "attribute_gain": None},
        {"id": "pay", "name": "氪金 (花%d币+%d属性)" % (PAY_COST, pay_gain), "coins": None, "attribute_gain": pay_gain},
        {"id": "seer", "name": "观星师（稳定怪兽波动）", "coins": None, "attribute_gain": None},
    ]
    if family_id and FAMILIES:
        f = next((x for x in FAMILIES if x["id"] == family_id), None)
        name = (f["industry"] + "工作") if f else "家族工作"
        jobs.append({"id": "family", "name": name, "coins": INCOME_FAMILY_WORK, "attribute_gain": None})
    return jobs


def _full_state():
    s = _state_for_api()
    s["slot_machines"] = SLOT_MACHINES
    slot_draw, slot_scene = get_or_create_slot_draw()
    s["slot_scene"] = slot_scene

    # 破铜铃：热门机提示（结合人流）
    if "bell" in (s.get("items") or []):
        vc = (slot_scene or {}).get("visitor_counts") or []
        if vc and random.random() < 0.5:
            hottest = max(range(len(vc)), key=lambda i: vc[i])
            if 0 <= hottest < len(SLOT_MACHINES):
                hot_name = SLOT_MACHINES[hottest]["name"]
                s["bell_hint"] = f"破铜铃轻响：今日人都挤在【{hot_name}】，小心热门机翻车。"
    # 家族下注摘要（仅当前日的观测数据，用于前端展示）
    family_summary = []
    details = slot_draw.get("family_details") if slot_draw else None
    if details:
        for idx, fam in enumerate(details):
            per = fam.get("per_machine") or []
            # 只保留该家族下注最多的一台机（若多台并列则随机选一台）
            max_amount = 0
            max_indices = []
            for i, amount in enumerate(per):
                if amount and amount > 0 and i < len(SLOT_MACHINES):
                    if amount > max_amount:
                        max_amount = amount
                        max_indices = [i]
                    elif amount == max_amount:
                        max_indices.append(i)
            if max_amount > 0 and max_indices:
                mid = random.choice(max_indices)
                name = FAMILIES[idx]["name"] if idx < len(FAMILIES) else f"家族{idx+1}"
                family_summary.append({
                    "family_name": name,
                    "bets": [{
                        "machine_name": SLOT_MACHINES[mid]["name"],
                        "amount": max_amount,
                    }],
                })
    s["family_bets"] = family_summary
    s["families"] = FAMILIES
    s["jobs"] = [
        {"id": j[0], "name": j[1], "coins": j[2], "attribute_gain": j[3] if len(j) > 3 else None}
        for j in get_available_jobs()
    ]
    s["can_create_alliance"] = can_create_alliance()
    return s


_BASE_CONFIG_KEYS = (
    "start_coins", "start_attribute", "pay_attribute_gain", "election_attribute_min",
    "monster_first_month_required", "monster_month_inc_min", "monster_month_inc_max",
)


def _parse_base_config(data):
    overrides = {}
    for k in _BASE_CONFIG_KEYS:
        if k in data and data[k] is not None:
            try:
                overrides[k] = int(data[k])
            except (TypeError, ValueError):
                pass
    return overrides


@app.route("/api/set-config", methods=["POST"])
def api_set_config():
    """保存基础数值配置，下次「新游戏」时生效。"""
    data = request.get_json() or {}
    overrides = _parse_base_config(data)
    if not overrides:
        return jsonify(ok=False, error="无效的配置项")
    s = get_state()
    prev = s.get("pending_config") or {}
    s["pending_config"] = dict(prev, **overrides)
    return jsonify(ok=True, state=_full_state())


@app.route("/api/reset", methods=["POST"])
def api_reset():
    data = request.get_json() or {}
    overrides = _parse_base_config(data)
    reset_game(overrides if overrides else None)
    add_log("新游戏开始。开局9个币，请尽量活得久一些。", "info")
    return jsonify(_full_state())


@app.route("/api/set-job", methods=["POST"])
def api_set_job():
    data = request.get_json() or {}
    job_id = data.get("job_id", "work")
    set_job(job_id)
    return jsonify(ok=True, state=_full_state())


@app.route("/api/set-family", methods=["POST"])
def api_set_family():
    data = request.get_json() or {}
    family_id = data.get("family_id")
    set_family(family_id)
    return jsonify(ok=True, state=_full_state())


@app.route("/api/bet", methods=["POST"])
def api_bet():
    data = request.get_json() or {}
    machine_id = data.get("machine_id", 0)
    amount = int(data.get("amount", 0))
    if machine_id < 0 or machine_id > 8 or amount < 0:
        return jsonify(ok=False, error="机台1-9，数量≥0")
    place_bet(machine_id, amount)
    return jsonify(ok=True, state=_full_state())


@app.route("/api/create-alliance", methods=["POST"])
def api_create_alliance():
    if not can_create_alliance():
        return jsonify(ok=False, error="未满足创建条件")
    try_create_alliance()
    return jsonify(ok=True, state=_full_state())


@app.route("/api/next-day", methods=["POST"])
def api_next_day():
    resolve_day()
    return jsonify(ok=True, state=_full_state())


@app.route("/api/event-choose", methods=["POST"])
def api_event_choose():
    data = request.get_json() or {}
    option_id = data.get("option_id")
    if not option_id:
        return jsonify(ok=False, error="缺少 option_id")
    if not choose_option(option_id):
        return jsonify(ok=False, error="无效选项或无当前事件")
    return jsonify(ok=True, state=_full_state())


# ---------- 多人房间 API ----------
@app.route("/api/room/create", methods=["POST"])
def api_room_create():
    data = request.get_json() or {}
    player_id = data.get("player_id") or ("p" + str(id(request)))
    name = (data.get("name") or "").strip() or None
    room_id, invite_code = create_room(player_id, name)
    return jsonify(ok=True, room_id=room_id, invite_code=invite_code, player_id=player_id)


@app.route("/api/room/join", methods=["POST"])
def api_room_join():
    data = request.get_json() or {}
    room_id = data.get("room_id")
    player_id = data.get("player_id") or ("p" + str(id(request)))
    name = (data.get("name") or "").strip() or None
    if not room_id:
        return jsonify(ok=False, error="缺少 room_id")
    if not join_room(room_id, player_id, name):
        return jsonify(ok=False, error="房间不存在或已满（最多%d人）" % MAX_ROOM_PLAYERS)
    return jsonify(ok=True, room_id=room_id, player_id=player_id)


@app.route("/api/room/join-by-code", methods=["POST"])
def api_room_join_by_code():
    data = request.get_json() or {}
    code = (data.get("invite_code") or data.get("code") or "").strip()
    player_id = data.get("player_id") or ("p" + str(id(request)))
    name = (data.get("name") or "").strip() or None
    if not code:
        return jsonify(ok=False, error="缺少邀请码")
    room_id = join_by_code(code, player_id, name)
    if not room_id:
        return jsonify(ok=False, error="邀请码无效或房间已满")
    return jsonify(ok=True, room_id=room_id, player_id=player_id)


@app.route("/api/room/list")
def api_room_list():
    rooms = list_rooms_with_space()
    return jsonify(ok=True, rooms=rooms)


@app.route("/api/room/ready", methods=["POST"])
def api_room_ready():
    data = request.get_json() or {}
    room_id = data.get("room_id")
    player_id = data.get("player_id")
    ready = data.get("ready", True)
    if not room_id or not player_id:
        return jsonify(ok=False, error="缺少 room_id 或 player_id")
    if not set_player_ready(room_id, player_id, ready):
        return jsonify(ok=False, error="操作失败")
    state = get_room_state_for_api(room_id, player_id)
    if state:
        state["slot_machines"] = SLOT_MACHINES
        state["families"] = FAMILIES
        state["jobs"] = _room_jobs(state.get("family_id"), state.get("config"))
    return jsonify(ok=True, state=state)


@app.route("/api/room/set-job", methods=["POST"])
def api_room_set_job():
    data = request.get_json() or {}
    room_id = data.get("room_id")
    player_id = data.get("player_id")
    job_id = data.get("job_id", "work")
    if not room_id or not player_id:
        return jsonify(ok=False, error="缺少 room_id 或 player_id")
    if not set_player_job(room_id, player_id, job_id):
        return jsonify(ok=False, error="操作失败")
    state = get_room_state_for_api(room_id, player_id)
    if state:
        state["slot_machines"] = SLOT_MACHINES
        state["families"] = FAMILIES
        state["jobs"] = _room_jobs(state.get("family_id"), state.get("config"))
    return jsonify(ok=True, state=state)


@app.route("/api/room/set-family", methods=["POST"])
def api_room_set_family():
    data = request.get_json() or {}
    room_id = data.get("room_id")
    player_id = data.get("player_id")
    family_id = data.get("family_id")
    if not room_id or not player_id:
        return jsonify(ok=False, error="缺少 room_id 或 player_id")
    if not set_player_family(room_id, player_id, family_id):
        return jsonify(ok=False, error="操作失败")
    state = get_room_state_for_api(room_id, player_id)
    if state:
        state["slot_machines"] = SLOT_MACHINES
        state["families"] = FAMILIES
        state["jobs"] = _room_jobs(state.get("family_id"), state.get("config"))
    return jsonify(ok=True, state=state)


@app.route("/api/room/bet", methods=["POST"])
def api_room_bet():
    data = request.get_json() or {}
    room_id = data.get("room_id")
    player_id = data.get("player_id")
    machine_id = int(data.get("machine_id", 0))
    amount = int(data.get("amount", 0))
    if not room_id or not player_id:
        return jsonify(ok=False, error="缺少 room_id 或 player_id")
    if machine_id < 0 or machine_id > 8 or amount < 0:
        return jsonify(ok=False, error="机台0-8，数量≥0")
    if not place_bet_room(room_id, player_id, machine_id, amount):
        return jsonify(ok=False, error="下注失败")
    state = get_room_state_for_api(room_id, player_id)
    if state:
        state["slot_machines"] = SLOT_MACHINES
        state["families"] = FAMILIES
        state["jobs"] = _room_jobs(state.get("family_id"), state.get("config"))
    return jsonify(ok=True, state=state)


@app.route("/api/room/submit-day", methods=["POST"])
def api_room_submit_day():
    data = request.get_json() or {}
    room_id = data.get("room_id")
    player_id = data.get("player_id")
    if not room_id or not player_id:
        return jsonify(ok=False, error="缺少 room_id 或 player_id")
    room = get_room(room_id)
    if not room or room["host_id"] != player_id:
        return jsonify(ok=False, error="仅房主可提交结算")
    if not resolve_day_room(room_id):
        return jsonify(ok=False, error="结算失败")
    state = get_room_state_for_api(room_id, player_id)
    if state:
        state["slot_machines"] = SLOT_MACHINES
        state["families"] = FAMILIES
        state["jobs"] = _room_jobs(state.get("family_id"), state.get("config"))
    return jsonify(ok=True, state=state)


@app.route("/api/room/chat", methods=["POST"])
def api_room_chat():
    data = request.get_json() or {}
    room_id = data.get("room_id")
    player_id = data.get("player_id")
    text = (data.get("text") or "").strip()
    if not room_id or not player_id:
        return jsonify(ok=False, error="缺少 room_id 或 player_id")
    if not add_chat(room_id, player_id, text):
        return jsonify(ok=False, error="发送失败")
    return jsonify(ok=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
