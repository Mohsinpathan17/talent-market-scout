"""Runtime configuration, read once from environment variables (.env supported)."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

# Adzuna country code -> currency. Used when the brief has to state a currency.
COUNTRY_CURRENCY = {
    "in": "INR", "gb": "GBP", "us": "USD", "au": "AUD",
    "ca": "CAD", "de": "EUR", "fr": "EUR", "sg": "SGD",
}


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    llm_model: str
    adzuna_app_id: str
    adzuna_app_key: str
    default_country: str
    target_postings: int
    max_fetch_retries: int = 2   # "broaden the search, at most twice"
    batch_size: int = 200        # analysis batch size from the spec
    results_per_page: int = 50


def load_settings() -> Settings:
    return Settings(
        llm_provider=os.getenv("LLM_PROVIDER", "openai").lower(),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        adzuna_app_id=os.getenv("ADZUNA_APP_ID", ""),
        adzuna_app_key=os.getenv("ADZUNA_APP_KEY", ""),
        default_country=os.getenv("DEFAULT_COUNTRY", "in").lower(),
        target_postings=int(os.getenv("TARGET_POSTINGS", "30")),
    )
