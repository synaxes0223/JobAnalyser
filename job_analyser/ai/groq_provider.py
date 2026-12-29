from __future__ import annotations

import json
import logging

from openai import OpenAI

from job_analyser.ai.base import LLMProvider
from job_analyser.models import SkillsResult, WeightedSkill

logger = logging.getLogger(__name__)

_MAX_DESC_CHARS = 4000
_MAX_RETRIES = 5
_WEIGHT_BATCH_SIZE = 150  # skills per LLM call; keeps requests under Groq's 12k-token limit

_EXTRACT_PROMPT = """\
Given this job title and description, return a JSON object with keys:
- hard_skills: list of strings (technical skills, e.g. Python, PyTorch)
- soft_skills: list of strings (e.g. Stakeholder Management)
- seniority_level: exactly one of: Junior, Mid, Senior, Lead

Job Title: {title}
Job Description: {description}"""

_WEIGHT_PROMPT = """\
Given this table of skills with frequency and average salary data, assign a market_weight \
integer from 1 to 10 to each skill. A weight of 10 means the skill appears most often in \
senior or high-salary roles. Return a JSON object with key "skills" containing an array \
where each element has skill_name and market_weight.

Skills data:
{skills_json}"""


class GroqProvider(LLMProvider):
    def __init__(self, api_key: str, model: str = "llama-3.3-70b-versatile") -> None:
        if not api_key:
            raise ValueError("A Groq API key is required")
        self._model = model
        # The SDK retries rate-limit errors with backoff and honours Retry-After.
        self._client = OpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
            max_retries=_MAX_RETRIES,
        )

    def _call(self, messages: list[dict]) -> str:
        resp = self._client.chat.completions.create(
            model=self._model,
            response_format={"type": "json_object"},
            messages=messages,
        )
        return resp.choices[0].message.content

    def extract_skills(self, title: str, description: str) -> SkillsResult:
        if len(description) > _MAX_DESC_CHARS:
            logger.debug("Truncating description for %s from %d to %d chars", title, len(description), _MAX_DESC_CHARS)
            description = description[:_MAX_DESC_CHARS]
        content = self._call([{
            "role": "user",
            "content": _EXTRACT_PROMPT.format(title=title, description=description),
        }])
        data = json.loads(content)
        return SkillsResult(
            hard_skills=data.get("hard_skills", []),
            soft_skills=data.get("soft_skills", []),
            seniority_level=data.get("seniority_level", "Mid"),
        )

    def assign_market_weights(self, aggregated: list[dict]) -> list[WeightedSkill]:
        weight_map: dict[str, int] = {}
        chunks = [aggregated[i:i + _WEIGHT_BATCH_SIZE] for i in range(0, len(aggregated), _WEIGHT_BATCH_SIZE)]
        for i, chunk in enumerate(chunks):
            if len(chunks) > 1:
                logger.info("Weighting skills batch %d/%d (%d skills)", i + 1, len(chunks), len(chunk))
            content = self._call([{
                "role": "user",
                "content": _WEIGHT_PROMPT.format(skills_json=json.dumps(chunk)),
            }])
            raw = json.loads(content)
            for item in raw.get("skills", []):
                weight_map[item["skill_name"]] = item["market_weight"]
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
