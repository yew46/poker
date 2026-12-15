"""
底池模块
支持主池和边池的管理
"""

from typing import Dict, List, Set


class Pot:
    """
    表示一个底池（主池或边池）
    """

    def __init__(self, pot_type: str = 'main'):
        """
        初始化底池
        :param pot_type: 池类型 ('main' 或 'side')
        """
        self.type = pot_type  # 'main' 或 'side'
        self.amount = 0  # 池中的总筹码
        self.eligible_player_ids: Set[str] = set()  # 有资格竞争此池的玩家 ID 集合
        self.cap_per_player = 0  # 每个玩家在此池中的上限（用于边池计算）
        self.contributions: Dict[str, int] = {}

    def __setstate__(self, state):
        self.__dict__.update(state)
        if not hasattr(self, "contributions"):
            self.contributions = {}

    def add_chips(self, amount: int):
        """
        向池中添加筹码
        :param amount: 筹码数量
        """
        self.amount += amount

    def add_eligible_player(self, player_id: str):
        """
        添加有资格竞争此池的玩家
        :param player_id: 玩家 ID
        """
        self.eligible_player_ids.add(player_id)

    def add_contribution(self, player_id: str, amount: int):
        """Record how much of this pot came from one player."""
        self.contributions[player_id] = self.contributions.get(player_id, 0) + amount

    def is_eligible(self, player_id: str) -> bool:
        """
        检查玩家是否有资格竞争此池
        :param player_id: 玩家 ID
        :return: True 如果玩家有资格
        """
        return player_id in self.eligible_player_ids

    def to_dict(self):
        """转换为字典格式"""
        return {
            'type': self.type,
            'amount': self.amount,
            'eligible_count': len(self.eligible_player_ids),
            'eligible_player_ids': list(self.eligible_player_ids),
            'contributions': dict(self.contributions),
        }

    def __str__(self):
        return f"Pot({self.type}, amount={self.amount}, eligible={len(self.eligible_player_ids)})"

    def __repr__(self):
        return self.__str__()


class PotManager:
    """
    底池管理器
    负责管理主池和所有边池
    """

    def __init__(self):
        """初始化底池管理器"""
        self.pots: List[Pot] = []  # 所有底池列表（第一个是主池，后面是边池）
        self.main_pot = Pot('main')
        self.pots.append(self.main_pot)

    def reset(self):
        """重置所有底池"""
        self.pots = []
        self.main_pot = Pot('main')
        self.pots.append(self.main_pot)

    def get_total_pot(self) -> int:
        """
        获取所有底池的总金额
        :return: 总金额
        """
        return sum(pot.amount for pot in self.pots)

    def create_side_pot(self, pot_type: str = 'side') -> Pot:
        """
        创建新的边池
        :return: 新创建的边池
        """
        side_pot = Pot(pot_type)
        self.pots.append(side_pot)
        return side_pot

    def distribute_bets(self, player_bets: List[tuple]):
        """
        将玩家下注分配到各个底池
        这是边池逻辑的核心函数

        :param player_bets: 玩家下注列表 [(player_id, player_name, bet_amount, total_chips), ...]
                           其中 bet_amount 是本轮已下注金额，total_chips 是玩家总筹码
        """
        if not player_bets:
            return

        positive_bets = [bet for bet in player_bets if bet[2] > 0]
        self.reset()
        if not positive_bets:
            return

        # Build one pot for every unique contribution threshold. Grouping by
        # threshold is essential: with bets [500, 500, 1000], iterating over
        # individual players used to merge the deep player's unmatched 500
        # into the main pot and made it winnable by the short stacks.
        levels = sorted({bet_amount for _, _, bet_amount, _ in positive_bets})
        previous_level = 0

        for level_index, level in enumerate(levels):
            contributors = [
                (player_id, bet_amount)
                for player_id, _, bet_amount, _ in positive_bets
                if bet_amount >= level
            ]
            increment = level - previous_level
            if increment <= 0 or not contributors:
                continue

            pot_type = 'main' if level_index == 0 else (
                'return' if len(contributors) == 1 else 'side'
            )
            current_pot = self.main_pot if level_index == 0 else self.create_side_pot(pot_type)
            current_pot.cap_per_player = level

            for player_id, _ in contributors:
                current_pot.add_chips(increment)
                current_pot.add_contribution(player_id, increment)
                current_pot.add_eligible_player(player_id)

            previous_level = level

    def to_dict_list(self):
        """
        转换为字典列表
        :return: 底池信息列表
        """
        return [pot.to_dict() for pot in self.pots]

    def __str__(self):
        return f"PotManager(pots={len(self.pots)}, total={self.get_total_pot()})"
