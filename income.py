# 平民收入：打工1币、氪金=花1币加属性、在家族工作2币、联盟每月3币（与家族冲突）

from config import (
    INCOME_WORK,
    INCOME_FAMILY_WORK,
    PAY_COST,
    MONTHLY_ALLIANCE_BONUS,
    FAMILIES,
)
from state import get_state, add_log, get_base_config


def get_available_jobs():
    s = get_state()
    cfg = get_base_config()
    pay_gain = cfg["pay_attribute_gain"]
    jobs = [
        ("work", "打工", INCOME_WORK, None),
        ("pay", f"氪金 (花{PAY_COST}币+{pay_gain}属性)", None, pay_gain),
        ("seer", "观星师（稳定怪兽波动）", None, None),
    ]
    if s.get("family_id") and not s.get("alliance"):
        f = next((x for x in FAMILIES if x["id"] == s["family_id"]), None)
        name = f["industry"] + "工作" if f else "家族工作"
        jobs.append(("family", name, INCOME_FAMILY_WORK, None))
    return jobs


def receive_daily_income(job_id):
    s = get_state()
    jobs = get_available_jobs()
    job = next((j for j in jobs if j[0] == job_id), jobs[0])
    if job_id == "pay":
        pay_gain = get_base_config()["pay_attribute_gain"]
        if s["coins"] < PAY_COST:
            add_log("硬币不足，无法氪金。", "danger")
            return
        s["coins"] -= PAY_COST
        s["attribute"] += pay_gain
        add_log(f"今日选择【氪金】，花费 {PAY_COST} 币，属性 +{pay_gain}。", "info")
    elif job_id == "seer":
        # 观星师：当日无硬币收入，略增属性，并积累「怪兽稳定度」
        s["attribute"] += 1
        cur = s.get("monster_stability", 0)
        # 上限 5 点，防止无限稳定
        s["monster_stability"] = min(cur + 1, 5)
        add_log("今日选择【观星师】，略增属性，并积累稳定度，未来几个月怪兽波动将更平稳。", "info")
    else:
        coins = job[2] or 0
        s["coins"] += coins
        add_log(f"今日选择【{job[1]}】，获得 {coins} 币。", "info")


def receive_monthly_alliance_bonus():
    s = get_state()
    if not s.get("alliance") or s.get("family_id") or s.get("alliance_bonus_received_this_month"):
        return
    s["coins"] += MONTHLY_ALLIANCE_BONUS
    s["alliance_bonus_received_this_month"] = True
    add_log(f"联盟月度奖励 +{MONTHLY_ALLIANCE_BONUS} 币。", "success")
