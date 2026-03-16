# 9台投币机：每次只能投1台，可投任意数量金币。
# 获胜规则：总投币最多的机台获胜，且该机不能是「平民投币最多的那台」。
# 四大家族不知道每台机硬币数（黑盒），只能通过线人观察「去哪台机的人多」下注，不知道谁投了、投了几枚。
# 玩家可通过现场情况（人流、NPC 谈话）获取信息再投币。

import random
from config import (
    NUM_SLOT_MACHINES,
    NPC_COMMONER_COUNT,
    ALLIANCE_REWARD_MULTIPLIER,
    SLOT_WIN_PROFIT_RATIO,
    SLOT_MACHINES,
)
from state import get_state

# NPC 现场谈话模板，用于前端展示（玩家可见的现场信息）
NPC_LINE_TEMPLATES = [
    "有人嘀咕：「{name}那边人挺多的。」",
    "路人：「{name}今天人少，不知道会不会爆冷。」",
    "旁边有人议论：「{name}人流{traffic}，说不准。」",
    "听说{name}最近常有人去。",
    "线人传话：{name}人气{traffic}。",
]


def _npc_commoner_bets():
    """平民投币：每人选一台机，可能投 0～4 枚（0 表示去了但没投）。
    返回 (commoner_counts, visitor_counts, total_coins)。
    commoner_counts[i]=该机收到的平民总币数；visitor_counts[i]=去该机的人数（线人可见）。"""
    commoner_counts = [0] * NUM_SLOT_MACHINES
    visitor_counts = [0] * NUM_SLOT_MACHINES
    total_coins = 0
    for _ in range(NPC_COMMONER_COUNT):
        machine_id = random.randint(0, NUM_SLOT_MACHINES - 1)
        visitor_counts[machine_id] += 1
        # 小概率不投币，使人流与币数不完全一致
        coins = 0 if random.random() < 0.1 else (1 + random.randint(0, 3))
        total_coins += coins
        commoner_counts[machine_id] += coins
    return commoner_counts, visitor_counts, total_coins


def _family_bets(visitor_counts, total_commoner_wealth):
    """四大家族各自独立下注（互相少合作），再汇总到每台机的总家族筹码。

    - 总家族财富 = 平民财富的 3 倍；
    - 在四家之间先大致平均，再加一点随机偏差；
    - 每家根据人流有不同偏好：
      0: 稳健避开最热机，押中等人流；
      1: 追热门机；
      2: 押冷门机；
      3: 选一台目标机，重注。
    """
    family_total = total_commoner_wealth * 3
    num_families = 4
    if family_total <= 0:
        return [0] * NUM_SLOT_MACHINES

    # 先大致平均到四家，再加少量随机偏差
    base = family_total // num_families
    family_totals = [base] * num_families
    remainder = family_total - base * num_families
    for _ in range(remainder):
        family_totals[random.randint(0, num_families - 1)] += 1

    # 按人流排序，方便挑热门/冷门/中等机台
    traffic_pairs = list(enumerate(visitor_counts))
    traffic_pairs.sort(key=lambda x: x[1], reverse=True)  # [(machine_id, traffic)...]
    hot_ids = [mid for mid, _ in traffic_pairs[:3]]          # 人流最高的几台
    cold_ids = [mid for mid, _ in traffic_pairs[-3:]]        # 人流最低的几台
    mid_ids = [mid for mid, _ in traffic_pairs[3:-3]] or [mid for mid, _ in traffic_pairs]

    family_per_machine = [0] * NUM_SLOT_MACHINES
    family_details = []

    for fam_idx in range(num_families):
        total = family_totals[fam_idx]
        if total <= 0:
            continue
        local = [0] * NUM_SLOT_MACHINES

        # 不同家族风格：通过「份数」分配，确保不会出现负数
        picks = []
        if fam_idx == 0:
            # 稳健：避开最热门机，只在中等人流上分散下注（最多 3 台）
            targets = mid_ids or [mid for mid, _ in traffic_pairs]
            for _ in range(3):
                picks.append(random.choice(targets))
        elif fam_idx == 1:
            # 追热门：重点押在热门机上（最多 3 台）
            targets = hot_ids or [mid for mid, _ in traffic_pairs]
            for _ in range(3):
                picks.append(random.choice(targets))
        elif fam_idx == 2:
            # 冷门博弈：在冷门机上小额分散（最多 4 台）
            targets = cold_ids or [mid for mid, _ in traffic_pairs]
            for _ in range(4):
                picks.append(random.choice(targets))
        else:
            # 重注型：随机选一台目标机（偏向热门），把绝大部分筹码压上去
            weights = [max(1, t) for _, t in traffic_pairs]
            r = random.uniform(0, sum(weights))
            target = traffic_pairs[-1][0]
            acc = 0
            for (mid, _), w in zip(traffic_pairs, weights):
                acc += w
                if r <= acc:
                    target = mid
                    break
            picks = [target]

        if not picks:
            picks = [traffic_pairs[0][0]]

        # 去重，按「家族风格」锁定若干机台
        unique_picks = list(dict.fromkeys(picks))
        k = len(unique_picks)

        # 把 total 分成 k 份，均匀或略有偏差地分配到这些机台
        share = total // k
        remainder = total - share * k
        for mid in unique_picks:
            local[mid] += share
        for _ in range(remainder):
            mid = random.choice(unique_picks)
            local[mid] += 1

        # 记录本家族的下注明细
        family_details.append({
            "family_index": fam_idx,
            "per_machine": local,
        })

        # 汇总到总家族筹码
        for i in range(NUM_SLOT_MACHINES):
            family_per_machine[i] += local[i]

    return family_per_machine, family_details


