from pathlib import Path
from unittest.mock import MagicMock, patch
from job_analyser.ai.openai_provider import OpenAIProvider
from job_analyser.models import SkillsResult

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def _make_completion(text: str):
    completion = MagicMock()
    completion.choices = [MagicMock(message=MagicMock(content=text))]
    return completion


def test_extract_skills_parses_response():
    raw = (FIXTURE_DIR / "llm_skills_response.json").read_text()
    with patch("job_analyser.ai.openai_provider.OpenAI") as MockClient:
        MockClient.return_value.chat.completions.create.return_value = _make_completion(raw)
        provider = OpenAIProvider(api_key="test")
        result = provider.extract_skills("AI Engineer", "Build LLM systems")

    assert isinstance(result, SkillsResult)
    assert "Python" in result.hard_skills
    assert result.seniority_level == "Senior"
