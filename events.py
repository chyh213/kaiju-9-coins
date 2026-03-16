# 事件池：通用事件与选项，选项可改硬币/属性

import copy
import random

EVENT_TRIGGER_CHANCE = 0.10  # 每日触发事件的概率 10%

EVENT_POOL = [
    {
        "id": "evt_street_help",
        "title": "路人求助",
        "desc": "巷子里有人被抢了钱袋，向你求助。",
        "options": [
            {"id": "help", "text": "帮忙追回", "coins": 0, "attribute": 5},
            {"id": "ignore", "text": "装作没看见", "coins": 0, "attribute": -2},
            {"id": "report", "text": "去报官", "coins": -1, "attribute": 3},
        ],
    },
    {
        "id": "evt_found_coins",
        "title": "捡到钱",
        "desc": "在路边发现一个破布袋，里面有几枚硬币。",
        "options": [
            {"id": "take", "text": "收起来", "coins": 3, "attribute": 0},
            {"id": "leave", "text": "留在原地", "coins": 0, "attribute": 2},
            {"id": "hand_in", "text": "交给坊正", "coins": 0, "attribute": 4},
        ],
    },
    {
        "id": "evt_sick",
        "title": "身体不适",
        "desc": "今日有些头晕，可能是累着了。",
        "options": [
            {"id": "rest", "text": "休息一天", "coins": -1, "attribute": 8},
            {"id": "work", "text": "硬撑干活", "coins": 1, "attribute": -5},
            {"id": "herb", "text": "买点草药", "coins": -2, "attribute": 10},
        ],
    },
    {
        "id": "evt_rumor",
        "title": "街头传闻",
        "desc": "听说某台投币机最近常出某号，不知真假。",
        "options": [
            {"id": "believe", "text": "宁可信其有", "coins": 0, "attribute": 0},
            {"id": "doubt", "text": "不信传闻", "coins": 0, "attribute": 2},
            {"id": "spread", "text": "再传给别人", "coins": 0, "attribute": -1},
        ],
    },
    {
        "id": "evt_beggar",
        "title": "乞讨者",
        "desc": "一个衣衫褴褛的人伸手向你讨一枚硬币。",
        "options": [
            {"id": "give", "text": "给一枚", "coins": -1, "attribute": 3},
            {"id": "refuse", "text": "拒绝", "coins": 0, "attribute": 0},
            {"id": "give_two", "text": "给两枚", "coins": -2, "attribute": 6},
        ],
    },
    {
        "id": "evt_merchant",
        "title": "行商搭话",
        "desc": "一个行商说可以便宜卖你一点干粮，但要现付。",
        "options": [
            {"id": "buy", "text": "买一点", "coins": -2, "attribute": 5},
            {"id": "no", "text": "不买", "coins": 0, "attribute": 0},
            {"id": "bargain", "text": "砍价", "coins": -1, "attribute": 3},
        ],
    },
    {
        "id": "evt_thief",
        "title": "可疑的人",
        "desc": "有人鬼鬼祟祟从你身边挤过，你摸向钱袋——似乎少了一枚。",
        "options": [
            {"id": "chase", "text": "追上去", "coins": 0, "attribute": -3},
            {"id": "yell", "text": "大喊抓贼", "coins": 0, "attribute": 2},
            {"id": "accept", "text": "认栽", "coins": 0, "attribute": 0},
        ],
    },
    {
        "id": "evt_festival",
        "title": "小庆典",
        "desc": "坊里有人家办喜事，路过时被塞了一块饼。",
        "options": [
            {"id": "eat", "text": "当场吃掉", "coins": 0, "attribute": 4},
            {"id": "save", "text": "留着", "coins": 0, "attribute": 2},
            {"id": "share", "text": "分给旁人", "coins": 0, "attribute": 6},
        ],
    },
    {
        "id": "evt_gamble_tip",
        "title": "赌坊闲话",
        "desc": "有人在投币机旁嘀咕：「今天别押三号机。」",
        "options": [
            {"id": "avoid_3", "text": "记下了", "coins": 0, "attribute": 1},
            {"id": "ignore", "text": "不听", "coins": 0, "attribute": 0},
            {"id": "counter", "text": "偏要押三号", "coins": 0, "attribute": -1},
        ],
    },
    {
        "id": "evt_find_abacus",
        "title": "旧铺子的算盘",
        "desc": "一间旧账房关门大吉，掌柜丢下了一只用了多年的算盘。",
        "options": [
            {"id": "take_abacus", "text": "把算盘收下", "coins": 0, "attribute": 0, "item": "abacus"},
            {"id": "leave_it", "text": "留在原地", "coins": 0, "attribute": 1},
        ],
    },
    {
        "id": "evt_find_bell",
        "title": "街角的破铜铃",
        "desc": "你在投币机附近的摊位上发现一只旧铜铃，老板说它总在奇怪的时候响。",
        "options": [
            {"id": "buy_bell", "text": "花2枚币买下", "coins": -2, "attribute": 0, "item": "bell"},
            {"id": "ignore_bell", "text": "迷信之物，不理会", "coins": 0, "attribute": 1},
        ],
    },
    {
        "id": "evt_old_lady",
        "title": "老妇问路",
        "desc": "一位老妇问你去粮铺怎么走，你正好顺路。",
        "options": [
            {"id": "guide", "text": "带她一段", "coins": 0, "attribute": 5},
            {"id": "point", "text": "指个方向", "coins": 0, "attribute": 1},
            {"id": "busy", "text": "说没空", "coins": 0, "attribute": -2},
        ],
    },
]