def _traffic_level(visitor_counts, machine_id):
    """根据该机人流在全部机台中的分位返回「多/中/少」。"""
    v = visitor_counts[machine_id]
    ordered = sorted(visitor_counts, reverse=True)
    if not ordered:
        return "中"
    idx = ordered.index(v)
    n = len(ordered)
    if idx < n // 3:
        return "多"
    if idx >= n - n // 3:
        return "少"
    return "中"


def _build_slot_scene(visitor_counts, traffic_levels, npc_lines):
    """构建给前端的现场信息：人流、NPC 谈话。"""
    return {
        "visitor_counts": visitor_counts,
        "traffic_levels": traffic_levels,
        "npc_lines": npc_lines,
    }


def get_or_create_slot_draw_for_room(room):
    """多人房间：在 room["shared"] 中生成或复用当日 slot_draw/slot_scene。"""
    shared = room["shared"]
    if shared.get("slot_draw") is not None:
        draw = shared["slot_draw"]
        scene = shared.get("slot_scene")
        if scene is None and draw.get("traffic_levels") and draw.get("npc_lines"):
            scene = _build_slot_scene(draw["visitor_counts"], draw["traffic_levels"], draw["npc_lines"])
            shared["slot_scene"] = scene
        elif scene is None:
            vc = draw["visitor_counts"]
            traffic_levels = [_traffic_level(vc, i) for i in range(NUM_SLOT_MACHINES)]
            names = [SLOT_MACHINES[i]["name"] for i in range(NUM_SLOT_MACHINES)]
            npc_lines = []
            for i in range(NUM_SLOT_MACHINES):
                t = random.choice(NPC_LINE_TEMPLATES)
                npc_lines.append(t.format(name=names[i], traffic=traffic_levels[i]))
            scene = _build_slot_scene(vc, traffic_levels, npc_lines)
            shared["slot_scene"] = scene
        return draw, scene

    commoner_counts, visitor_counts, total_cw = _npc_commoner_bets()
    family_per, family_details = _family_bets(visitor_counts, total_cw)
    traffic_levels = [_traffic_level(visitor_counts, i) for i in range(NUM_SLOT_MACHINES)]
    names = [SLOT_MACHINES[i]["name"] for i in range(NUM_SLOT_MACHINES)]
    npc_lines = []
    for i in range(NUM_SLOT_MACHINES):
        t = random.choice(NPC_LINE_TEMPLATES)
        npc_lines.append(t.format(name=names[i], traffic=traffic_levels[i]))
    slot_draw = {
        "commoner_counts": commoner_counts,
        "visitor_counts": visitor_counts,
        "total_cw": total_cw,
        "family_per": family_per,
        "family_details": family_details,
        "traffic_levels": traffic_levels,
        "npc_lines": npc_lines,
    }
    slot_scene = _build_slot_scene(visitor_counts, traffic_levels, npc_lines)
    shared["slot_draw"] = slot_draw
    shared["slot_scene"] = slot_scene
    return slot_draw, slot_scene


