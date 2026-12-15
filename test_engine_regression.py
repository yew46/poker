import random

from poker import Card, PotManager, Table


def make_table(stacks, small_blind=5, big_blind=10):
    table = Table("test", max_players=max(2, len(stacks)), small_blind=small_blind, big_blind=big_blind)
    players = []
    for seat, chips in enumerate(stacks):
        player = table.add_player(f"P{seat + 1}", chips)
        table.sit_player(player.id, seat)
        players.append(player)
    return table, players


def play_passively(table, max_actions=100):
    actions = 0
    while table.stage in Table.BETTING_STAGES:
        current = table.get_current_player()
        assert current is not None, f"stuck at {table.stage}"
        available = table.get_available_actions(current)
        action = Table.ACTION_CHECK if available["can_check"] else Table.ACTION_CALL
        result = table.process_action(current.id, action)
        assert result["success"], result
        actions += 1
        assert actions <= max_actions, "betting loop did not terminate"
    assert table.stage == Table.STAGE_SHOWDOWN


def test_heads_up_blinds_and_action_order():
    table, players = make_table([1000, 1000])
    table.start_new_hand()
    dealer, big_blind = players

    assert dealer.is_small_blind if hasattr(dealer, "is_small_blind") else True
    assert dealer.current_bet == 5
    assert big_blind.current_bet == 10
    assert table.get_current_player() is dealer

    table.process_action(dealer.id, Table.ACTION_CALL)
    table.process_action(big_blind.id, Table.ACTION_CHECK)
    assert table.stage == Table.STAGE_FLOP
    assert table.get_current_player() is big_blind


def test_all_in_with_one_player_able_to_act_runs_board_immediately():
    table, players = make_table([100, 500, 500])
    table.start_new_hand()

    # Force a clean all-in/call sequence from the current action order.
    first = table.get_current_player()
    assert first is players[0]
    assert table.process_action(first.id, Table.ACTION_ALL_IN)["success"]

    while table.stage in Table.BETTING_STAGES:
        current = table.get_current_player()
        available = table.get_available_actions(current)
        action = Table.ACTION_CHECK if available["can_check"] else Table.ACTION_CALL
        assert table.process_action(current.id, action)["success"]

    assert table.stage == Table.STAGE_SHOWDOWN
    assert len(table.community_cards) == 5
    assert table.showdown_result


def test_duplicate_short_stack_levels_create_return_not_winnable_main_pot():
    manager = PotManager()
    manager.distribute_bets([
        ("short-a", "Short A", 500, 500),
        ("short-b", "Short B", 500, 500),
        ("deep", "Deep", 1000, 1000),
    ])

    assert [(pot.type, pot.amount) for pot in manager.pots] == [
        ("main", 1500),
        ("return", 500),
    ]
    assert manager.pots[0].eligible_player_ids == {"short-a", "short-b", "deep"}
    assert manager.pots[1].eligible_player_ids == {"deep"}


def test_short_stack_winner_cannot_win_deep_players_unmatched_all_in():
    table, players = make_table([500, 500, 1000])
    short_winner, short_loser, deep_player = players
    table.hand_player_ids = [player.id for player in players]
    table.hand_start_stacks = {player.id: stack for player, stack in zip(players, [500, 500, 1000])}

    short_winner.hand = [Card("♠", "A"), Card("♥", "A")]
    short_loser.hand = [Card("♠", "K"), Card("♥", "K")]
    deep_player.hand = [Card("♠", "Q"), Card("♥", "Q")]
    table.community_cards = [
        Card("♣", "2"),
        Card("♦", "3"),
        Card("♠", "4"),
        Card("♣", "8"),
        Card("♦", "9"),
    ]

    for player, committed in zip(players, [500, 500, 1000]):
        player.chips = 0
        player.total_bet = committed
        player.all_in = True

    table._rebuild_pots()
    table._perform_showdown()

    assert [player.chips for player in players] == [1500, 0, 500]
    assert sum(player.chips for player in players) == 2000
    assert [(pot["type"], pot["amount"]) for pot in table.showdown_result["pots"]] == [
        ("main", 1500),
        ("return", 500),
    ]
    assert table.showdown_result["pots"][0]["winners"][0]["net_winnings"] == 1000
    assert table.showdown_result["pots"][1]["winners"][0]["net_winnings"] == 0