# 都市传说事件链（稀有）：根据 state.urban_legend_stage 逐步推进
URBAN_LEGEND_EVENTS = {
    "evt_legend_rumor": {
        "id": "evt_legend_rumor",
        "title": "深夜的窃窃私语",
        "desc": "夜色将尽，赌坊门口还站着几个人，低声说起「哪台机台从不会出错」，有人说那是「被城里旧账房养出来的影子」。",
        "options": [
            {"id": "listen_legend", "text": "悄悄多听两句", "coins": 0, "attribute": 1},
            {"id": "ignore_legend", "text": "当作醉话走开", "coins": 0, "attribute": 0},
        ],
    },
    "evt_legend_shadow": {
        "id": "evt_legend_shadow",
        "title": "巷口的影子",
        "desc": "回家的路上，你总觉得身后有个影子与自己重叠半步。每当你想去某台机台时，它似乎总比你先一步停在了别处。",
        "options": [
            {"id": "face_shadow", "text": "停下脚步，回头看清", "coins": 0, "attribute": 2},
            {"id": "speed_up", "text": "加快脚步，不去理会", "coins": 0, "attribute": 0},
        ],
    },
    "evt_legend_truth": {
        "id": "evt_legend_truth",
        "title": "旧账房的留言",
        "desc": "一张泛黄的账本被塞进你门缝，上面记满了「某人每次差一点点」的投币与怪兽记录。边角有一行小字：『若你看到这里，说明影子已替你挡过几次。』",
        "options": [
            {"id": "accept_truth", "text": "翻完账本，记下教训", "coins": 0, "attribute": 3},
            {"id": "burn_book", "text": "一把火烧掉它，只记在心里", "coins": 0, "attribute": 1},
        ],
    },
}

# 主线终幕事件：账本抉择
LEDGER_DECISION_EVENT = {
    "id": "evt_ledger_decision",
    "title": "衡城总账的最后一页",
    "desc": "你被请到一间早已封尘的旧账房。案上摊开着一本厚重的总账，最后一页空白，只写着你的名字。有人告诉你：从今往后，这一页记谁，由你说了算。",
    "options": [
        {
            "id": "keep_ledger",
            "text": "维持旧律：继续让月行兽替城里人记账",
            "coins": 0,
            "attribute": 0,
        },
        {
            "id": "break_ledger",
            "text": "拆穿真相：公布账本，让城里人自己承担结果",
            "coins": 0,
            "attribute": 2,
        },
    ],
}


