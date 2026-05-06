import json
import anthropic
from job_analyser.ai.base import LLMProvider
from job_analyser.models import SkillsResult, WeightedSkill

_EXTRACT_SYSTEM = "You are a JSON-only responder. Return only valid JSON with no explanation."

_EXTRACT_PROMPT = """\
Given this job title and description, return a JSON object with keys:
- hard_skills: list of strings (technical skills, e.g. Python, PyTorch)
- soft_skills: list of strings (e.g. Stakeholder Management)
- seniority_level: exactly one of: Junior, Mid, Senior, Lead

Job Title: {title}
Job Description: {description}"""

_WEIGHT_SYSTEM = "You are a JSON-only responder. Return only valid JSON with no explanation."

_WEIGHT_PROMPT = """\
Given this table of skills with frequency and average salary data, assign a market_weight \
integer from 1 to 10 to each skill. A weight of 10 means the skill appears most often in \
senior or high-salary roles. Return a JSON array where each object has skill_name and market_weight.

Skills data:
{skills_json}"""


class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "claude-3-5-sonnet-20241022") -> None:
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def extract_skills(self, title: str, description: str) -> SkillsResult:
        msg = self._client.messages.create(
            model=self._model,
            max_tokens=1024,
            system=_EXTRACT_SYSTEM,
            messages=[
                {
                    "role": "user",
                    "content": _EXTRACT_PROMPT.format(title=title, description=description),
                }
            ],
        )
        data = json.loads(msg.content[0].text)
        return SkillsResult(
            hard_skills=data.get("hard_skills", []),
            soft_skills=data.get("soft_skills", []),
            seniority_level=data.get("seniority_level", "Mid"),
        )

    def assign_market_weights(self, aggregated: list[dict]) -> list[WeightedSkill]:
        skills_json = json.dumps(aggregated, indent=2)
        msg = self._client.messages.create(
            model=self._model,
            max_tokens=2048,
            system=_WEIGHT_SYSTEM,
            messages=[
                {
                    "role": "user",
                    "content": _WEIGHT_PROMPT.format(skills_json=skills_json),
                }
            ],
        )
        items = json.loads(msg.content[0].text)
        weight_map = {item["skill_name"]: item["market_weight"] for item in items}
        return [
            WeightedSkill(
                skill_name=row["skill_name"],
                skill_type=row["skill_type"],
                frequency=row["frequency"],
                avg_salary=row["avg_salary"],
                market_weight=weight_map.get(row["skill_name"], 5),
                priority_score=float(row["frequency"] * weight_map.get(row["skill_name"], 5)),
            )
            for row in aggregated
        ]
