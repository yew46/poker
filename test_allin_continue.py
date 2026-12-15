"""
All-in 和继续下注的综合测试脚本
测试复杂的all-in场景和多轮下注
"""

import requests
import json
import time

BASE_URL = "http://127.0.0.1:5001/api"


def print_section(title):
    """打印分隔标题"""
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def print_pots(state):
    """打印底池信息"""
    pots = state.get('pots', [])
    total = state.get('total_pot', 0)
    print(f"\n底池状态 (总计: {total} 筹码):")
    for i, pot in enumerate(pots):
        print(f"  {i+1}. {pot['type'].upper()}: {pot['amount']} 筹码 "
              f"(eligible: {pot['eligible_count']} 玩家)")


def print_players(state):
    """打印玩家状态"""
    print("\n玩家状态:")
    for p in state['players']:
        status = []
        if p['folded']:
            status.append("已弃牌")
        if p['all_in']:
            status.append("ALL-IN")
        status_str = f" ({', '.join(status)})" if status else ""
        print(f"  {p['name']}: {p['chips']} 筹码, 本轮下注: {p['current_bet']}{status_str}")


def get_state(table_id):
    """获取牌桌状态"""
    response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
    return response.json()['state']


def player_action(table_id, player_id, action, amount=0):
    """执行玩家行动"""
    response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
        "player_id": player_id,
        "action": action,
        "amount": amount
    })
    return response.json()


def test_case_1():
    """
    案例1: 一人all-in，其他人继续下注
    A: 100 all-in
    B: 300
    C: 500
    B、C 在多轮继续下注
    """
    print_section("案例1: 一人all-in，其他人继续下注")

    # 创建牌桌
    response = requests.post(f"{BASE_URL}/tables", json={
        "max_players": 6,
        "small_blind": 5,
        "big_blind": 10
    })
    table_id = response.json()['table_id']
    print(f"✓ 牌桌创建: {table_id}")

    # 添加玩家
    players = {}
    chips_map = {"Alice": 100, "Bob": 300, "Charlie": 500}

    for name, chips in chips_map.items():
        response = requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
            "name": name,
            "chips": chips
        })
        players[name] = response.json()['player_id']
        print(f"✓ {name} 加入 ({chips} 筹码)")

    # 开始游戏
    print("\n开始游戏...")
    requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")
    state = get_state(table_id)

    print(f"初始阶段: {state['stage']}")
    print_players(state)

    # Alice all-in (100)
    print("\n行动轮次:")
    current = state['current_player']
    if current['name'] == "Alice":
        result = player_action(table_id, current['id'], "all_in")
        print(f"  Alice all-in")
    else:
        # 其他玩家先行动
        while state['current_player']['name'] != "Alice":
            current = state['current_player']
            result = player_action(table_id, current['id'], "call")
            print(f"  {current['name']} call")
            state = get_state(table_id)
        # Alice all-in
        current = state['current_player']
        result = player_action(table_id, current['id'], "all_in")
        print(f"  Alice all-in")

    state = get_state(table_id)

    # Bob raise到150
    current = state.get('current_player')
    if current:
        result = player_action(table_id, current['id'], "raise", 150)
        print(f"  {current['name']} raise 到 150")
        state = get_state(table_id)

    # Charlie call 150
    current = state.get('current_player')
    if current:
        result = player_action(table_id, current['id'], "call")
        print(f"  {current['name']} call")
        state = get_state(table_id)

    print_pots(state)
    print_players(state)

    # 继续游戏直到showdown
    print("\n继续游戏...")
    max_actions = 30
    actions = 0

    while state['stage'] not in ['showdown', 'complete'] and actions < max_actions:
        current = state.get('current_player')
        if not current:
            break

        # 简单策略：check或call
        if state['current_bet'] == current['current_bet']:
            action = "check"
            result = player_action(table_id, current['id'], "check")
            print(f"  [{state['stage']}] {current['name']} check")
        else:
            action = "call"
            result = player_action(table_id, current['id'], "call")
            print(f"  [{state['stage']}] {current['name']} call")

        state = get_state(table_id)
        actions += 1

        # 检查阶段变化
        if state['stage'] in ['flop', 'turn', 'river', 'showdown']:
            print(f"\n→ 进入 {state['stage'].upper()} 阶段")
            if state['community_cards']:
                cards = [c['display'] for c in state['community_cards']]
                print(f"  公共牌: {', '.join(cards)}")
            print_pots(state)

        time.sleep(0.05)

    # 显示结算结果
    if 'showdown_result' in state:
        print("\n摊牌结果:")
        for pot_result in state['showdown_result']['pots']:
            print(f"\n  {pot_result['type'].upper()} POT ({pot_result['amount']} 筹码):")
            for winner in pot_result['winners']:
                print(f"    🏆 {winner['player_name']} 赢得 {winner['winnings']} 筹码")
                if winner['hand']:
                    print(f"       {winner['hand']['rank']} - {winner['hand']['description']}")

    print("\n最终筹码:")
    for p in state['players']:
        print(f"  {p['name']}: {p['chips']} 筹码")

    return table_id


