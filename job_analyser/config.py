import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    llm_provider: str
    anthropic_api_key: str
    openai_api_key: str
    groq_api_key: str
    apps_script_url: str


def load_config() -> Config:
    return Config(
        llm_provider=os.getenv("LLM_PROVIDER", "anthropic"),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        groq_api_key=os.getenv("GROQ_API_KEY", ""),
        apps_script_url=os.getenv("APPS_SCRIPT_URL", ""),
    )
