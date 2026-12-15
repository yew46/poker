"""
边池（Side Pot）功能测试脚本
测试多玩家 all-in 场景下的底池分配和结算
"""

import requests
import json

BASE_URL = "http://127.0.0.1:5001/api"


def print_section(title):
    """打印分隔标题"""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_pots(pots):
    """打印底池信息"""
    print("\n底池信息：")
    for i, pot in enumerate(pots):
        print(f"  {i+1}. {pot['type'].upper()} POT: {pot['amount']} 筹码 "
              f"(eligible: {pot['eligible_count']} 玩家)")


def test_scenario_1():
    """
    场景1: 三个玩家不同筹码 all-in
    Alice: 100, Bob: 200, Charlie: 400
    预期结果：
    - 主池: 300 (每人100)，三人竞争
    - 边池1: 200 (Bob和Charlie各100)，Bob和Charlie竞争
    - 边池2: 200 (Charlie独自)，Charlie独赢
    """
    print_section("场景1: 三个玩家不同筹码 all-in")

    # 创建牌桌
    response = requests.post(f"{BASE_URL}/tables", json={
        "max_players": 6,
        "small_blind": 5,
        "big_blind": 10
    })
    table_id = response.json()['table_id']
    print(f"✓ 牌桌创建成功: {table_id}")

    # 添加玩家（不同筹码）
    players = []
    chips_amounts = [100, 200, 400]
    names = ["Alice", "Bob", "Charlie"]

    for name, chips in zip(names, chips_amounts):
        response = requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
            "name": name,
            "chips": chips
        })
        player_data = response.json()
        players.append({
            "name": name,
            "id": player_data['player_id'],
            "chips": chips
        })
        print(f"✓ {name} 加入牌桌 (筹码: {chips})")

    # 开始游戏
    print("\n开始游戏...")
    response = requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")

    # 查看初始状态
    response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
    state = response.json()['state']

    # 让所有玩家 all-in
    print("\n玩家行动：")
    for i in range(3):
        current = state['current_player']
        if current:
            response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
                "player_id": current['id'],
                "action": "all_in"
            })
            print(f"  {current['name']} all-in")

            response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
            state = response.json()['state']

    # 查看底池状态
    print_pots(state['pots'])

    # 查看摊牌结果
    if 'showdown_result' in state:
        print("\n摊牌结果：")
        for pot_result in state['showdown_result']['pots']:
            print(f"\n  {pot_result['type'].upper()} POT ({pot_result['amount']} 筹码):")
            for winner in pot_result['winners']:
                print(f"    🏆 {winner['player_name']} 赢得 {winner['winnings']} 筹码")
                if winner['hand']:
                    print(f"       牌型: {winner['hand']['rank']} - {winner['hand']['description']}")

    print("\n最终筹码：")
    for p in state['players']:
        print(f"  {p['name']}: {p['chips']} 筹码")

    return table_id