def get_or_create_slot_draw():
    """
    获取或生成当日投币机现场与结算用数据。首次请求时生成并写入 state，之后同一天复用。
    返回 (slot_draw, slot_scene)。
    slot_draw 供 run_slot 使用；slot_scene 供前端展示（人流、NPC 谈话）。
    """
    s = get_state()
    if s.get("slot_draw") is not None:
        draw = s["slot_draw"]
        scene = s.get("slot_scene")
        if scene is None and draw.get("traffic_levels") is not None and draw.get("npc_lines") is not None:
            scene = _build_slot_scene(draw["visitor_counts"], draw["traffic_levels"], draw["npc_lines"])
            s["slot_scene"] = scene
        elif scene is None:
            vc = draw["visitor_counts"]
            traffic_levels = [_traffic_level(vc, i) for i in range(NUM_SLOT_MACHINES)]
            names = [SLOT_MACHINES[i]["name"] for i in range(NUM_SLOT_MACHINES)]
            npc_lines = []
            for i in range(NUM_SLOT_MACHINES):
                t = random.choice(NPC_LINE_TEMPLATES)
                npc_lines.append(t.format(name=names[i], traffic=traffic_levels[i]))
            scene = _build_slot_scene(vc, traffic_levels, npc_lines)
            s["slot_scene"] = scene
        return draw, scene

    commoner_counts, visitor_counts, total_cw = _npc_commoner_bets()
    family_per, family_details = _family_bets(visitor_counts, total_cw)
    traffic_levels = [_traffic_level(visitor_counts, i) for i in range(NUM_SLOT_MACHINES)]
    names = [SLOT_MACHINES[i]["name"] for i in range(NUM_SLOT_MACHINES)]
    npc_lines = []
    for i in range(NUM_SLOT_MACHINES):
        t = random.choice(NPC_LINE_TEMPLATES)
        npc_lines.append(t.format(name=names[i], traffic=traffic_levels[i]))

    slot_draw = {
        "commoner_counts": commoner_counts,
        "visitor_counts": visitor_counts,
        "total_cw": total_cw,
        "family_per": family_per,
        "family_details": family_details,
        "traffic_levels": traffic_levels,
        "npc_lines": npc_lines,
    }
    slot_scene = _build_slot_scene(visitor_counts, traffic_levels, npc_lines)
    s["slot_draw"] = slot_draw
    s["slot_scene"] = slot_scene
    return slot_draw, slot_scene


