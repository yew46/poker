from persistence import ActiveTableStore
from poker import Table
from app import app
import poker_api


def seated_table(enable_time_bank=False):
    table = Table(
        "core",
        max_players=6,
        small_blind=5,
        big_blind=10,
        min_buyin=100,
        max_buyin=2000,
        enable_time_bank=enable_time_bank,
    )
    players = [table.add_player(name, 500) for name in ("房主", "玩家B", "玩家C")]
    for seat, player in enumerate(players):
        table.sit_player(player.id, seat)
    return table, players


def test_action_log_tracks_blinds_actions_and_pot():
    table, _ = seated_table()
    table.start_new_hand()
    current = table.get_current_player()
    table.process_action(current.id, "fold")
    labels = [event["label"] for event in table.current_hand_actions]
    assert labels[:2] == ["下小盲", "下大盲"]
    assert "弃牌" in labels
    assert table.current_hand_actions[0]["pot"] == 5
    assert table.current_hand_actions[1]["pot"] == 15


def test_host_controls_and_unlimited_buyin():
    table, players = seated_table()
    host, guest, _ = players
    try:
        table.host_control(guest.id, "pause")
        assert False, "guest must not control table"
    except ValueError:
        pass
    table.host_control(host.id, "pause")
    assert table.paused
    table.host_control(host.id, "resume")
    table.host_control(host.id, "lock")
    assert table.locked
    table.host_control(host.id, "adjust_chips", target_player_id=guest.id, chips=800)
    assert guest.chips == 800
    table.buy_in(guest.id, 250_000)
    assert guest.chips == 250_800
    table.host_control(host.id, "adjust_chips", target_player_id=guest.id, chips=1_000_000)
    assert guest.chips == 1_000_000


def test_sit_out_and_wait_for_big_blind():
    table, players = seated_table()
    player = players[1]
    table.set_sit_out(player.id, True)
    assert player not in table._eligible_players()
    table.set_sit_out(player.id, False, wait_for_big_blind=True)
    assert player.waiting_for_big_blind


def test_auto_rebuy_api_is_disabled():
    response = app.test_client().post(
        "/api/tables/legacy/auto-rebuy",
        json={"player_id": "legacy", "target": 1000},
    )
    assert response.status_code == 410
    assert "房主" in response.json["error"]


def test_leave_table_releases_player_immediately_or_after_active_hand():
    table, players = seated_table()
    guest = players[1]
    table.leave_table(guest.id)
    assert table._player_by_id(guest.id) is None

    table, players = seated_table()
    table.start_new_hand()
    current = table.get_current_player()
    table.leave_table(current.id)
    assert current.remove_after_hand
    assert current.folded
    if table.stage == table.STAGE_SHOWDOWN:
        table._apply_pending_departures()
        assert table._player_by_id(current.id) is None


def test_time_bank_extends_turn_before_timeout():
    table, _ = seated_table(enable_time_bank=True)
    table.start_new_hand()
    current = table.get_current_player()
    table.turn_started_at = 1
    assert table.check_automation(now=100) == "time_bank_activated"
    assert current.time_bank_seconds == 45
    assert table.check_automation(now=100) in {"turn_timeout_check", "turn_timeout_fold"}


def test_sqlite_snapshot_round_trip_and_delete(tmp_path):
    store = ActiveTableStore(str(tmp_path / "active.db"))
    table, _ = seated_table()
    table.chat_messages.append({"text": "仍在牌局中"})
    store.save(table)
    restored = store.load_all()["core"]
    assert restored.chat_messages[0]["text"] == "仍在牌局中"
    assert restored.host_player_id == table.host_player_id
    store.delete("core")
    assert store.load_all() == {}


def test_sqlite_drops_expired_snapshots_on_startup(tmp_path):
    store = ActiveTableStore(str(tmp_path / "expired.db"))
    table, _ = seated_table()
    store.save(table)
    with store._lock:
        store._connection.execute(
            "UPDATE active_tables SET updated_at = 1 WHERE table_id = ?",
            (table.id,),
        )
        store._connection.commit()
    assert store.load_all(max_age_seconds=60) == {}
    assert store.load_all() == {}


def test_maintenance_removes_abandoned_table(monkeypatch):
    table, players = seated_table()
    table.id = "abandoned"
    table.last_activity_at = 100
    for player in players:
        player.connected = False
    poker_api.tables[table.id] = table
    poker_api.store.save(table)
    monkeypatch.setattr(poker_api, "TABLE_RETENTION_SECONDS", 60)

    poker_api.run_table_maintenance(now=161)

    assert table.id not in poker_api.tables
    assert table.id not in poker_api.store.load_all()
