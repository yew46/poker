"""
玩家模块
"""

from typing import List
from .deck import Card


class Player:
    """
    表示一个德州扑克玩家
    """

    def __init__(self, player_id: str, name: str, chips: int = 1000, seat_index: int = -1):
        """
        初始化玩家
        :param player_id: 玩家唯一 ID
        :param name: 玩家名字
        :param chips: 初始筹码，默认 1000（需求2：可以为0，观察者模式）
        :param seat_index: 座位索引 (0-8)，-1 表示未坐下
        """
        self.id = player_id
        self.name = name
        self.chips = chips  # 当前筹码
        self.seat_index = seat_index  # 座位索引
        self.hand: List[Card] = []  # 手牌（德州扑克是 2 张底牌）
        self.folded = False  # 是否已弃牌
        self.all_in = False  # 是否全下
        self.current_bet = 0  # 本轮已下注的筹码
        self.total_bet = 0  # 本局总共下注的筹码

        # 需求3：追踪买入与盈亏
        self.total_buyin = chips  # 累计买入金额（初始 = chips）
        self.total_cashed_out = 0  # 累计离桌带走的筹码
        self.connected = False  # 是否至少有一个实时连接
        self.disconnected_at = None
        self.leave_after_hand = False  # 牌局中离座时，结算后再真正站起
        self.remove_after_hand = False
        self.sitting_out = False
        self.waiting_for_big_blind = False
        self.time_bank_seconds = 60
        self.auto_rebuy_to = 0

    def receive_cards(self, cards: List[Card]):
        """
        接收发来的牌
        :param cards: 牌列表
        """
        self.hand.extend(cards)

    def clear_hand(self):
        """清空手牌（新局开始时）"""
        self.hand = []
        self.folded = False
        self.all_in = False
        self.current_bet = 0
        self.total_bet = 0

    def bet(self, amount: int) -> int:
        """
        下注
        :param amount: 下注金额
        :return: 实际下注金额
        """
        # 如果下注金额超过玩家筹码，则全下
        actual_amount = min(amount, self.chips)
        self.chips -= actual_amount
        self.current_bet += actual_amount
        self.total_bet += actual_amount

        # 如果筹码为 0，标记为全下
        if self.chips == 0:
            self.all_in = True

        return actual_amount

    def fold(self):
        """弃牌"""
        self.folded = True

    def reset_current_bet(self):
        """重置本轮下注（进入下一轮时调用）"""
        self.current_bet = 0

    def can_act(self) -> bool:
        """
        判断玩家是否可以行动
        :return: True 如果玩家可以行动
        """
        return not self.folded and not self.all_in

    def to_dict(self, show_hand: bool = False):
        """
        转换为字典格式，便于 JSON 序列化
        :param show_hand: 是否显示手牌（默认不显示，只有玩家自己能看到）
        :return: 玩家信息字典
        """
        # 需求3：计算盈亏 = 当前筹码 + 已离桌筹码 - 累计买入
        profit = self.chips + self.total_cashed_out - self.total_buyin

        data = {
            'id': self.id,
            'name': self.name,
            'chips': self.chips,
            'seat_index': self.seat_index,
            'current_bet': self.current_bet,
            'total_bet': self.total_bet,
            'folded': self.folded,
            'all_in': self.all_in,
            'can_act': self.can_act(),
            # 需求3：买入与盈亏信息
            'total_buyin': self.total_buyin,
            'profit': profit,
            'connected': self.connected,
            'disconnected_at': self.disconnected_at,
            'leave_after_hand': self.leave_after_hand,
            'remove_after_hand': self.remove_after_hand,
            'sitting_out': self.sitting_out,
            'waiting_for_big_blind': self.waiting_for_big_blind,
            'time_bank_seconds': self.time_bank_seconds,
            'auto_rebuy_to': self.auto_rebuy_to,
        }

        # 只在需要时显示手牌
        if show_hand:
            data['hand'] = [card.to_dict() for card in self.hand]
        else:
            data['hand_count'] = len(self.hand)

        return data

    def __str__(self):
        return f"Player({self.name}, chips={self.chips}, hand={self.hand})"

    def __repr__(self):
        return self.__str__()
