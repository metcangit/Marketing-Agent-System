from abc import ABC, abstractmethod
from typing import Literal


class BaseAgent(ABC):
    name: str
    trigger_type: Literal["cron", "webhook"]

    @abstractmethod
    async def run(self, payload: dict) -> dict:
        ...
