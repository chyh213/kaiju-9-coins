# 多人同局：房间存储，最多9人，可匹配/邀请，聊天与准备状态

import random
import string
import time
from config import get_default_base_config, SLOT_MACHINES, FAMILIES

MAX_ROOM_PLAYERS = 9
INVITE_CODE_LEN = 6

_rooms = {}  # room_id -> room dict


def _make_invite_code():
    return "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(INVITE_CODE_LEN))


def _new_player_state(player_id, name, config):
    cfg = config or get_default_base_config()
    return {
        "player_id": player_id,
        # 默认名使用 player_id 末尾几位，避免不同设备前缀相同导致「玩家xxxx」重复
        "name": name or ("玩家" + str(player_id)[-4:]),
        "coins": cfg["start_coins"],
        "attribute": cfg["start_attribute"],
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
        "ready": False,
    }


def create_room(host_player_id, host_name=None, config=None):
    """创建房间，返回 room_id, invite_code。"""
    room_id = "r" + str(int(time.time() * 1000)) + _make_invite_code()[:4]
    invite_code = _make_invite_code()
    cfg = config or get_default_base_config()
    shared = {
        "day": 1,
        "month": 1,
        "year": 1,
        "monster_required": cfg["monster_first_month_required"],
        "config": cfg,
        "slot_draw": None,
        "slot_scene": None,
        "last_winning_machine": None,
        "log": [],
        "monster_stability": 0,  # 观星获得的稳定度（多人共享），用于平滑未来若干个月的怪兽增长
    }
    players = {
        host_player_id: _new_player_state(host_player_id, host_name, config),
    }
    _rooms[room_id] = {
        "room_id": room_id,
        "invite_code": invite_code,
        "host_id": host_player_id,
        "players": players,
        "shared": shared,
        "chat": [],
    }
    return room_id, invite_code


def get_room(room_id):
    return _rooms.get(room_id)


def join_room(room_id, player_id, name=None):
    """加入房间，若满员返回 False。"""
    room = get_room(room_id)
    if not room or len(room["players"]) >= MAX_ROOM_PLAYERS:
        return False
    if player_id in room["players"]:
        return True
    room["players"][player_id] = _new_player_state(
        player_id, name, room["shared"].get("config")
    )
    return True


def join_by_code(invite_code, player_id, name=None):
    """凭邀请码加入，返回 room_id 或 None。"""
    for rid, room in _rooms.items():
        if room["invite_code"].upper() == invite_code.upper():
            if join_room(rid, player_id, name):
                return rid
            return None
    return None


def list_rooms_with_space():
    """匹配用：返回有空位的房间列表。"""
    return [
        {"room_id": rid, "invite_code": r["invite_code"], "players": len(r["players"])}
        for rid, r in _rooms.items()
        if len(r["players"]) < MAX_ROOM_PLAYERS
    ]


def set_player_ready(room_id, player_id, ready):
    room = get_room(room_id)
    if not room or player_id not in room["players"]:
        return False
    room["players"][player_id]["ready"] = bool(ready)
    return True


def set_player_job(room_id, player_id, job_id):
    room = get_room(room_id)
    if not room or player_id not in room["players"]:
        return False
    p = room["players"][player_id]
    if job_id == "family" and not p.get("family_id"):
        return False
    if p.get("alliance") and job_id == "family":
        return False
    p["job"] = job_id
    return True


def set_player_family(room_id, player_id, family_id):
    room = get_room(room_id)
    if not room or player_id not in room["players"]:
        return False
    if room["players"][player_id].get("alliance"):
        return False
    room["players"][player_id]["family_id"] = family_id
    return True


def place_bet_room(room_id, player_id, machine_id, amount):
    room = get_room(room_id)
    if not room or player_id not in room["players"]:
        return False
    p = room["players"][player_id]
    n = min(max(0, amount), p["coins"])
    if n <= 0:
        return False
    p["today_bet"] = {"machine_id": machine_id, "amount": n}
    return True


def add_chat(room_id, player_id, text):
    room = get_room(room_id)
    if not room or player_id not in room["players"]:
        return False
    name = room["players"][player_id].get("name", "?")
    room["chat"].append({
        "player_id": player_id,
        "name": name,
        "text": (text or "")[:500],
        "ts": time.time(),
    })
    if len(room["chat"]) > 200:
        room["chat"] = room["chat"][-200:]
    return True


def add_room_log(room, msg, log_type="info"):
    s = room["shared"]
    s["log"].append({
        "msg": msg,
        "type": log_type,
        "day": s["day"],
        "month": s["month"],
        "year": s["year"],
    })
    if len(s["log"]) > 80:
        s["log"] = s["log"][-80:]


def get_room_state_for_api(room_id, player_id):
    """返回给前端的房间状态（含本人详情、他人摘要、共享数据、聊天）。"""
    room = get_room(room_id)
    if not room or player_id not in room["players"]:
        return None
    from slot import get_or_create_slot_draw_for_room
    slot_draw, _ = get_or_create_slot_draw_for_room(room)
    me = room["players"][player_id]
    shared = room["shared"]
    # 他人只暴露：player_id, name, coins, attribute, ready, today_bet(已选则显示机台与金额)
    other_players = []
    for pid, p in room["players"].items():
        if pid == player_id:
            continue
        other_players.append({
            "player_id": pid,
            "name": p.get("name", "?"),
            "coins": p["coins"],
            "attribute": p["attribute"],
            "ready": p["ready"],
            "today_bet": p.get("today_bet"),
            "is_host": pid == room["host_id"],
        })
    # 家族下注摘要（仅用于前端展示）
    family_summary = []
    details = slot_draw.get("family_details") if slot_draw else None
    if details:
        for idx, fam in enumerate(details):
            per = fam.get("per_machine") or []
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

    return {
        "mode": "room",
        "room_id": room_id,
        "invite_code": room["invite_code"],
        "is_host": room["host_id"] == player_id,
        "host_id": room["host_id"],
        "player_id": player_id,
        "players": other_players,
        "day": shared["day"],
        "month": shared["month"],
        "year": shared["year"],
        "coins": me["coins"],
        "attribute": me["attribute"],
        "days_survived": me["days_survived"],
        "total_days_survived": me.get("total_days_survived", 0),
        "job": me.get("job", "work"),
        "family_id": me.get("family_id"),
        "has_printing_rights": me.get("has_printing_rights", False),
        "alliance": me.get("alliance"),
        "today_bet": me.get("today_bet"),
        "ready": me["ready"],
        "win_streak": me.get("win_streak", 0),
        "last_winning_machine": shared.get("last_winning_machine"),
        "current_event": me.get("current_event"),
        "election_eligible": me.get("election_eligible", False),
        "election_done": me.get("election_done", False),
        "election_won": me.get("election_won", False),
        "log": shared.get("log", [])[-50:],
        "chat": room.get("chat", [])[-100:],
        "slot_scene": shared.get("slot_scene"),
        "monster_required": shared.get("monster_required", 222),
        "estimated_monster_requirement": shared.get("monster_required", 222),
        "election_attribute_min": shared.get("config", get_default_base_config()).get("election_attribute_min", 999),
        "alliance_win_streak": 9,
        "config": shared.get("config"),
        "day_result": shared.get("day_result"),  # 房主提交后本日每人结果，用于展示
        "family_bets": family_summary,
    }
