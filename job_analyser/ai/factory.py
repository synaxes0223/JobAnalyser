from job_analyser.ai.base import LLMProvider
from job_analyser.ai.anthropic_provider import AnthropicProvider
from job_analyser.ai.openai_provider import OpenAIProvider
from job_analyser.config import Config


def create_provider(config: Config) -> LLMProvider:
    if config.llm_provider == "openai":
        return OpenAIProvider(api_key=config.openai_api_key)
    if config.llm_provider == "groq":
        from job_analyser.ai.groq_provider import GroqProvider
        return GroqProvider(api_key=config.groq_api_key)
    return AnthropicProvider(api_key=config.anthropic_api_key)
