import pytest

from app import app, socketio
from poker_api import player_to_device, session_to_player, tables


@pytest.fixture(autouse=True)
def clean_server_state():
    tables.clear()
    session_to_player.clear()
    player_to_device.clear()
    yield
    tables.clear()
    session_to_player.clear()
    player_to_device.clear()


def create_seated_table(client, player_count=2):
    response = client.post("/api/tables", json={
        "max_players": player_count,
        "small_blind": 5,
        "big_blind": 10,
    })
    assert response.status_code == 201
    table_id = response.json["table_id"]
    player_ids = []
    for seat in range(player_count):
        joined = client.post(f"/api/tables/{table_id}/join", json={
            "name": f"Player {seat + 1}",
            "chips": 0,
            "device_token": f"device-{seat}",
        })
        assert joined.status_code == 201
        player_id = joined.json["player_id"]
        seated = client.post(f"/api/tables/{table_id}/sit", json={
            "player_id": player_id,
            "seat_index": seat,
            "buyin_amount": 1000,
        })
        assert seated.status_code == 200
        player_ids.append(player_id)
    return table_id, player_ids


def test_http_game_can_play_multiple_hands():
    client = app.test_client()
    table_id, player_ids = create_seated_table(client, 3)

    for hand_number in range(1, 6):
        started = client.post(f"/api/tables/{table_id}/start-hand", json={
            "player_id": player_ids[0],
        })
        assert started.status_code == 200
        assert started.json["hand_number"] == hand_number

        for _ in range(60):
            state = client.get(
                f"/api/tables/{table_id}/state?player_id={player_ids[0]}"
            ).json["state"]
            if state["stage"] == "showdown":
                break
            current = state["current_player"]
            available = state["available_actions"]
            action = "check" if available["can_check"] else "call"
            acted = client.post(f"/api/tables/{table_id}/action", json={
                "player_id": current["id"],
                "action": action,
            })
            assert acted.status_code == 200, acted.json
        else:
            pytest.fail("hand did not reach showdown")


def test_websocket_broadcast_is_private_and_reconnectable():
    http = app.test_client()
    table_id, player_ids = create_seated_table(http, 2)
    first = socketio.test_client(app)
    second = socketio.test_client(app)
    first.emit("join_table", {"table_id": table_id, "player_id": player_ids[0]})
    second.emit("join_table", {"table_id": table_id, "player_id": player_ids[1]})
    first.get_received()
    second.get_received()

    started = http.post(f"/api/tables/{table_id}/start-hand", json={
        "player_id": player_ids[0],
    })
    assert started.status_code == 200

    first_events = first.get_received()
    second_events = second.get_received()
    first_state = next(
        event["args"][0]["state"]
        for event in first_events
        if event["name"] == "table_state_updated"
    )
    second_state = next(
        event["args"][0]["state"]
        for event in second_events
        if event["name"] == "table_state_updated"
    )

    first_player = next(p for p in first_state["players"] if p["id"] == player_ids[0])
    first_view_of_second = next(p for p in first_state["players"] if p["id"] == player_ids[1])
    second_player = next(p for p in second_state["players"] if p["id"] == player_ids[1])
    assert len(first_player["hand"]) == 2
    assert "hand" not in first_view_of_second
    assert len(second_player["hand"]) == 2

    first.disconnect()
    assert tables[table_id]._player_by_id(player_ids[0]).seat_index >= 0
    replacement = socketio.test_client(app)
    replacement.emit("join_table", {"table_id": table_id, "player_id": player_ids[0]})
    assert tables[table_id]._player_by_id(player_ids[0]).connected
    replacement.disconnect()
    second.disconnect()


def test_invalid_payloads_return_400_not_500():
    client = app.test_client()
    bad_table = client.post("/api/tables", json={
        "max_players": "many",
        "small_blind": 5,
        "big_blind": 10,
    })
    assert bad_table.status_code == 400

    table_id, player_ids = create_seated_table(client)
    bad_buyin = client.post(
        f"/api/tables/{table_id}/players/{player_ids[0]}/buyin",
        json={"amount": "lots"},
    )
    assert bad_buyin.status_code == 400


