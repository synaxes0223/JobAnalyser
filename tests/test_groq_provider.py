import json
from unittest.mock import MagicMock, patch

import pytest

from job_analyser.ai.groq_provider import GroqProvider


def _response(payload):
    resp = MagicMock()
    resp.choices[0].message.content = json.dumps(payload)
    return resp


def test_requires_api_key():
    with pytest.raises(ValueError):
        GroqProvider(api_key="")


def test_client_retries_with_the_same_key():
    with patch("job_analyser.ai.groq_provider.OpenAI") as openai:
        GroqProvider(api_key="test-key")
    openai.assert_called_once()
    assert openai.call_args.kwargs["api_key"] == "test-key"
    assert openai.call_args.kwargs["max_retries"] > 0


def test_extract_skills_parses_json_and_truncates_long_descriptions():
    with patch("job_analyser.ai.groq_provider.OpenAI") as openai:
        create = openai.return_value.chat.completions.create
        create.return_value = _response(
            {"hard_skills": ["Python"], "soft_skills": ["Teamwork"], "seniority_level": "Mid"}
        )
        result = GroqProvider(api_key="test-key").extract_skills("AI Engineer", "x" * 10_000)
    assert result.hard_skills == ["Python"]
    assert result.seniority_level == "Mid"
    assert len(create.call_args.kwargs["messages"][0]["content"]) < 5_000
