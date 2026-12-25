from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent

DOCUMENT_CATALOG = {
    "sample_1.pdf": {
        "category": "fixed_deposits_wealth",
        "label": "Fixed Deposits & Wealth Products",
    },
    "sample_2.pdf": {
        "category": "payments_upi",
        "label": "Payments, UPI & Refund Settlement",
    },
    "sample_3.pdf": {
        "category": "credit_cards",
        "label": "Credit Cards",
    },
    "sample_4.pdf": {
        "category": "savings_banking",
        "label": "Savings Accounts & Banking Operations",
    },
    "sample_5.pdf": {
        "category": "personal_loans",
        "label": "Personal Loans",
    },
    "sample_6.pdf": {
        "category": "kyc_security",
        "label": "KYC, Compliance & Security",
    },
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_model: str = "gemini-helium"
    gemini_embedding_model: str = "gemini-embedding-001"
    embedding_dimension: int = 768

    vector_db_path: str = "./vector_store"
    data_dir: str = "./data"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    chunk_size: int = 750
    chunk_overlap: int = 120
    top_k: int = 5
    dense_candidates: int = 10
    bm25_candidates: int = 10
    min_relevance_score: float = 0.35
    rrf_k: int = 60

    cache_ttl_seconds: int = 600
    cache_max_size: int = 128
    log_level: str = "INFO"

    @property
    def resolved_data_dir(self) -> Path:
        p = Path(self.data_dir)
        return p if p.is_absolute() else (BASE_DIR / p).resolve()

    @property
    def resolved_vector_db_path(self) -> Path:
        p = Path(self.vector_db_path)
        return p if p.is_absolute() else (BASE_DIR / p).resolve()

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
