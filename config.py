# 开局9个币 - 游戏常量（9台投币机）

# 初始
START_COINS = 9
START_ATTRIBUTE = 81
ELECTION_ATTRIBUTE_MIN = 999
ALLIANCE_WIN_STREAK = 9
ALLIANCE_MAX_MEMBERS = 99
ALLIANCE_MIN_BET = 3
ALLIANCE_REWARD_MULTIPLIER = 3
MONTHLY_ALLIANCE_BONUS = 3

# 收入（互斥）；氪金 = 减硬币、加属性
INCOME_WORK = 1
INCOME_FAMILY_WORK = 2
PAY_COST = 1              # 氪金花费硬币
PAY_ATTRIBUTE_GAIN = 9    # 氪金一次 +9 属性
ELECTION_WIN_DAILY_COINS = 9

# 惩罚
DEATH_ATTRIBUTE_RATIO = 0.01
ELECTION_FAIL_ATTRIBUTE_RATIO = 0.1

# 投币机获胜利润：利润 = 下注 × 比例（联盟时再 ×3）
SLOT_WIN_PROFIT_RATIO = 1.0  # 1.0 = 100% 利润（下注10得10利润，共拿回20）

# 9台投币机（每次只能投1台，可投任意数量金币）
SLOT_MACHINES = [
    {"id": 0, "name": "一号机"},
    {"id": 1, "name": "二号机"},
    {"id": 2, "name": "三号机"},
    {"id": 3, "name": "四号机"},
    {"id": 4, "name": "五号机"},
    {"id": 5, "name": "六号机"},
    {"id": 6, "name": "七号机"},
    {"id": 7, "name": "八号机"},
    {"id": 8, "name": "九号机"},
]
NUM_SLOT_MACHINES = 9

# 四大家族（对应前4台机或独立分配，此处让家族财富压在与平民多数不同的机上）
FAMILIES = [
    {"id": "grain", "name": "粮业大亨", "industry": "粮食业"},
    {"id": "textile", "name": "纺织巨子", "industry": "纺织业"},
    {"id": "medical", "name": "医馆世家", "industry": "医疗站"},
    {"id": "car", "name": "车行龙头", "industry": "车行"},
]

# 平民 NPC 数量
NPC_COMMONER_COUNT = 80
MONSTERS_PER_MONTH = 4
# 第1个月怪兽沙雕属性值为 222，之后每月增加幅度随机 99~166
MONSTER_FIRST_MONTH_REQUIRED = 222
MONSTER_MONTH_INCREASE_MIN = 99
MONSTER_MONTH_INCREASE_MAX = 166
# 属性不达标时被沙雕的概率（只有4只怪兽，未必每只都遇上）
MONSTER_DEATH_CHANCE_WHEN_BELOW = 0.75


def get_default_base_config():
    """可被设置覆盖的基础数值（用于新游戏与运行时读取）。"""
    return {
        "start_coins": START_COINS,
        "start_attribute": START_ATTRIBUTE,
        "pay_attribute_gain": PAY_ATTRIBUTE_GAIN,
        "election_attribute_min": ELECTION_ATTRIBUTE_MIN,
        "monster_first_month_required": MONSTER_FIRST_MONTH_REQUIRED,
        "monster_month_inc_min": MONSTER_MONTH_INCREASE_MIN,
        "monster_month_inc_max": MONSTER_MONTH_INCREASE_MAX,
    }
