import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from job_analyser.ai.anthropic_provider import AnthropicProvider
from job_analyser.models import SkillsResult, WeightedSkill

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def _make_message(text: str):
    msg = MagicMock()
    msg.content = [MagicMock(text=text)]
    return msg


def test_extract_skills_parses_response():
    raw = (FIXTURE_DIR / "llm_skills_response.json").read_text()
    with patch("job_analyser.ai.anthropic_provider.anthropic.Anthropic") as MockClient:
        MockClient.return_value.messages.create.return_value = _make_message(raw)
        provider = AnthropicProvider(api_key="test")
        result = provider.extract_skills("AI Engineer", "Build LLM systems")

    assert isinstance(result, SkillsResult)
    assert "Python" in result.hard_skills
    assert result.seniority_level == "Senior"


def test_assign_market_weights_returns_weighted_skills():
    raw = (FIXTURE_DIR / "llm_weights_response.json").read_text()
    aggregated = [
        {"skill_name": "Python", "skill_type": "hard", "frequency": 10, "avg_salary": "SGD 8,000"},
        {"skill_name": "PyTorch", "skill_type": "hard", "frequency": 5, "avg_salary": "N/A"},
    ]
    with patch("job_analyser.ai.anthropic_provider.anthropic.Anthropic") as MockClient:
        MockClient.return_value.messages.create.return_value = _make_message(raw)
        provider = AnthropicProvider(api_key="test")
        result = provider.assign_market_weights(aggregated)

    assert len(result) == 2
    python_skill = next(s for s in result if s.skill_name == "Python")
    assert python_skill.market_weight == 9
    assert python_skill.priority_score == 90.0
