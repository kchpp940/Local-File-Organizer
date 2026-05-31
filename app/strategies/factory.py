from app.strategies.base import OrganizeStrategy
from app.strategies.content_strategy import ContentStrategy
from app.strategies.date_strategy import DateStrategy
from app.strategies.type_strategy import TypeStrategy


class StrategyFactory:
    @staticmethod
    def get_strategy(mode: str) -> OrganizeStrategy:
        if mode == 'content':
            return ContentStrategy()
        elif mode == 'date':
            return DateStrategy()
        elif mode == 'type':
            return TypeStrategy()
        else:
            raise ValueError(f"Unknown mode: {mode}")
