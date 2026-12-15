from poker.table import Table


def test_multi_allin_auto_showdown_and_start_next_hand():
    table = Table("table-test", max_players=6, small_blind=10, big_blind=20)

    # 四名已坐下玩家 + 一名观察者（不应参与牌局）
    player_a = table.add_player("Alice", 200, seat_index=0)
    player_b = table.add_player("Bob", 200, seat_index=1)
    player_c = table.add_player("Charlie", 200, seat_index=2)
    player_d = table.add_player("David", 200, seat_index=3)
    observer = table.add_player("Observer", 1000, seat_index=-1)

    table.start_new_hand()

    # 观察者不参与发牌
    assert len(observer.hand) == 0
    assert len(player_a.hand) == 2
    assert len(player_b.hand) == 2
    assert len(player_c.hand) == 2
    assert len(player_d.hand) == 2

    # 预设行动：两人 all-in，其余弃牌，验证自动进入 showdown
    all_in_ids = {player_a.id, player_b.id}
    max_actions = 20
    for _ in range(max_actions):
        if table.stage == Table.STAGE_SHOWDOWN:
            break
        current_player = table.get_current_player()
        assert current_player is not None
        action = Table.ACTION_ALL_IN if current_player.id in all_in_ids else Table.ACTION_FOLD
        result = table.process_action(current_player.id, action)
        assert result["success"] is True

    assert table.stage == Table.STAGE_SHOWDOWN
    assert len(table.community_cards) == 5
    assert table.showdown_result is not None
    assert player_a.all_in is True
    assert player_b.all_in is True

    # showdown 后应可继续开始下一局
    table.start_new_hand()
    assert table.stage == Table.STAGE_PREFLOP
    assert table.hand_number == 2
    assert len(observer.hand) == 0
