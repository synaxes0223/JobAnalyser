import hashlib
import re
import pandas as pd

_STRIP_SUFFIXES = re.compile(
    r"\b(pte\.?\s*ltd\.?|sdn\.?\s*bhd\.?|inc\.?|corp\.?|llc\.?|co\.?)\b",
    re.IGNORECASE,
)
_NON_ALPHA = re.compile(r"[^a-z0-9\s]")


def normalize(text: str) -> str:
    text = text.lower()
    text = _STRIP_SUFFIXES.sub("", text)
    text = _NON_ALPHA.sub("", text)
    return text.strip()


def make_job_id(title: str, company: str) -> str:
    key = normalize(title) + normalize(company)
    return hashlib.sha256(key.encode()).hexdigest()


def is_duplicate(title: str, company: str, existing_df: pd.DataFrame) -> bool:
    if existing_df.empty or "job_id" not in existing_df.columns:
        return False
    job_id = make_job_id(title, company)
    return job_id in existing_df["job_id"].values