def try_trigger_event():
    """每日结束时按概率抽一个事件，写入 state.current_event。"""
    from state import get_state

    s = get_state()
    if s.get("current_event"):
        return  # 已有未处理事件，不重复抽
    if random.random() >= EVENT_TRIGGER_CHANCE:
        return

    # 主线终幕：若满足条件，则优先触发账本抉择（仅一次）
    if s.get("main_story_stage", 0) == 0:
        achs = set(s.get("achievements") or [])
        if (
            s.get("year", 1) >= 4
            and "safe_3_months" in achs
            and "urban_legend_witness" in achs
            and s.get("has_printing_rights")
        ):
            s["current_event"] = copy.deepcopy(LEDGER_DECISION_EVENT)
            return

    # 然后尝试触发都市传说事件链（有前置的稀有事件）
    legend_evt = None
    stage = int(s.get("urban_legend_stage", 0) or 0)
    # 阶段0：总生存天数达到一定阈值后，有机会听到传闻
    if stage == 0 and s.get("total_days_survived", 0) >= 10:
        legend_evt = URBAN_LEGEND_EVENTS.get("evt_legend_rumor")
    elif stage == 1:
        legend_evt = URBAN_LEGEND_EVENTS.get("evt_legend_shadow")
    elif stage == 2:
        legend_evt = URBAN_LEGEND_EVENTS.get("evt_legend_truth")

    if legend_evt and random.random() < 0.5:
        s["current_event"] = copy.deepcopy(legend_evt)
        return

    # 否则普通事件池
    evt = random.choice(EVENT_POOL)
    s["current_event"] = copy.deepcopy(evt)


def choose_option(option_id):
    """根据选项 id 应用效果并清除当前事件。"""
    from state import get_state, add_log

    s = get_state()
    evt = s.get("current_event")
    if not evt:
        return False
    opt = next((o for o in evt.get("options", []) if o["id"] == option_id), None)
    if not opt:
        return False
    coins_delta = opt.get("coins", 0)
    attr_delta = opt.get("attribute", 0)
    item_id = opt.get("item")

    s["coins"] = max(0, s["coins"] + coins_delta)
    s["attribute"] = max(1, s["attribute"] + attr_delta)

    # 小道具获取
    if item_id:
        items = set(s.get("items") or [])
        items.add(item_id)
        s["items"] = list(items)
        if item_id == "abacus":
            item_name = "旧算盘"
        elif item_id == "bell":
            item_name = "破铜铃"
        else:
            item_name = item_id
        add_log(f"你获得了小道具「{item_name}」。", "success")

    # 都市传说事件链阶段推进与成就
    evt_id = evt.get("id")
    if evt_id == "evt_legend_rumor":
        if option_id == "listen_legend":
            s["urban_legend_stage"] = 1
            add_log("你记下了传闻中的那几台机台名号——以及「影子替人踩雷」这句半真半假的话。", "info")
    elif evt_id == "evt_legend_shadow":
        if option_id == "face_shadow":
            s["urban_legend_stage"] = 2
            add_log("那道影子与脚步完全重合，你意识到城里真有人一直在替你踩雷，只是不愿被你看到正脸。", "info")
    elif evt_id == "evt_legend_truth":
        if option_id in ("accept_truth", "burn_book"):
            # 事件链完结
            s["urban_legend_stage"] = 3
            if "urban_legend_witness" not in (s.get("achievements") or []):
                s.setdefault("achievements", []).append("urban_legend_witness")
                s.setdefault("city_titles", []).append("见闻者")
                add_log("【成就达成】你翻完那本账本后，明白城里许多「差一点点」并非偶然。从此坊间传言：有人看见『见闻者』身后多了一层影子。", "success")
    elif evt_id == "evt_ledger_decision":
        # 主线抉择
        s["main_story_stage"] = 1
        if option_id == "keep_ledger":
            s["ledger_choice"] = "keep_ledger"
            add_log(
                "你决定让月行兽继续替城里人记账，只是把自己的名字悄悄挪到了页角。衡城的秩序得以维持，但总得有人继续被写走。",
                "info",
            )
        elif option_id == "break_ledger":
            s["ledger_choice"] = "break_ledger"
            add_log(
                "你当众摊开总账，将上面的名字一一念出。那一刻，月行兽抬头离开城门，衡城从此只剩人心与数字。怪兽不再是唯一的裁决者。",
                "success",
            )

    add_log(
        f"事件「{evt.get('title', '')}」：选择「{opt.get('text', '')}」"
        + (f"，硬币 {coins_delta:+d}" if coins_delta else "")
        + (f"，属性 {attr_delta:+d}" if attr_delta else "")
        + "。",
        "info",
    )
    s["current_event"] = None
    return True
