"""
德州扑克牌型判定算法
支持识别和比较 9 种牌型
"""

from typing import List, Dict, Tuple, Optional
from collections import Counter
from itertools import combinations
from .deck import Card


class HandEvaluator:
    """
    牌型判定器
    用于评估德州扑克手牌并比较大小
    """

    # 牌型等级（数字越大越好）
    HIGH_CARD = 1
    ONE_PAIR = 2
    TWO_PAIR = 3
    THREE_OF_A_KIND = 4
    STRAIGHT = 5
    FLUSH = 6
    FULL_HOUSE = 7
    FOUR_OF_A_KIND = 8
    STRAIGHT_FLUSH = 9
    ROYAL_FLUSH = 10

    # 牌型名称映射
    RANK_NAMES = {
        HIGH_CARD: "High Card",
        ONE_PAIR: "One Pair",
        TWO_PAIR: "Two Pair",
        THREE_OF_A_KIND: "Three of a Kind",
        STRAIGHT: "Straight",
        FLUSH: "Flush",
        FULL_HOUSE: "Full House",
        FOUR_OF_A_KIND: "Four of a Kind",
        STRAIGHT_FLUSH: "Straight Flush",
        ROYAL_FLUSH: "Royal Flush"
    }

    # 牌面名称映射（用于描述）
    RANK_NAME_MAP = {
        '2': 'Deuces', '3': 'Threes', '4': 'Fours', '5': 'Fives',
        '6': 'Sixes', '7': 'Sevens', '8': 'Eights', '9': 'Nines',
        '10': 'Tens', 'J': 'Jacks', 'Q': 'Queens', 'K': 'Kings', 'A': 'Aces'
    }

    RANK_NAME_SINGLE = {
        '2': 'Two', '3': 'Three', '4': 'Four', '5': 'Five',
        '6': 'Six', '7': 'Seven', '8': 'Eight', '9': 'Nine',
        '10': 'Ten', 'J': 'Jack', 'Q': 'Queen', 'K': 'King', 'A': 'Ace'
    }

    @staticmethod
    def evaluate_hand(hole_cards: List[Card], community_cards: List[Card]) -> Dict:
        """
        评估手牌
        :param hole_cards: 底牌（2张）
        :param community_cards: 公共牌（最多5张）
        :return: 牌型信息字典
        """
        # 合并所有牌
        all_cards = hole_cards + community_cards

        if len(all_cards) < 5:
            raise ValueError(f"需要至少5张牌才能判定，当前只有{len(all_cards)}张")

        # 找出所有可能的5张牌组合，评估每个组合
        best_hand = None
        best_strength = 0

        for five_cards in combinations(all_cards, 5):
            hand_result = HandEvaluator._evaluate_five_cards(list(five_cards))

            # 比较强度（先比较牌型等级，再比较具体大小）
            if hand_result['strength'] > best_strength:
                best_strength = hand_result['strength']
                best_hand = hand_result

        return best_hand

    @staticmethod
    def _evaluate_five_cards(cards: List[Card]) -> Dict:
        """
        评估5张牌的牌型
        :param cards: 正好5张牌
        :return: 牌型信息
        """
        if len(cards) != 5:
            raise ValueError("必须是5张牌")

        # 按牌面大小排序（从大到小）
        sorted_cards = sorted(cards, key=lambda c: c.value, reverse=True)

        # 检查是否同花
        is_flush = HandEvaluator._is_flush(sorted_cards)
        # 检查是否顺子
        is_straight, straight_high = HandEvaluator._is_straight(sorted_cards)
        # 统计每种牌面出现的次数
        rank_counts = HandEvaluator._count_ranks(sorted_cards)

        # 判定牌型
        if is_straight and is_flush:
            # 同花顺
            if straight_high == 14:  # A 高的同花顺
                return HandEvaluator._make_result(
                    HandEvaluator.ROYAL_FLUSH,
                    sorted_cards,
                    [14],  # 强度比较值
                    "Royal Flush"
                )
            else:
                return HandEvaluator._make_result(
                    HandEvaluator.STRAIGHT_FLUSH,
                    sorted_cards,
                    [straight_high],
                    f"{HandEvaluator.RANK_NAME_SINGLE[sorted_cards[0].rank]}-high Straight Flush"
                )

        elif rank_counts[0][1] == 4:
            # 四条
            four_rank = rank_counts[0][0]
            kicker = rank_counts[1][0]
            return HandEvaluator._make_result(
                HandEvaluator.FOUR_OF_A_KIND,
                sorted_cards,
                [four_rank, kicker],
                f"Four {HandEvaluator.RANK_NAME_MAP[Card.RANKS[four_rank - 2]]}"
            )

        elif rank_counts[0][1] == 3 and rank_counts[1][1] == 2:
            # 葫芦
            three_rank = rank_counts[0][0]
            pair_rank = rank_counts[1][0]
            return HandEvaluator._make_result(
                HandEvaluator.FULL_HOUSE,
                sorted_cards,
                [three_rank, pair_rank],
                f"{HandEvaluator.RANK_NAME_MAP[Card.RANKS[three_rank - 2]]} full of {HandEvaluator.RANK_NAME_MAP[Card.RANKS[pair_rank - 2]]}"
            )

        elif is_flush:
            # 同花
            values = [c.value for c in sorted_cards]
            return HandEvaluator._make_result(
                HandEvaluator.FLUSH,
                sorted_cards,
                values,
                f"{HandEvaluator.RANK_NAME_SINGLE[sorted_cards[0].rank]}-high Flush"
            )

        elif is_straight:
            # 顺子
            return HandEvaluator._make_result(
                HandEvaluator.STRAIGHT,
                sorted_cards,
                [straight_high],
                f"{HandEvaluator.RANK_NAME_SINGLE[sorted_cards[0].rank]}-high Straight"
            )

        elif rank_counts[0][1] == 3:
            # 三条
            three_rank = rank_counts[0][0]
            kickers = [rank_counts[1][0], rank_counts[2][0]]
            return HandEvaluator._make_result(
                HandEvaluator.THREE_OF_A_KIND,
                sorted_cards,
                [three_rank] + kickers,
                f"Three {HandEvaluator.RANK_NAME_MAP[Card.RANKS[three_rank - 2]]}"
            )

        elif rank_counts[0][1] == 2 and rank_counts[1][1] == 2:
            # 两对
            high_pair = max(rank_counts[0][0], rank_counts[1][0])
            low_pair = min(rank_counts[0][0], rank_counts[1][0])
            kicker = rank_counts[2][0]
            return HandEvaluator._make_result(
                HandEvaluator.TWO_PAIR,
                sorted_cards,
                [high_pair, low_pair, kicker],
                f"{HandEvaluator.RANK_NAME_MAP[Card.RANKS[high_pair - 2]]} and {HandEvaluator.RANK_NAME_MAP[Card.RANKS[low_pair - 2]]}"
            )

        elif rank_counts[0][1] == 2:
            # 一对
            pair_rank = rank_counts[0][0]
            kickers = [rank_counts[1][0], rank_counts[2][0], rank_counts[3][0]]
            return HandEvaluator._make_result(
                HandEvaluator.ONE_PAIR,
                sorted_cards,
                [pair_rank] + kickers,
                f"Pair of {HandEvaluator.RANK_NAME_MAP[Card.RANKS[pair_rank - 2]]}"
            )

        else:
            # 高牌
            values = [c.value for c in sorted_cards]
            return HandEvaluator._make_result(
                HandEvaluator.HIGH_CARD,
                sorted_cards,
                values,
                f"{HandEvaluator.RANK_NAME_SINGLE[sorted_cards[0].rank]}-high"
            )

    @staticmethod
    def _is_flush(cards: List[Card]) -> bool:
        """检查是否同花"""
        suits = [c.suit for c in cards]
        return len(set(suits)) == 1

    @staticmethod
    def _is_straight(cards: List[Card]) -> Tuple[bool, int]:
        """
        检查是否顺子
        :return: (是否顺子, 顺子最高牌)
        """
        values = sorted([c.value for c in cards], reverse=True)

        # 必须有 5 个不同的值才可能是顺子
        if len(set(values)) != 5:
            return False, 0

        # 普通顺子检查
        if values[0] - values[4] == 4:
            return True, values[0]

        # A-2-3-4-5 特殊顺子（A 作为 1）
        if values == [14, 5, 4, 3, 2]:
            return True, 5  # 这种情况下 5 是最高牌

        return False, 0

    @staticmethod
    def _count_ranks(cards: List[Card]) -> List[Tuple[int, int]]:
        """
        统计每种牌面出现的次数
        :return: [(牌面值, 出现次数), ...] 按出现次数和牌面值降序排列
        """
        rank_counter = Counter([c.value for c in cards])
        # 按出现次数降序，次数相同按牌面值降序
        return sorted(rank_counter.items(), key=lambda x: (x[1], x[0]), reverse=True)

    @staticmethod
    def _make_result(hand_rank: int, cards: List[Card],
                     comparison_values: List[int], description: str) -> Dict:
        """
        构造牌型结果
        :param hand_rank: 牌型等级
        :param cards: 5张牌
        :param comparison_values: 用于比较的值列表
        :param description: 牌型描述
        :return: 牌型信息字典
        """
        # 计算总强度：牌型等级 * 10^10 + 比较值
        # 这样可以确保更高等级的牌型总是更强
        strength = hand_rank * (10 ** 10)

        # 将比较值编码到强度中
        for i, value in enumerate(comparison_values):
            strength += value * (15 ** (len(comparison_values) - i - 1))

        return {
            'hand_rank': HandEvaluator.RANK_NAMES[hand_rank],
            'hand_rank_value': hand_rank,
            'strength': strength,
            'best_five': cards,
            'description': description,
            'comparison_values': comparison_values
        }

    @staticmethod
    def compare(hand1: Dict, hand2: Dict) -> int:
        """
        比较两手牌的大小
        :param hand1: 第一手牌的评估结果
        :param hand2: 第二手牌的评估结果
        :return: 1 表示 hand1 更大，-1 表示 hand2 更大，0 表示平局
        """
        if hand1['strength'] > hand2['strength']:
            return 1
        elif hand1['strength'] < hand2['strength']:
            return -1
        else:
            return 0

    @staticmethod
    def find_winners(player_hands: List[Dict]) -> List[int]:
        """
        找出赢家
        :param player_hands: 玩家手牌评估结果列表，每个元素包含 'player_index' 和 'hand' 字段
        :return: 赢家的索引列表（可能有多个赢家平分底池）
        """
        if not player_hands:
            return []

        # 找出最强的手牌
        max_strength = max(ph['hand']['strength'] for ph in player_hands)

        # 找出所有最强手牌的玩家索引
        winners = [
            ph['player_index']
            for ph in player_hands
            if ph['hand']['strength'] == max_strength
        ]

        return winners
