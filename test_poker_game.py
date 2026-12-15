"""
德州扑克完整游戏测试脚本
测试牌型判定和摊牌结算功能
"""

import requests
import json
import time

BASE_URL = "http://127.0.0.1:5001/api"


def print_section(title):
    """打印分隔标题"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def test_poker_game():
    """完整游戏流程测试"""

    # 1. 创建牌桌
    print_section("1. 创建牌桌")
    response = requests.post(f"{BASE_URL}/tables", json={
        "max_players": 6,
        "small_blind": 10,
        "big_blind": 20
    })
    data = response.json()
    table_id = data['table_id']
    print(f"✓ 牌桌创建成功")
    print(f"  Table ID: {table_id}")
    print(f"  小盲/大盲: {data['table']['small_blind']}/{data['table']['big_blind']}")

    # 2. 添加玩家
    print_section("2. 添加玩家")
    players = []
    for name in ["Alice", "Bob", "Charlie"]:
        response = requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
            "name": name,
            "chips": 1000
        })
        player_data = response.json()
        players.append({
            "name": name,
            "id": player_data['player_id']
        })
        print(f"✓ {name} 加入牌桌 (筹码: 1000)")

    # 3. 开始游戏
    print_section("3. 开始第一局")
    response = requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")
    data = response.json()
    print(f"✓ 第 {data['hand_number']} 局开始")
    print(f"  游戏阶段: {data['state']['stage']}")
    print(f"  底池: {data['state']['total_pot']}")

    # 查看自己的手牌
    print("\n玩家手牌：")
    for player in players:
        response = requests.get(
            f"{BASE_URL}/tables/{table_id}/state",
            params={"player_id": player['id']}
        )
        state = response.json()['state']
        for p in state['players']:
            if p['id'] == player['id']:
                hand = p.get('hand', [])
                hand_str = ', '.join([c['display'] for c in hand])
                print(f"  {player['name']}: {hand_str}")

    # 4. 模拟游戏进程
    print_section("4. 游戏进程")

    # 获取当前状态
    response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
    state = response.json()['state']

    round_num = 1
    max_rounds = 20  # 防止无限循环

    while state['stage'] not in ['showdown', 'complete'] and round_num <= max_rounds:
        current_player = state.get('current_player')
        if not current_player:
            break

        player_name = current_player['name']
        current_bet = state['current_bet']
        player_bet = current_player['current_bet']

        # 简单策略：如果需要跟注金额不大，就跟注；否则弃牌
        need_to_call = current_bet - player_bet

        if need_to_call == 0:
            action = "check"
            print(f"  {player_name} 过牌 (check)")
        elif need_to_call <= 50:
            action = "call"
            print(f"  {player_name} 跟注 {need_to_call} (call)")
        else:
            action = "fold"
            print(f"  {player_name} 弃牌 (fold)")

        # 执行行动
        response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
            "player_id": current_player['id'],
            "action": action
        })

        if not response.json().get('success'):
            print(f"  错误: {response.json().get('error')}")
            break

        # 获取新状态
        response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
        new_state = response.json()['state']

        # 检查阶段是否改变
        if new_state['stage'] != state['stage']:
            print(f"\n→ 进入新阶段: {new_state['stage']}")
            if new_state['stage'] == 'flop':
                community = [c['display'] for c in new_state['community_cards']]
                print(f"  公共牌: {', '.join(community)}")
            elif new_state['stage'] == 'turn':
                community = [c['display'] for c in new_state['community_cards']]
                print(f"  公共牌: {', '.join(community)}")
            elif new_state['stage'] == 'river':
                community = [c['display'] for c in new_state['community_cards']]
                print(f"  公共牌: {', '.join(community)}")
            elif new_state['stage'] == 'showdown':
                print(f"  进入摊牌阶段！")

        state = new_state
        round_num += 1

        time.sleep(0.1)  # 稍微延迟，便于观察

    # 5. 显示摊牌结果
    print_section("5. 摊牌结果")
    response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
    final_state = response.json()['state']

    if 'showdown_result' in final_state:
        result = final_state['showdown_result']
        print(f"\n底池信息：")

        for pot_result in result.get('pots', []):
            print(f"\n  {pot_result['type'].upper()} POT ({pot_result['amount']} 筹码):")
            for winner in pot_result['winners']:
                print(f"    🏆 {winner['player_name']} 赢得 {winner['winnings']} 筹码")
                if winner['hand']:
                    print(f"       牌型: {winner['hand']['rank']}")
                    print(f"       描述: {winner['hand']['description']}")
                    best_five = [c['display'] for c in winner['hand']['best_five']]
                    print(f"       最佳五张: {', '.join(best_five)}")
                else:
                    print(f"       原因: {winner.get('reason', 'N/A')}")
    else:
        print("游戏尚未结束或没有摊牌")

    # 6. 显示最终筹码
    print_section("6. 最终筹码")
    for p in final_state['players']:
        print(f"  {p['name']}: {p['chips']} 筹码")

    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    try:
        test_poker_game()
    except requests.exceptions.ConnectionError:
        print("错误: 无法连接到服务器，请确保 Flask 服务器正在运行")
        print("运行命令: python app.py")
    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
