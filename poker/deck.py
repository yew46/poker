"""
扑克牌和牌堆模块
"""

import random
from typing import List, Optional


class Card:
    """
    表示一张扑克牌
    """
    # 花色：黑桃、红桃、方片、梅花
    SUITS = ['♠', '♥', '♦', '♣']
    SUITS_EN = ['spades', 'hearts', 'diamonds', 'clubs']

    # 牌面：A、2-10、J、Q、K
    RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']

    # 牌面对应的数值（用于比较大小，A 最大为 14）
    RANK_VALUES = {
        '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8,
        '9': 9, '10': 10, 'J': 11, 'Q': 12, 'K': 13, 'A': 14
    }

    def __init__(self, suit: str, rank: str):
        """
        初始化一张牌
        :param suit: 花色（如 '♠'）
        :param rank: 牌面（如 'A'）
        """
        self.suit = suit
        self.rank = rank
        self.value = self.RANK_VALUES[rank]

    def __str__(self):
        """返回牌的字符串表示，如 '♠A'"""
        return f"{self.suit}{self.rank}"

    def __repr__(self):
        return self.__str__()

    def to_dict(self):
        """转换为字典格式，便于 JSON 序列化"""
        suit_index = self.SUITS.index(self.suit)
        return {
            'suit': self.suit,
            'suit_en': self.SUITS_EN[suit_index],
            'rank': self.rank,
            'value': self.value,
            'display': str(self)
        }


class Deck:
    """
    表示一副扑克牌（52张）
    支持洗牌、发牌等操作
    """

    def __init__(self):
        """初始化一副完整的牌"""
        self.cards: List[Card] = []
        self.reset()

    def reset(self):
        """重置牌堆，生成完整的 52 张牌"""
        self.cards = []
        for suit in Card.SUITS:
            for rank in Card.RANKS:
                self.cards.append(Card(suit, rank))

    def shuffle(self):
        """洗牌"""
        random.shuffle(self.cards)

    def deal(self, count: int = 1) -> List[Card]:
        """
        发牌
        :param count: 发牌数量
        :return: 发出的牌列表
        """
        if count > len(self.cards):
            raise ValueError(f"牌堆中只剩 {len(self.cards)} 张牌，无法发 {count} 张")

        dealt_cards = []
        for _ in range(count):
            dealt_cards.append(self.cards.pop())
        return dealt_cards

    def deal_one(self) -> Optional[Card]:
        """
        发一张牌
        :return: 发出的牌，如果没牌了返回 None
        """
        if len(self.cards) == 0:
            return None
        return self.cards.pop()

    def remaining(self) -> int:
        """返回牌堆中剩余的牌数"""
        return len(self.cards)

    def __len__(self):
        """返回牌堆中剩余的牌数"""
        return len(self.cards)

    def __str__(self):
        return f"Deck({len(self.cards)} cards remaining)"