def test_case_2():
    """
    案例2: 多人不同比例all-in
    A: 100 all-in
    B: 200 all-in
    C: 500 all-in
    D: 500 call
    """
    print_section("案例2: 多人不同比例all-in")

    response = requests.post(f"{BASE_URL}/tables", json={
        "max_players": 6,
        "small_blind": 5,
        "big_blind": 10
    })
    table_id = response.json()['table_id']
    print(f"✓ 牌桌创建: {table_id}")

    # 添加玩家
    players = {}
    chips_map = {"Alice": 100, "Bob": 200, "Charlie": 500, "David": 500}

    for name, chips in chips_map.items():
        response = requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
            "name": name,
            "chips": chips
        })
        players[name] = response.json()['player_id']
        print(f"✓ {name} 加入 ({chips} 筹码)")

    # 开始游戏
    print("\n开始游戏...")
    requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")
    state = get_state(table_id)

    print(f"初始阶段: {state['stage']}")

    # 所有玩家依次all-in或call
    print("\n行动:")
    for i in range(4):
        current = state.get('current_player')
        if not current:
            break

        if current['name'] in ["Alice", "Bob", "Charlie"]:
            result = player_action(table_id, current['id'], "all_in")
            print(f"  {current['name']} all-in")
        else:  # David
            result = player_action(table_id, current['id'], "call")
            print(f"  {current['name']} call")

        state = get_state(table_id)

    print_pots(state)
    print_players(state)

    # 显示摊牌结果
    if 'showdown_result' in state:
        print("\n摊牌结果:")
        for pot_result in state['showdown_result']['pots']:
            print(f"\n  {pot_result['type'].upper()} POT ({pot_result['amount']} 筹码):")
            print(f"     有资格竞争: {pot_result['eligible_count']} 人")
            for winner in pot_result['winners']:
                print(f"    🏆 {winner['player_name']} 赢得 {winner['winnings']} 筹码")
                if winner['hand']:
                    print(f"       {winner['hand']['rank']} - {winner['hand']['description']}")

    print("\n最终筹码:")
    for p in state['players']:
        print(f"  {p['name']}: {p['chips']} 筹码")

    return table_id


def test_case_3():
    """
    案例3: 全体玩家all-in，直接跳过所有轮次至showdown
    """
    print_section("案例3: 全体玩家all-in，直接跳至showdown")

    response = requests.post(f"{BASE_URL}/tables", json={
        "max_players": 6,
        "small_blind": 5,
        "big_blind": 10
    })
    table_id = response.json()['table_id']
    print(f"✓ 牌桌创建: {table_id}")

    # 添加玩家
    players = {}
    chips_map = {"Alice": 150, "Bob": 200, "Charlie": 300}

    for name, chips in chips_map.items():
        response = requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
            "name": name,
            "chips": chips
        })
        players[name] = response.json()['player_id']
        print(f"✓ {name} 加入 ({chips} 筹码)")

    # 开始游戏
    print("\n开始游戏...")
    requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")
    state = get_state(table_id)

    print(f"初始阶段: {state['stage']}")
    print("初始公共牌数:", len(state['community_cards']))

    # 所有玩家all-in
    print("\n行动: 所有玩家all-in")
    for i in range(3):
        current = state.get('current_player')
        if not current:
            break

        result = player_action(table_id, current['id'], "all_in")
        print(f"  {current['name']} all-in")
        state = get_state(table_id)

        # 检查是否直接跳到showdown
        if state['stage'] == 'showdown':
            print(f"\n✓ 所有玩家all-in后直接进入 SHOWDOWN!")
            break

    print(f"\n当前阶段: {state['stage']}")
    print(f"公共牌数: {len(state['community_cards'])}")
    if state['community_cards']:
        cards = [c['display'] for c in state['community_cards']]
        print(f"公共牌: {', '.join(cards)}")

    print_pots(state)
    print_players(state)

    # 显示摊牌结果
    if 'showdown_result' in state:
        print("\n摊牌结果:")
        for pot_result in state['showdown_result']['pots']:
            print(f"\n  {pot_result['type'].upper()} POT ({pot_result['amount']} 筹码):")
            for winner in pot_result['winners']:
                print(f"    🏆 {winner['player_name']} 赢得 {winner['winnings']} 筹码")
                if winner['hand']:
                    print(f"       {winner['hand']['rank']} - {winner['hand']['description']}")

    print("\n最终筹码:")
    for p in state['players']:
        print(f"  {p['name']}: {p['chips']} 筹码")

    # 验证筹码守恒
    final_total = sum(p['chips'] for p in state['players'])
    initial_total = sum(chips_map.values())
    print(f"\n筹码验证:")
    print(f"  初始总筹码: {initial_total}")
    print(f"  最终总筹码: {final_total}")
    print(f"  ✓ 筹码守恒!" if final_total == initial_total else f"  ✗ 筹码不守恒!")

    return table_id


if __name__ == "__main__":
    try:
        print("\n" + "=" * 80)
        print("  All-in 和继续下注综合测试")
        print("=" * 80)

        test_case_1()
        time.sleep(1)

        test_case_2()
        time.sleep(1)

        test_case_3()

        print("\n" + "=" * 80)
        print("  ✓ 所有测试完成！")
        print("=" * 80 + "\n")

    except requests.exceptions.ConnectionError:
        print("\n错误: 无法连接到服务器")
        print("请确保 Flask 服务器正在运行: python app.py\n")
    except Exception as e:
        print(f"\n发生错误: {e}")
        import traceback
        traceback.print_exc()
