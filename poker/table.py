"""Server-authoritative Texas Hold'em table state machine."""

from __future__ import annotations

import threading
import time
import uuid
from typing import Dict, List, Optional

from .deck import Card, Deck
from .hand_evaluator import HandEvaluator
from .player import Player
from .pot import PotManager


class Table:
    STAGE_WAITING = "waiting"
    STAGE_PREFLOP = "preflop"
    STAGE_FLOP = "flop"
    STAGE_TURN = "turn"
    STAGE_RIVER = "river"
    STAGE_SHOWDOWN = "showdown"
    STAGE_COMPLETE = "complete"

    ACTION_FOLD = "fold"
    ACTION_CHECK = "check"
    ACTION_CALL = "call"
    ACTION_RAISE = "raise"
    ACTION_ALL_IN = "all_in"

    BETTING_STAGES = {
        STAGE_PREFLOP,
        STAGE_FLOP,
        STAGE_TURN,
        STAGE_RIVER,
    }

    def __init__(
        self,
        table_id: str,
        max_players: int = 9,
        small_blind: int = 10,
        big_blind: int = 20,
        min_buyin: Optional[int] = None,
        max_buyin: Optional[int] = None,
        enable_time_bank: bool = False,
    ):
        self.id = table_id
        self.max_players = max_players
        self.small_blind = small_blind
        self.big_blind = big_blind
        self.min_buyin = min_buyin if min_buyin is not None else big_blind
        # Private club tables intentionally have no chip ceiling. The
        # parameter remains accepted for backwards-compatible snapshots/API
        # clients, but is no longer enforced.
        self.max_buyin = None
        self.enable_time_bank = enable_time_bank
        if self.min_buyin < self.big_blind:
            raise ValueError("买入范围设置无效")

        self.players: List[Player] = []
        self.host_player_id: Optional[str] = None
        self.paused = False
        self.locked = False
        self.auto_next_hand = True
        self.deck: Optional[Deck] = None
        self.community_cards: List[Card] = []

        # This is a physical seat number, not a changing list index.
        self.dealer_position = -1
        self.current_player_index = 0
        self.stage = self.STAGE_WAITING

        self.pot_manager = PotManager()
        self.current_bet = 0
        self.min_raise = self.big_blind
        self.last_raise_amount = 0

        self.hand_number = 0
        self.showdown_result = None
        self.hand_player_ids: List[str] = []
        self.hand_start_stacks: Dict[str, int] = {}
        self.hand_history: List[Dict] = []
        self.current_hand_actions: List[Dict] = []
        self.chat_messages: List[Dict] = []
        self._chat_timestamps: Dict[str, List[float]] = {}
        self.players_acted_this_round: set[str] = set()
        self.raise_blocked_player_ids: set[str] = set()
        self.last_aggressor_index = -1

        self.turn_started_at: Optional[float] = None
        self.base_turn_time_limit = 30
        self.turn_time_limit = self.base_turn_time_limit
        self.time_bank_chunk = 15
        self.time_bank_active = False
        self.hand_finished_at: Optional[float] = None
        self.next_hand_delay = 5
        self.revision = 0
        self.created_at = time.time()
        self.last_activity_at = self.created_at
        self._lock = threading.RLock()

    def __getstate__(self):
        state = self.__dict__.copy()
        state.pop("_lock", None)
        return state

    def __setstate__(self, state):
        self.__dict__.update(state)
        self._lock = threading.RLock()
        # Forward-compatible defaults for snapshots made by older builds.
        defaults = {
            "host_player_id": None,
            "paused": False,
            "locked": False,
            "auto_next_hand": True,
            "min_buyin": self.big_blind * 20,
            "max_buyin": None,
            "current_hand_actions": [],
            "base_turn_time_limit": 30,
            "time_bank_chunk": 15,
            "time_bank_active": False,
            "enable_time_bank": False,
            "created_at": time.time(),
            "last_activity_at": time.time(),
        }
        for key, value in defaults.items():
            if not hasattr(self, key):
                setattr(self, key, value)
        self.max_buyin = None
        for player in self.players:
            for key, value in {
                "sitting_out": False,
                "waiting_for_big_blind": False,
                "time_bank_seconds": 60,
                "auto_rebuy_to": 0,
                "remove_after_hand": False,
            }.items():
                if not hasattr(player, key):
                    setattr(player, key, value)

    # ------------------------------------------------------------------
    # Player and seat management
    # ------------------------------------------------------------------
    def _touch(self):
        self.revision += 1
        self.last_activity_at = time.time()

    def _player_by_id(self, player_id: str) -> Optional[Player]:
        return next((p for p in self.players if p.id == player_id), None)

    def add_player(self, name: str, chips: int = 1000, seat_index: int = -1) -> Player:
        with self._lock:
            if len(self.players) >= self.max_players * 3:
                raise ValueError("牌桌观察者人数已满")
            player = Player(str(uuid.uuid4()), name.strip(), chips, seat_index)
            self.players.append(player)
            if self.host_player_id is None:
                self.host_player_id = player.id
            self._touch()
            return player

    def sit_player(self, player_id: str, seat_index: int):
        with self._lock:
            if seat_index < 0 or seat_index >= self.max_players:
                raise ValueError(f"座位索引无效，必须在 0-{self.max_players - 1} 之间")
            if any(p.seat_index == seat_index and p.id != player_id for p in self.players):
                raise ValueError(f"座位 {seat_index + 1} 已被占用")
            player = self._player_by_id(player_id)
            if not player:
                raise ValueError("玩家不存在")
            if player.chips < self.min_buyin:
                raise ValueError(f"至少需要 {self.min_buyin} 筹码才能入座")
            player.seat_index = seat_index
            player.leave_after_hand = False
            player.remove_after_hand = False
            player.sitting_out = False
            player.waiting_for_big_blind = False
            self._touch()

    def stand_player(self, player_id: str):
        with self._lock:
            player = self._player_by_id(player_id)
            if not player:
                raise ValueError("玩家不存在")

            if player.id in self.hand_player_ids and self.stage in self.BETTING_STAGES:
                # Keep the immutable hand roster intact until settlement.
                player.leave_after_hand = True
                if not player.folded:
                    if self.get_current_player() is player:
                        self.process_action(player.id, self.ACTION_FOLD)
                    else:
                        player.fold()
                        self._touch()
                return

            player.seat_index = -1
            player.leave_after_hand = False
            self._touch()

    def leave_table(self, player_id: str):
        """Leave the room entirely, not merely stand up from a seat."""
        with self._lock:
            player = self._player_by_id(player_id)
            if not player:
                raise ValueError("玩家不在此牌桌")

            if player.id in self.hand_player_ids and self.stage in self.BETTING_STAGES:
                player.remove_after_hand = True
                self.stand_player(player.id)
            else:
                self.players = [p for p in self.players if p.id != player.id]

            if self.host_player_id == player.id:
                remaining = [p for p in self.players if p.id != player.id]
                self.host_player_id = remaining[0].id if remaining else None
            self._touch()

    def get_seated_players(self) -> List[Player]:
        return sorted(
            (p for p in self.players if p.seat_index >= 0),
            key=lambda p: p.seat_index,
        )

    def _eligible_players(self) -> List[Player]:
        return [
            p for p in self.get_seated_players()
            if p.chips > 0
            and not p.leave_after_hand
            and not p.sitting_out
            and not p.waiting_for_big_blind
        ]

    def _get_hand_players(self) -> List[Player]:
        by_id = {p.id: p for p in self.players}
        return [by_id[player_id] for player_id in self.hand_player_ids if player_id in by_id]

    def _dealer_index(self, players: Optional[List[Player]] = None) -> int:
        players = players or self._get_hand_players()
        if not players:
            return 0
        return next(
            (i for i, p in enumerate(players) if p.seat_index == self.dealer_position),
            0,
        )

    def _get_dealer_player_id(self) -> Optional[str]:
        players = self._get_hand_players() or self.get_seated_players()
        if not players:
            return None
        return players[self._dealer_index(players)].id

    def can_start_hand(self) -> bool:
        return len(self._eligible_players()) >= 2

    def can_player_start_hand(self, player_id: str) -> bool:
        """Allow the host, or an active player when the host is busted/away, to deal."""
        requester = self._player_by_id(player_id)
        if not requester:
            return False
        if player_id == self.host_player_id:
            return True

        host = self._player_by_id(self.host_player_id) if self.host_player_id else None
        host_unavailable = (
            host is None
            or host.remove_after_hand
            or host.seat_index < 0
            or host.chips <= 0
        )
        return host_unavailable and requester in self._eligible_players()

    def _apply_pending_departures(self):
        self.players = [p for p in self.players if not p.remove_after_hand]
        for player in self.players:
            if (
                player.leave_after_hand
                or (player.chips <= 0 and player.seat_index >= 0)
                or (
                    player.seat_index >= 0
                    and player.disconnected_at is not None
                    and not player.connected
                )
            ):
                player.seat_index = -1
                player.leave_after_hand = False

    def buy_in(self, player_id: str, amount: int) -> int:
        with self._lock:
            player = self._player_by_id(player_id)
            if not player:
                raise ValueError("玩家不在此牌桌")
            if amount <= 0:
                raise ValueError("买入金额必须大于 0")
            if player.id in self.hand_player_ids and self.stage in self.BETTING_STAGES:
                raise ValueError("牌局进行中不能追加买入，请在本局结束后操作")
            if player.seat_index < 0 and player.chips + amount < self.min_buyin:
                raise ValueError(f"入座最低买入为 {self.min_buyin}")
            player.chips += amount
            player.total_buyin += amount
            self._touch()
            return player.chips

    def set_auto_rebuy(self, player_id: str, target: int):
        with self._lock:
            player = self._player_by_id(player_id)
            if not player:
                raise ValueError("玩家不存在")
            target = int(target)
            if target and target < self.min_buyin:
                raise ValueError(f"自动补充目标不能低于 {self.min_buyin}")
            player.auto_rebuy_to = target
            self._touch()

    def set_sit_out(self, player_id: str, sitting_out: bool, wait_for_big_blind: bool = False):
        with self._lock:
            player = self._player_by_id(player_id)
            if not player or player.seat_index < 0:
                raise ValueError("玩家尚未入座")
            if sitting_out:
                player.sitting_out = True
                player.waiting_for_big_blind = False
                if player.id in self.hand_player_ids and self.stage in self.BETTING_STAGES and not player.folded:
                    if self.get_current_player() is player:
                        self.process_action(player.id, self.ACTION_FOLD)
                    else:
                        player.fold()
            else:
                player.sitting_out = False
                player.waiting_for_big_blind = bool(wait_for_big_blind)
            self._touch()

    def _apply_auto_rebuys(self):
        for player in self.get_seated_players():
            target = player.auto_rebuy_to
            if target >= self.min_buyin and player.chips < target:
                amount = target - player.chips
                player.chips += amount
                player.total_buyin += amount

    def _activate_waiting_big_blind(self):
        """Seat one waiting player when the button rotation makes them the BB."""
        candidates = [
            p for p in self.get_seated_players()
            if p.chips > 0 and not p.leave_after_hand and not p.sitting_out
        ]
        if len(candidates) < 2:
            return
        candidates.sort(key=lambda p: p.seat_index)
        next_dealer = (
            candidates[0] if self.dealer_position < 0 else
            next((p for p in candidates if p.seat_index > self.dealer_position), candidates[0])
        )
        dealer_idx = candidates.index(next_dealer)
        bb_idx = (dealer_idx + 1) % len(candidates) if len(candidates) == 2 else (dealer_idx + 2) % len(candidates)
        bb_player = candidates[bb_idx]
        if bb_player.waiting_for_big_blind:
            bb_player.waiting_for_big_blind = False

    # ------------------------------------------------------------------
    # Hand lifecycle
    # ------------------------------------------------------------------
    def start_new_hand(self):
        with self._lock:
            if self.paused:
                raise ValueError("牌桌已暂停，请由房主恢复")
            if self.stage not in {
                self.STAGE_WAITING,
                self.STAGE_SHOWDOWN,
                self.STAGE_COMPLETE,
            }:
                raise ValueError("当前牌局尚未结束，不能开始新局")

            self._apply_pending_departures()
            self._activate_waiting_big_blind()
            eligible = self._eligible_players()
            if len(eligible) < 2:
                self.stage = self.STAGE_WAITING
                self.turn_started_at = None
                self._touch()
                raise ValueError("至少需要 2 个有筹码的玩家才能开始游戏")

            eligible.sort(key=lambda p: p.seat_index)
            if self.hand_number == 0 or self.dealer_position < 0:
                dealer = eligible[0]
            else:
                dealer = next(
                    (p for p in eligible if p.seat_index > self.dealer_position),
                    eligible[0],
                )
            self.dealer_position = dealer.seat_index

            self.hand_number += 1
            self.hand_player_ids = [p.id for p in eligible]
            self.hand_start_stacks = {p.id: p.chips for p in eligible}
            self.pot_manager.reset()
            self.current_bet = 0
            self.min_raise = self.big_blind
            self.last_raise_amount = 0
            self.community_cards = []
            self.stage = self.STAGE_PREFLOP
            self.showdown_result = None
            self.current_hand_actions = []
            self.hand_finished_at = None
            self.players_acted_this_round.clear()
            self.raise_blocked_player_ids.clear()
            self.last_aggressor_index = -1

            for player in self.players:
                player.clear_hand()

            self.deck = Deck()
            self.deck.shuffle()
            hand_players = self._get_hand_players()
            dealer_idx = self._dealer_index(hand_players)
            if len(hand_players) == 2:
                deal_order = hand_players[dealer_idx:] + hand_players[:dealer_idx]
            else:
                first = (dealer_idx + 1) % len(hand_players)
                deal_order = hand_players[first:] + hand_players[:first]

            for _ in range(2):
                for player in deal_order:
                    player.receive_cards([self.deck.deal_one()])

            sb_idx, bb_idx = self._post_blinds()
            if len(hand_players) == 2:
                self.current_player_index = sb_idx
            else:
                self.current_player_index = (bb_idx + 1) % len(hand_players)
            self._skip_inactive_players()
            self._start_turn_timer()
            self._touch()

    def _post_blinds(self):
        players = self._get_hand_players()
        dealer_idx = self._dealer_index(players)
        if len(players) == 2:
            sb_idx = dealer_idx
            bb_idx = (dealer_idx + 1) % 2
        else:
            sb_idx = (dealer_idx + 1) % len(players)
            bb_idx = (dealer_idx + 2) % len(players)

        small_paid = players[sb_idx].bet(self.small_blind)
        self._capture_action_event("blind", players[sb_idx], small_paid, "下小盲")
        big_paid = players[bb_idx].bet(self.big_blind)
        self.current_bet = max(p.current_bet for p in players)
        self._capture_action_event("blind", players[bb_idx], big_paid, "下大盲")
        self.last_aggressor_index = bb_idx
        return sb_idx, bb_idx

    def _burn_and_deal(self, count: int):
        if not self.deck:
            raise RuntimeError("牌堆尚未初始化")
        self.deck.deal(1)
        self.community_cards.extend(self.deck.deal(count))

    def _deal_remaining_community_cards(self):
        if len(self.community_cards) == 0:
            self._burn_and_deal(3)
            self._capture_action_event("street", label="发出翻牌")
        if len(self.community_cards) == 3:
            self._burn_and_deal(1)
            self._capture_action_event("street", label="发出转牌")
        if len(self.community_cards) == 4:
            self._burn_and_deal(1)
            self._capture_action_event("street", label="发出河牌")

    def _capture_action_event(
        self,
        event_type: str,
        player: Optional[Player] = None,
        amount: int = 0,
        label: Optional[str] = None,
    ):
        players = self._get_hand_players()
        event = {
            "sequence": len(self.current_hand_actions),
            "timestamp": time.time(),
            "stage": self.stage,
            "type": event_type,
            "action": event_type,
            "label": label or event_type,
            "player_id": player.id if player else None,
            "player_name": player.name if player else None,
            "amount": int(amount or 0),
            "raise_to": player.current_bet if player and event_type in {"raise", "all_in"} else None,
            "pot": sum(p.total_bet for p in players),
            "current_bet": self.current_bet,
            "community_cards": [card.to_dict() for card in self.community_cards],
            "dealer_position": self.dealer_position,
            "players": [{
                "player_id": p.id,
                "player_name": p.name,
                "seat_index": p.seat_index,
                "chips": p.chips,
                "current_bet": p.current_bet,
                "folded": p.folded,
                "all_in": p.all_in,
            } for p in players],
        }
        self.current_hand_actions.append(event)

    # ------------------------------------------------------------------
    # Betting
    # ------------------------------------------------------------------
    def _start_turn_timer(self):
        self.turn_started_at = time.time() if self.stage in self.BETTING_STAGES else None
        self.turn_time_limit = self.base_turn_time_limit
        self.time_bank_active = False

    def _skip_inactive_players(self):
        players = self._get_hand_players()
        if not players:
            return
        self.current_player_index %= len(players)
        for _ in players:
            if players[self.current_player_index].can_act():
                return
            self.current_player_index = (self.current_player_index + 1) % len(players)

    def get_current_player(self) -> Optional[Player]:
        if self.stage not in self.BETTING_STAGES:
            return None
        players = self._get_hand_players()
        if not players:
            return None
        self.current_player_index %= len(players)
        player = players[self.current_player_index]
        return player if player.can_act() else None

    def _move_to_next_player(self):
        players = self._get_hand_players()
        if not players:
            return
        self.current_player_index = (self.current_player_index + 1) % len(players)
        self._skip_inactive_players()
        self._start_turn_timer()

    def get_available_actions(self, player: Optional[Player] = None) -> Dict:
        player = player or self.get_current_player()
        if not player or player is not self.get_current_player():
            return {}
        call_amount = max(0, self.current_bet - player.current_bet)
        max_total = player.current_bet + player.chips
        min_raise_to = self.current_bet + self.min_raise
        can_raise = (
            player.id not in self.raise_blocked_player_ids
            and max_total >= min_raise_to
        )
        return {
            "can_fold": True,
            "can_check": call_amount == 0,
            "can_call": call_amount > 0,
            "call_amount": min(call_amount, player.chips),
            "can_raise": can_raise,
            "min_raise_to": min_raise_to if can_raise else None,
            "max_raise_to": max_total,
            "can_all_in": player.chips > 0,
        }

    def process_action(self, player_id: str, action: str, amount: int = 0) -> Dict:
        with self._lock:
            if self.paused:
                return {"success": False, "error": "牌桌已暂停"}
            current = self.get_current_player()
            if not current or current.id != player_id:
                return {"success": False, "error": "不是该玩家的回合"}

            available = self.get_available_actions(current)
            old_acted = set(self.players_acted_this_round)

            if action == self.ACTION_FOLD:
                current.fold()
                result = {"action": "fold", "player": current.name}

            elif action == self.ACTION_CHECK:
                if not available["can_check"]:
                    return {"success": False, "error": "不能过牌，必须跟注或弃牌"}
                result = {"action": "check", "player": current.name}

            elif action == self.ACTION_CALL:
                if not available["can_call"]:
                    return {"success": False, "error": "当前无需跟注，可以选择过牌"}
                paid = current.bet(available["call_amount"])
                result = {"action": "call", "player": current.name, "amount": paid}

            elif action == self.ACTION_RAISE:
                if not available["can_raise"]:
                    return {"success": False, "error": "当前不能再次加注"}
                try:
                    amount = int(amount)
                except (TypeError, ValueError):
                    return {"success": False, "error": "加注金额无效"}
                if amount < available["min_raise_to"]:
                    return {
                        "success": False,
                        "error": f"至少加注到 {available['min_raise_to']}",
                    }
                if amount > available["max_raise_to"]:
                    return {
                        "success": False,
                        "error": f"最多只能加注到 {available['max_raise_to']}",
                    }
                old_bet = self.current_bet
                paid = current.bet(amount - current.current_bet)
                self.current_bet = current.current_bet
                raise_size = self.current_bet - old_bet
                self.last_raise_amount = raise_size
                self.min_raise = raise_size
                self.last_aggressor_index = self.current_player_index
                self.players_acted_this_round.clear()
                self.raise_blocked_player_ids.clear()
                result = {
                    "action": "raise",
                    "player": current.name,
                    "amount": paid,
                    "new_bet": self.current_bet,
                }

            elif action == self.ACTION_ALL_IN:
                old_bet = self.current_bet
                paid = current.bet(current.chips)
                if current.current_bet > old_bet:
                    raise_size = current.current_bet - old_bet
                    self.current_bet = current.current_bet
                    self.last_raise_amount = raise_size
                    self.last_aggressor_index = self.current_player_index
                    if raise_size >= self.min_raise:
                        self.min_raise = raise_size
                        self.players_acted_this_round.clear()
                        self.raise_blocked_player_ids.clear()
                    else:
                        # A short all-in requires matching but does not reopen raising.
                        self.raise_blocked_player_ids.update(old_acted)
                result = {"action": "all_in", "player": current.name, "amount": paid}

            else:
                return {"success": False, "error": f"未知的行动类型: {action}"}

            self.players_acted_this_round.add(current.id)
            self._capture_action_event(
                result["action"],
                current,
                result.get("amount", 0),
                {
                    "fold": "弃牌",
                    "check": "过牌",
                    "call": "跟注",
                    "raise": f"加注到 {result.get('new_bet', current.current_bet)}",
                    "all_in": "全下",
                }.get(result["action"]),
            )
            self._move_to_next_player()
            if self._is_betting_round_complete():
                self._complete_betting_round()
            self._touch()
            return {"success": True, **result}

    def _is_betting_round_complete(self) -> bool:
        players = self._get_hand_players()
        non_folded = [p for p in players if not p.folded]
        if len(non_folded) <= 1:
            return True
        active = [p for p in non_folded if p.can_act()]
        if not active:
            return True
        return all(
            p.id in self.players_acted_this_round and p.current_bet == self.current_bet
            for p in active
        )

    def _rebuild_pots(self):
        bets = [
            (p.id, p.name, p.total_bet, p.chips + p.total_bet)
            for p in self._get_hand_players()
            if p.total_bet > 0
        ]
        if bets:
            self.pot_manager.distribute_bets(bets)

    def _complete_betting_round(self):
        self._rebuild_pots()
        for player in self._get_hand_players():
            player.reset_current_bet()
        self.current_bet = 0
        self.players_acted_this_round.clear()
        self.raise_blocked_player_ids.clear()
        self.min_raise = self.big_blind

        contenders = [p for p in self._get_hand_players() if not p.folded]
        if len(contenders) <= 1:
            self.stage = self.STAGE_SHOWDOWN
            self._perform_showdown()
            return

        # If only one (or zero) player can act, further betting is impossible.
        if len([p for p in contenders if p.can_act()]) <= 1:
            self._deal_remaining_community_cards()
            self.stage = self.STAGE_SHOWDOWN
            self._perform_showdown()
            return

        self._advance_stage()

    def _advance_stage(self):
        if self.stage == self.STAGE_PREFLOP:
            self._burn_and_deal(3)
            self.stage = self.STAGE_FLOP
            self._capture_action_event("street", label="发出翻牌")
        elif self.stage == self.STAGE_FLOP:
            self._burn_and_deal(1)
            self.stage = self.STAGE_TURN
            self._capture_action_event("street", label="发出转牌")
        elif self.stage == self.STAGE_TURN:
            self._burn_and_deal(1)
            self.stage = self.STAGE_RIVER
            self._capture_action_event("street", label="发出河牌")
        elif self.stage == self.STAGE_RIVER:
            self.stage = self.STAGE_SHOWDOWN
            self._perform_showdown()
            return

        players = self._get_hand_players()
        self.current_player_index = (self._dealer_index(players) + 1) % len(players)
        self._skip_inactive_players()
        self._start_turn_timer()

    # ------------------------------------------------------------------
    # Settlement and automation
    # ------------------------------------------------------------------
    def _perform_showdown(self):
        self.turn_started_at = None
        active = [
            (i, p)
            for i, p in enumerate(self._get_hand_players())
            if not p.folded
        ]
        if not active:
            raise RuntimeError("牌局没有可结算玩家")

        if len(active) == 1:
            winner_index, winner = active[0]
            pot_results = []
            for pot in self.pot_manager.pots:
                if pot.amount <= 0 or not pot.is_eligible(winner.id):
                    continue
                winner.chips += pot.amount
                contribution = getattr(pot, "contributions", {}).get(winner.id, 0)
                pot_results.append({
                    "type": pot.type,
                    "amount": pot.amount,
                    "eligible_count": len(pot.eligible_player_ids),
                    "winners": [{
                        "player_index": winner_index,
                        "player_id": winner.id,
                        "player_name": winner.name,
                        "winnings": pot.amount,
                        "contribution": contribution,
                        "net_winnings": pot.amount - contribution,
                        "hand": None,
                        "reason": (
                            "未匹配下注返还"
                            if pot.type == "return"
                            else "其他玩家均已弃牌"
                        ),
                    }],
                })
            self.showdown_result = {"pots": pot_results}
        else:
            evaluated = {}
            for index, player in active:
                hand = HandEvaluator.evaluate_hand(player.hand, self.community_cards)
                evaluated[index] = {
                    "player_index": index,
                    "player": player,
                    "hand": hand,
                }

            pot_results = []
            for pot in self.pot_manager.pots:
                if pot.amount <= 0:
                    continue
                eligible = [
                    info
                    for info in evaluated.values()
                    if pot.is_eligible(info["player"].id)
                ]
                if not eligible:
                    continue
                winner_indices = HandEvaluator.find_winners(eligible)
                share, remainder = divmod(pot.amount, len(winner_indices))
                odd_chip_winner = (
                    self._find_closest_to_dealer(
                        [self._get_hand_players()[i].id for i in winner_indices]
                    )
                    if remainder else None
                )
                winners = []
                for winner_index in winner_indices:
                    player = self._get_hand_players()[winner_index]
                    winnings = share + (remainder if player.id == odd_chip_winner else 0)
                    player.chips += winnings
                    hand = evaluated[winner_index]["hand"]
                    contribution = getattr(pot, "contributions", {}).get(player.id, 0)
                    winners.append({
                        "player_index": winner_index,
                        "player_id": player.id,
                        "player_name": player.name,
                        "winnings": winnings,
                        "contribution": contribution,
                        "net_winnings": winnings - contribution,
                        "hand": {
                            "rank": hand["hand_rank"],
                            "description": hand["description"],
                            "best_five": [c.to_dict() for c in hand["best_five"]],
                        },
                    })
                pot_results.append({
                    "type": pot.type,
                    "amount": pot.amount,
                    "eligible_count": len(pot.eligible_player_ids),
                    "winners": winners,
                })
            self.showdown_result = {"pots": pot_results}

        self._capture_action_event("showdown", label="本手结算")
        self.pot_manager.reset()
        self.stage = self.STAGE_SHOWDOWN
        self.hand_finished_at = time.time()
        self._record_hand_history()

    def _record_hand_history(self):
        """Store a compact, immutable ledger entry for the completed hand."""
        players = self._get_hand_players()
        results = []
        for player in players:
            start_stack = self.hand_start_stacks.get(player.id, player.chips)
            results.append({
                "player_id": player.id,
                "player_name": player.name,
                "seat_index": player.seat_index,
                "start_stack": start_stack,
                "end_stack": player.chips,
                "net": player.chips - start_stack,
                "invested": player.total_bet,
                "folded": player.folded,
                "all_in": player.all_in,
                "hand": (
                    [card.to_dict() for card in player.hand]
                    if not player.folded else None
                ),
            })

        entry = {
            "hand_number": self.hand_number,
            "completed_at": self.hand_finished_at,
            "dealer_position": self.dealer_position,
            "community_cards": [card.to_dict() for card in self.community_cards],
            "pot": sum(player.total_bet for player in players),
            "results": results,
            "showdown_result": self.showdown_result,
            "actions": list(self.current_hand_actions),
        }
        self.hand_history.append(entry)
        self.hand_history = self.hand_history[-100:]

    def add_chat_message(
        self,
        player_id: str,
        text: str,
        now: Optional[float] = None,
    ) -> Dict:
        """Validate and append one table chat message."""
        with self._lock:
            player = self._player_by_id(player_id)
            if not player:
                raise ValueError("玩家不在此牌桌")
            clean_text = " ".join(str(text or "").strip().split())
            if not clean_text:
                raise ValueError("消息不能为空")
            if len(clean_text) > 300:
                raise ValueError("消息最多 300 个字符")

            now = now or time.time()
            recent = [
                timestamp
                for timestamp in self._chat_timestamps.get(player_id, [])
                if now - timestamp < 10
            ]
            if recent and now - recent[-1] < 0.75:
                raise ValueError("发送太快了，请稍后再试")
            if len(recent) >= 5:
                raise ValueError("消息过于频繁，请稍后再试")
            recent.append(now)
            self._chat_timestamps[player_id] = recent

            message = {
                "id": str(uuid.uuid4()),
                "player_id": player.id,
                "player_name": player.name,
                "seat_index": player.seat_index,
                "text": clean_text,
                "created_at": now,
            }
            self.chat_messages.append(message)
            self.chat_messages = self.chat_messages[-100:]
            return message

    def _find_closest_to_dealer(self, player_ids: List[str]) -> str:
        players = self._get_hand_players()
        if not players:
            return player_ids[0]
        winner_ids = set(player_ids)
        dealer_idx = self._dealer_index(players)
        for offset in range(1, len(players) + 1):
            player = players[(dealer_idx + offset) % len(players)]
            if player.id in winner_ids:
                return player.id
        return player_ids[0]

    def _require_host(self, player_id: str):
        if player_id != self.host_player_id:
            raise ValueError("只有房主可以执行此操作")

    def host_control(self, host_id: str, action: str, **params):
        with self._lock:
            self._require_host(host_id)
            if action == "pause":
                self.paused = True
            elif action == "resume":
                self.paused = False
                self._start_turn_timer()
            elif action == "lock":
                self.locked = True
            elif action == "unlock":
                self.locked = False
            elif action == "auto_next":
                self.auto_next_hand = bool(params.get("enabled", True))
            elif action == "start_next":
                self.start_new_hand()
            elif action == "adjust_chips":
                target = self._player_by_id(params.get("target_player_id"))
                if not target:
                    raise ValueError("目标玩家不存在")
                if target.id in self.hand_player_ids and self.stage in self.BETTING_STAGES:
                    raise ValueError("牌局进行中不能调整筹码")
                new_chips = int(params.get("chips", target.chips))
                if new_chips < 0:
                    raise ValueError("筹码不能小于 0")
                difference = new_chips - target.chips
                target.chips = new_chips
                target.total_buyin = max(0, target.total_buyin + difference)
            elif action == "kick":
                target = self._player_by_id(params.get("target_player_id"))
                if not target:
                    raise ValueError("目标玩家不存在")
                if target.id == self.host_player_id:
                    raise ValueError("房主不能踢出自己")
                self.stand_player(target.id)
                if target.id not in self.hand_player_ids or self.stage not in self.BETTING_STAGES:
                    self.players = [p for p in self.players if p.id != target.id]
            else:
                raise ValueError("未知的房主操作")
            self._touch()

    def check_automation(self, now: Optional[float] = None) -> Optional[str]:
        """Advance an expired turn or start the next hand. Called by the server."""
        with self._lock:
            if self.paused:
                return None
            now = now or time.time()
            current = self.get_current_player()
            if (
                current
                and self.turn_started_at
                and now >= self.turn_started_at + self.turn_time_limit
            ):
                if self.enable_time_bank and current.time_bank_seconds > 0 and not self.time_bank_active:
                    extra = min(self.time_bank_chunk, current.time_bank_seconds)
                    current.time_bank_seconds -= extra
                    self.turn_time_limit += extra
                    self.time_bank_active = True
                    self._capture_action_event(
                        "time_bank",
                        current,
                        extra,
                        f"启用 {extra} 秒思考时间",
                    )
                    self._touch()
                    return "time_bank_activated"
                action = (
                    self.ACTION_CHECK
                    if current.current_bet == self.current_bet
                    else self.ACTION_FOLD
                )
                self.process_action(current.id, action)
                return f"turn_timeout_{action}"

            if (
                self.stage == self.STAGE_SHOWDOWN
                and self.hand_finished_at
                and self.auto_next_hand
                and now >= self.hand_finished_at + self.next_hand_delay
            ):
                try:
                    self.start_new_hand()
                    return "hand_started_automatically"
                except ValueError:
                    self.stage = self.STAGE_WAITING
                    self.hand_player_ids = []
                    self.turn_started_at = None
                    self._touch()
                    return "waiting_for_players"
            return None

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------
    def get_state(self, viewer_player_id: Optional[str] = None) -> Dict:
        with self._lock:
            current = self.get_current_player()
            current_id = current.id if current else None
            dealer_id = self._get_dealer_player_id()
            hand_players = self._get_hand_players()
            sb_id = bb_id = None
            if len(hand_players) >= 2:
                dealer_idx = self._dealer_index(hand_players)
                if len(hand_players) == 2:
                    sb_idx, bb_idx = dealer_idx, (dealer_idx + 1) % 2
                else:
                    sb_idx = (dealer_idx + 1) % len(hand_players)
                    bb_idx = (dealer_idx + 2) % len(hand_players)
                sb_id, bb_id = hand_players[sb_idx].id, hand_players[bb_idx].id

            players_data = []
            for player in self.players:
                show_hand = (
                    self.stage in {self.STAGE_SHOWDOWN, self.STAGE_COMPLETE}
                    and not player.folded
                    and player.id in self.hand_player_ids
                ) or viewer_player_id == player.id
                data = player.to_dict(show_hand=show_hand)
                data.update({
                    "position": player.seat_index,
                    "is_dealer": player.id == dealer_id,
                    "is_current": player.id == current_id,
                    "is_small_blind": player.id == sb_id,
                    "is_big_blind": player.id == bb_id,
                    "is_host": player.id == self.host_player_id,
                })
                players_data.append(data)

            committed_pot = sum(p.total_bet for p in self._get_hand_players())
            settled_pot = 0
            if self.showdown_result:
                settled_pot = sum(p["amount"] for p in self.showdown_result["pots"])
            state = {
                "table_id": self.id,
                "revision": self.revision,
                "hand_number": self.hand_number,
                "stage": self.stage,
                "pots": self.pot_manager.to_dict_list(),
                "total_pot": committed_pot or settled_pot,
                "current_bet": self.current_bet,
                "min_raise": self.min_raise,
                "small_blind": self.small_blind,
                "big_blind": self.big_blind,
                "min_buyin": self.min_buyin,
                "max_buyin": self.max_buyin,
                "community_cards": [c.to_dict() for c in self.community_cards],
                "players": players_data,
                "current_player": current.to_dict() if current else None,
                "available_actions": self.get_available_actions(current),
                "dealer_position": self.dealer_position,
                "max_players": self.max_players,
                "can_start": self.can_start_hand(),
                "host_player_id": self.host_player_id,
                "paused": self.paused,
                "locked": self.locked,
                "auto_next_hand": self.auto_next_hand,
                "turn_started_at": self.turn_started_at,
                "turn_time_limit": self.turn_time_limit,
                "hand_finished_at": self.hand_finished_at,
                "next_hand_delay": self.next_hand_delay,
                "hand_history": self.hand_history[-20:],
                "chat_messages": self.chat_messages[-100:],
                "current_hand_actions": self.current_hand_actions,
            }
            if self.showdown_result:
                state["showdown_result"] = self.showdown_result
            return state

    def to_dict(self) -> Dict:
        return {
            "table_id": self.id,
            "player_count": len(self.get_seated_players()),
            "observer_count": len([p for p in self.players if p.seat_index < 0]),
            "max_players": self.max_players,
            "small_blind": self.small_blind,
            "big_blind": self.big_blind,
            "min_buyin": self.min_buyin,
            "max_buyin": self.max_buyin,
            "stage": self.stage,
            "hand_number": self.hand_number,
            "locked": self.locked,
            "paused": self.paused,
        }