def test_heads_up_500_stack_only_wins_matched_part_of_1000_all_in():
    table, players = make_table([500, 1000])
    short_stack, deep_stack = players
    table.hand_player_ids = [player.id for player in players]
    table.hand_start_stacks = {short_stack.id: 500, deep_stack.id: 1000}
    short_stack.hand = [Card("♠", "A"), Card("♥", "A")]
    deep_stack.hand = [Card("♠", "K"), Card("♥", "K")]
    table.community_cards = [
        Card("♣", "2"),
        Card("♦", "3"),
        Card("♠", "4"),
        Card("♣", "8"),
        Card("♦", "9"),
    ]

    for player, committed in ((short_stack, 500), (deep_stack, 1000)):
        player.chips = 0
        player.total_bet = committed
        player.all_in = True

    table._rebuild_pots()
    table._perform_showdown()

    assert [short_stack.chips, deep_stack.chips] == [1000, 500]
    assert [(pot["type"], pot["amount"]) for pot in table.showdown_result["pots"]] == [
        ("main", 1000),
        ("return", 500),
    ]
    assert table.showdown_result["pots"][0]["winners"][0]["net_winnings"] == 500


def test_three_player_table_continues_when_one_player_is_busted():
    table, players = make_table([500, 1000, 1000])
    busted_host, player_two, player_three = players
    table.start_new_hand()

    # Model the completed hand state after the first player loses the stack.
    busted_host.chips = 0
    table.stage = Table.STAGE_SHOWDOWN
    table.hand_finished_at = 100

    event = table.check_automation(now=100 + table.next_hand_delay)

    assert event == "hand_started_automatically"
    assert table.stage == Table.STAGE_PREFLOP
    assert table.hand_player_ids == [player_two.id, player_three.id]
    assert busted_host.seat_index == -1
    assert table.host_player_id == busted_host.id
    assert table.can_player_start_hand(player_two.id)


def test_server_timeout_checks_or_folds():
    table, _ = make_table([1000, 1000, 1000])
    table.start_new_hand()
    timed_out = table.get_current_player()
    table.turn_started_at = 1

    event = table.check_automation(now=100)
    assert event in {"turn_timeout_check", "turn_timeout_fold"}
    assert table.get_current_player() is not timed_out


def test_mid_hand_stand_keeps_roster_and_does_not_stall():
    table, players = make_table([1000, 1000, 1000])
    table.start_new_hand()
    roster = list(table.hand_player_ids)
    current = table.get_current_player()

    table.stand_player(current.id)
    assert table.hand_player_ids == roster
    assert current.leave_after_hand
    assert current.seat_index >= 0
    play_passively(table)

    table.start_new_hand()
    assert current.seat_index == -1
    assert current.id not in table.hand_player_ids


def test_cards_are_unique_and_burn_cards_are_consumed():
    table, _ = make_table([1000, 1000, 1000, 1000])
    table.start_new_hand()
    play_passively(table)

    visible = list(table.community_cards)
    for player in table._get_hand_players():
        visible.extend(player.hand)
    identities = {(card.suit, card.rank) for card in visible}
    assert len(identities) == len(visible)
    # 8 hole cards + 5 board cards + 3 burn cards.
    assert table.deck.remaining() == 52 - 8 - 5 - 3


def test_completed_hand_records_zero_sum_profit_history():
    table, players = make_table([1000, 1000, 1000])
    table.start_new_hand()
    play_passively(table)

    assert len(table.hand_history) == 1
    hand = table.hand_history[0]
    assert hand["hand_number"] == 1
    assert hand["pot"] == sum(player.total_bet for player in players)
    assert sum(result["net"] for result in hand["results"]) == 0
    assert all("start_stack" in result for result in hand["results"])


def test_chat_is_bounded_and_rate_limited():
    table, players = make_table([1000, 1000])
    message = table.add_chat_message(players[0].id, "  hello   table  ", now=100)
    assert message["text"] == "hello table"

    try:
        table.add_chat_message(players[0].id, "too fast", now=100.1)
    except ValueError as exc:
        assert "发送太快" in str(exc)
    else:
        raise AssertionError("chat rate limit was not enforced")


def test_one_hundred_hands_never_stall_and_conserve_chips():
    rng = random.Random(20260718)
    table, players = make_table([100_000] * 6)
    initial_total = sum(p.chips for p in players)

    for _ in range(100):
        table.start_new_hand()
        action_count = 0
        while table.stage in Table.BETTING_STAGES:
            current = table.get_current_player()
            assert current is not None
            available = table.get_available_actions(current)
            roll = rng.random()

            if roll < 0.05 and available["can_fold"]:
                action, amount = Table.ACTION_FOLD, 0
            elif roll < 0.16 and available["can_raise"]:
                action = Table.ACTION_RAISE
                amount = min(
                    available["max_raise_to"],
                    available["min_raise_to"] + table.big_blind * rng.randint(0, 3),
                )
            elif available["can_check"]:
                action, amount = Table.ACTION_CHECK, 0
            else:
                action, amount = Table.ACTION_CALL, 0

            result = table.process_action(current.id, action, amount)
            assert result["success"], result
            action_count += 1
            assert action_count < 300, f"hand {table.hand_number} stalled"

        assert table.stage == Table.STAGE_SHOWDOWN
        assert table.showdown_result is not None
        assert sum(p.chips for p in players) == initial_total
