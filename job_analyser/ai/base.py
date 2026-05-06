from abc import ABC, abstractmethod
from job_analyser.models import SkillsResult, WeightedSkill


class LLMProvider(ABC):
    @abstractmethod
    def extract_skills(self, title: str, description: str) -> SkillsResult:
        ...

    @abstractmethod
    def assign_market_weights(self, aggregated: list[dict]) -> list[WeightedSkill]:
        ...
