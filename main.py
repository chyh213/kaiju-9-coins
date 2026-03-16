#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
开局9个币 - Python 终端版
9台投币机，每次只能投1台，可投任意数量金币。
"""

from config import SLOT_MACHINES, FAMILIES
from state import get_state, reset_game, add_log
from income import get_available_jobs
from game import (
    resolve_day,
    set_job,
    set_family,
    place_bet,
    try_create_alliance,
)
from alliance import can_create_alliance


def print_status():
    s = get_state()
    print("\n" + "=" * 50)
    print(f"  第{s['year']}年{s['month']}月 第{s['day']}日  |  存活{s['days_survived']}天  |  硬币:{s['coins']}  属性:{s['attribute']}")
    if s.get("alliance"):
        print(f"  联盟: {s['alliance']['name']} (盟主, {s['alliance']['members']}人)")
    elif s.get("win_streak", 0) >= 9:
        print(f"  连胜{s['win_streak']}场，可创建联盟！")
    if s.get("has_printing_rights"):
        print("  [已获印制权 +9币/日]")
    print("=" * 50)


def main():
    reset_game()
    add_log("新游戏开始。开局9个币，请尽量活得久一些。", "info")

    while True:
        s = get_state()
        print_status()

        # 1. 今日收入
        jobs = get_available_jobs()
        print("\n【今日收入】选一项:")
        for i, j in enumerate(jobs, 1):
            jid, name = j[0], j[1]
            coins, attr = (j[2] if len(j) > 2 else None), (j[3] if len(j) > 3 else None)
            mark = " <-当前" if s.get("job") == jid else ""
            if coins is not None:
                desc = f"+{coins}币"
            elif attr is not None:
                desc = f"+{attr}属性"
            else:
                desc = "特殊效果"
            print(f"  {i}. {name} ({desc}){mark}")
        if not s.get("alliance"):
            print("  选择效力的家族(与联盟互斥):")
            for i, f in enumerate(FAMILIES, 1):
                mark = " <-当前" if s.get("family_id") == f["id"] else ""
                print(f"    {i+10}. {f['industry']}{mark}")
        try:
            choice = input("输入数字 (直接回车保持): ").strip()
            if choice == "":
                pass
            elif choice.isdigit():
                n = int(choice)
                if 1 <= n <= len(jobs):
                    set_job(jobs[n - 1][0])
                elif not s.get("alliance") and 11 <= n <= 10 + len(FAMILIES):
                    fid = FAMILIES[n - 11]["id"]
                    set_family(fid if s.get("family_id") != fid else None)
        except (ValueError, IndexError):
            pass

        # 2. 投币：选1台，投任意数量
        print("\n【投币机】共9台，每次只能投1台，可投任意数量金币。")
        for m in SLOT_MACHINES:
            print(f"  {m['id']+1}. {m['name']}")
        bet_str = input("输入: 机台编号 投币数量 (如 3 5)，不投直接回车: ").strip()
        if bet_str:
            parts = bet_str.split()
            if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
                mid = int(parts[0]) - 1
                amt = int(parts[1])
                if 0 <= mid <= 8 and amt > 0:
                    place_bet(mid, amt)
                    name = SLOT_MACHINES[mid]["name"]
                    print(f"  已下注: {name} {min(amt, s['coins'])} 币")
                else:
                    print("  机台1-9，数量>0")
            else:
                print("  格式: 机台编号 数量")

        # 3. 创建联盟
        if can_create_alliance():
            if input("  创建联盟? (y/n): ").strip().lower() == "y":
                try_create_alliance()

        # 4. 结束本日
        input("\n按回车结束本日...")
        resolve_day()

        # 5. 简要日志
        s = get_state()
        print("\n--- 日志 ---")
        for e in s.get("log", [])[:5]:
            print(f"  [{e['year']}年{e['month']}月{e['day']}日] {e['msg']}")


if __name__ == "__main__":
    main()
