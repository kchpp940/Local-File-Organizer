from abc import ABC, abstractmethod
from app.task_context import TaskContext


class OrganizeStrategy(ABC):
    @abstractmethod
    def prepare(self, context: TaskContext) -> None:
        pass

    @abstractmethod
    def generate_operations(self, context: TaskContext) -> None:
        pass
