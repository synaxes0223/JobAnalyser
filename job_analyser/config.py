import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    llm_provider: str
    anthropic_api_key: str
    openai_api_key: str
    google_sheets_id: str
    google_credentials_path: str


def load_config() -> Config:
    return Config(
        llm_provider=os.getenv("LLM_PROVIDER", "anthropic"),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        google_sheets_id=os.getenv("GOOGLE_SHEETS_ID", ""),
        google_credentials_path=os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json"),
    )