def test_leave_table_releases_device_and_does_not_redirect_back():
    client = app.test_client()
    created = client.post("/api/tables", json={
        "max_players": 2,
        "small_blind": 5,
        "big_blind": 10,
    })
    table_id = created.json["table_id"]
    joined = client.post(f"/api/tables/{table_id}/join", json={
        "name": "Leaving player",
        "chips": 0,
        "device_token": "leave-device",
    })
    player_id = joined.json["player_id"]
    left = client.post(f"/api/tables/{table_id}/leave", json={
        "player_id": player_id,
    })
    assert left.status_code == 200
    assert left.json["success"]
    assert table_id not in tables
    assert player_id not in player_to_device


def test_disconnected_host_recovers_identity_after_browser_storage_is_cleared():
    client = app.test_client()
    created = client.post("/api/tables", json={
        "max_players": 3,
        "small_blind": 5,
        "big_blind": 10,
    })
    table_id = created.json["table_id"]
    joined = client.post(f"/api/tables/{table_id}/join", json={
        "name": "Host Player",
        "chips": 0,
        "device_token": "original-host-device",
    })
    host_id = joined.json["player_id"]
    host = tables[table_id]._player_by_id(host_id)
    host.connected = False
    host.disconnected_at = 100
    tables[table_id].locked = True

    restored = client.post(f"/api/tables/{table_id}/join", json={
        "name": "Host Player",
        "chips": 0,
        "device_token": "new-device-after-storage-reset",
    })

    assert restored.status_code == 200
    assert restored.json["restored_host"] is True
    assert restored.json["player_id"] == host_id
    assert tables[table_id].host_player_id == host_id
    assert len(tables[table_id].players) == 1
    assert player_to_device[host_id] == "new-device-after-storage-reset"


def test_remaining_player_can_restart_when_busted_host_is_out_of_seat():
    client = app.test_client()
    table_id, player_ids = create_seated_table(client, 3)
    table = tables[table_id]
    host = table._player_by_id(player_ids[0])
    host.chips = 0
    host.seat_index = -1
    table.stage = table.STAGE_SHOWDOWN

    started = client.post(f"/api/tables/{table_id}/start-hand", json={
        "player_id": player_ids[1],
    })

    assert started.status_code == 200
    assert started.json["success"] is True
    assert table.hand_player_ids == player_ids[1:]


def test_chat_broadcast_rejects_spoofing_and_history_endpoint_works():
    http = app.test_client()
    table_id, player_ids = create_seated_table(http, 2)
    first = socketio.test_client(app)
    second = socketio.test_client(app)
    first.emit("join_table", {"table_id": table_id, "player_id": player_ids[0]})
    second.emit("join_table", {"table_id": table_id, "player_id": player_ids[1]})
    first.get_received()
    second.get_received()

    first.emit("send_chat_message", {
        "table_id": table_id,
        "player_id": player_ids[0],
        "text": "good luck",
    })
    second_events = second.get_received()
    chat = next(event for event in second_events if event["name"] == "chat_message")
    assert chat["args"][0]["message"]["text"] == "good luck"
    assert chat["args"][0]["message"]["player_id"] == player_ids[0]

    first.emit("send_chat_message", {
        "table_id": table_id,
        "player_id": player_ids[1],
        "text": "spoof",
    })
    error = next(event for event in first.get_received() if event["name"] == "chat_error")
    assert "身份验证失败" in error["args"][0]["message"]

    table = tables[table_id]
    table.start_new_hand()
    while table.stage in table.BETTING_STAGES:
        current = table.get_current_player()
        actions = table.get_available_actions(current)
        table.process_action(current.id, "check" if actions["can_check"] else "call")
    history = http.get(f"/api/tables/{table_id}/history")
    assert history.status_code == 200
    assert history.json["count"] == 1
    assert history.json["hands"][0]["hand_number"] == 1

    first.disconnect()
    second.disconnect()