def test_scenario_2():
    """
    场景2: 一人 all-in，其他人继续下注
    Alice: 50 (all-in), Bob: 500, Charlie: 500
    Alice all-in 后，Bob 和 Charlie 继续下注
    预期结果：
    - 主池: Alice 能赢的部分
    - 边池: Bob 和 Charlie 之间的竞争
    """
    print_section("场景2: 一人 all-in，其他人继续下注")

    # 创建牌桌
    response = requests.post(f"{BASE_URL}/tables", json={
        "max_players": 6,
        "small_blind": 5,
        "big_blind": 10
    })
    table_id = response.json()['table_id']
    print(f"✓ 牌桌创建成功: {table_id}")

    # 添加玩家
    players = []
    chips_amounts = [50, 500, 500]
    names = ["Alice", "Bob", "Charlie"]

    for name, chips in zip(names, chips_amounts):
        response = requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
            "name": name,
            "chips": chips
        })
        player_data = response.json()
        players.append({
            "name": name,
            "id": player_data['player_id'],
            "chips": chips
        })
        print(f"✓ {name} 加入牌桌 (筹码: {chips})")

    # 开始游戏
    print("\n开始游戏...")
    response = requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")
    response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
    state = response.json()['state']

    # Alice all-in (50)
    print("\n玩家行动：")
    current = state['current_player']
    response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
        "player_id": current['id'],
        "action": "all_in"
    })
    print(f"  {current['name']} all-in (50)")

    # Bob call 50, 然后 raise 到 100
    response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
    state = response.json()['state']
    current = state['current_player']
    response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
        "player_id": current['id'],
        "action": "raise",
        "amount": 100
    })
    print(f"  {current['name']} raise 到 100")

    # Charlie call 100
    response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
    state = response.json()['state']
    current = state['current_player']
    if current:
        response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
            "player_id": current['id'],
            "action": "call"
        })
        print(f"  {current['name']} call 100")

    # 查看底池状态
    response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
    state = response.json()['state']
    print_pots(state['pots'])

    # 继续到 showdown
    max_actions = 20
    action_count = 0
    while state['stage'] not in ['showdown', 'complete'] and action_count < max_actions:
        current = state.get('current_player')
        if not current:
            break

        # 简单策略：check 或 call
        if state['current_bet'] == current['current_bet']:
            action = "check"
        else:
            action = "call"

        response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
            "player_id": current['id'],
            "action": action
        })

        response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
        state = response.json()['state']
        action_count += 1

    # 查看摊牌结果
    if 'showdown_result' in state:
        print("\n摊牌结果：")
        for pot_result in state['showdown_result']['pots']:
            print(f"\n  {pot_result['type'].upper()} POT ({pot_result['amount']} 筹码):")
            for winner in pot_result['winners']:
                print(f"    🏆 {winner['player_name']} 赢得 {winner['winnings']} 筹码")
                if winner['hand']:
                    print(f"       牌型: {winner['hand']['rank']} - {winner['hand']['description']}")

    print("\n最终筹码：")
    for p in state['players']:
        print(f"  {p['name']}: {p['chips']} 筹码")

    return table_id


def test_scenario_3():
    """
    场景3: 复杂多边池场景
    4个玩家，不同筹码，多人 all-in
    """
    print_section("场景3: 复杂多边池 - 4个玩家不同筹码")

    # 创建牌桌
    response = requests.post(f"{BASE_URL}/tables", json={
        "max_players": 6,
        "small_blind": 5,
        "big_blind": 10
    })
    table_id = response.json()['table_id']
    print(f"✓ 牌桌创建成功: {table_id}")

    # 添加玩家
    chips_amounts = [50, 150, 300, 600]
    names = ["Alice", "Bob", "Charlie", "David"]

    players = []
    for name, chips in zip(names, chips_amounts):
        response = requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
            "name": name,
            "chips": chips
        })
        player_data = response.json()
        players.append({
            "name": name,
            "id": player_data['player_id'],
            "chips": chips
        })
        print(f"✓ {name} 加入牌桌 (筹码: {chips})")

    # 开始游戏
    print("\n开始游戏...")
    response = requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")

    # 所有玩家 all-in
    print("\n玩家行动：")
    response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
    state = response.json()['state']

    for i in range(4):
        current = state.get('current_player')
        if current:
            response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
                "player_id": current['id'],
                "action": "all_in"
            })
            print(f"  {current['name']} all-in")

            response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
            state = response.json()['state']

    # 查看底池状态
    print_pots(state['pots'])

    # 查看摊牌结果
    if 'showdown_result' in state:
        print("\n摊牌结果：")
        for pot_result in state['showdown_result']['pots']:
            print(f"\n  {pot_result['type'].upper()} POT ({pot_result['amount']} 筹码):")
            print(f"     有资格竞争: {pot_result['eligible_count']} 人")
            for winner in pot_result['winners']:
                print(f"    🏆 {winner['player_name']} 赢得 {winner['winnings']} 筹码")
                if winner['hand']:
                    print(f"       牌型: {winner['hand']['rank']} - {winner['hand']['description']}")

    print("\n最终筹码：")
    for p in state['players']:
        print(f"  {p['name']}: {p['chips']} 筹码")

    return table_id


if __name__ == "__main__":
    try:
        print("\n" + "=" * 70)
        print("  德州扑克边池（Side Pot）测试")
        print("=" * 70)

        test_scenario_1()
        test_scenario_2()
        test_scenario_3()

        print("\n" + "=" * 70)
        print("  所有测试完成！")
        print("=" * 70 + "\n")

    except requests.exceptions.ConnectionError:
        print("\n错误: 无法连接到服务器")
        print("请确保 Flask 服务器正在运行: python app.py\n")
    except Exception as e:
        print(f"\n发生错误: {e}")
        import traceback
        traceback.print_exc()