def run_slot(player_bet, alliance_bets, slot_draw=None):
    """player_bet: {"machine_id": int, "amount": int} 或 None
    alliance_bets: list of {"machine_id": int, "amount": int}
    slot_draw: 可选，当日预生成数据（与前端展示的现场一致）；为 None 则当场随机。
    返回: winning_machine_id, player_won, player_reward(利润), player_stake
    """
    if slot_draw is not None:
        commoner_counts = slot_draw["commoner_counts"]
        family_per = slot_draw["family_per"]
    else:
        commoner_counts, visitor_counts, total_cw = _npc_commoner_bets()
        family_per = _family_bets(visitor_counts, total_cw)

    total_per = [commoner_counts[i] + family_per[i] for i in range(NUM_SLOT_MACHINES)]

    if player_bet and player_bet.get("amount", 0) > 0:
        mid = player_bet["machine_id"]
        total_per[mid] = total_per[mid] + player_bet["amount"]
    if alliance_bets:
        for b in alliance_bets:
            total_per[b["machine_id"]] += b["amount"]

    # 获胜规则：平民投币最多的那台不能赢；在「非平民最多」的机台中，总硬币最多的获胜
    commoner_majority_machine = max(range(NUM_SLOT_MACHINES), key=lambda i: commoner_counts[i])
    candidate_ids = [i for i in range(NUM_SLOT_MACHINES) if i != commoner_majority_machine]
    if not candidate_ids:
        candidate_ids = list(range(NUM_SLOT_MACHINES))
    winning_machine = max(candidate_ids, key=lambda i: total_per[i])
    winning_total = total_per[winning_machine]

    player_stake = player_bet["amount"] if (player_bet and player_bet.get("amount", 0) > 0) else 0
    player_won = (
        player_bet
        and player_bet["machine_id"] == winning_machine
        and player_stake > 0
    )
    base_profit = int(player_stake * SLOT_WIN_PROFIT_RATIO) if player_won else 0
    state = get_state()
    multiplier = (
        ALLIANCE_REWARD_MULTIPLIER
        if (state.get("alliance") and state["alliance"].get("is_leader") and player_won)
        else 1
    )
    player_reward = base_profit * multiplier

    return winning_machine, player_won, player_reward, player_stake


def run_slot_multi(slot_draw, player_bets, alliance_bets_by_player=None):
    """多人同局：player_bets = [(player_id, machine_id, amount), ...]。
    alliance_bets_by_player: { player_id: [{"machine_id", "amount"}, ...] } 可选。
    返回 (winning_machine_id, results)，results = { player_id: {"won": bool, "reward": int, "stake": int} }。
    """
    from config import ALLIANCE_REWARD_MULTIPLIER, SLOT_WIN_PROFIT_RATIO
    if slot_draw is None:
        commoner_counts, visitor_counts, total_cw = _npc_commoner_bets()
        family_per, family_details = _family_bets(visitor_counts, total_cw)
        slot_draw = {
            "commoner_counts": commoner_counts,
            "family_per": family_per,
            "family_details": family_details,
        }
    else:
        commoner_counts = slot_draw["commoner_counts"]
        family_per = slot_draw["family_per"]

    total_per = [commoner_counts[i] + family_per[i] for i in range(NUM_SLOT_MACHINES)]

    for pid, mid, amount in player_bets:
        if amount > 0 and 0 <= mid < NUM_SLOT_MACHINES:
            total_per[mid] += amount
    if alliance_bets_by_player:
        for pid, bets in alliance_bets_by_player.items():
            for b in bets:
                mid = b.get("machine_id", 0)
                total_per[mid] += b.get("amount", 0)

    commoner_majority_machine = max(range(NUM_SLOT_MACHINES), key=lambda i: commoner_counts[i])
    candidate_ids = [i for i in range(NUM_SLOT_MACHINES) if i != commoner_majority_machine]
    if not candidate_ids:
        candidate_ids = list(range(NUM_SLOT_MACHINES))
    winning_machine = max(candidate_ids, key=lambda i: total_per[i])

    results = {}
    for pid, mid, amount in player_bets:
        stake = amount if amount > 0 else 0
        won = stake > 0 and mid == winning_machine
        base_profit = int(stake * SLOT_WIN_PROFIT_RATIO) if won else 0
        mult = ALLIANCE_REWARD_MULTIPLIER if (alliance_bets_by_player and pid in alliance_bets_by_player and won) else 1
        results[pid] = {"won": won, "reward": base_profit * mult, "stake": stake}
    for pid in (p for p, _, _ in player_bets):
        if pid not in results:
            results[pid] = {"won": False, "reward": 0, "stake": 0}

    return winning_machine, results, slot_draw
