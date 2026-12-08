"""Configuration par variables d'environnement (voir .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "oui", "on")


@dataclass(frozen=True)
class Settings:
    engine: str = field(default_factory=lambda: os.getenv("ENGINE", "auto"))
    ollama_url: str = field(default_factory=lambda: os.getenv("OLLAMA_URL",
                                                              "http://127.0.0.1:11434"))
    ollama_model: str = field(default_factory=lambda: os.getenv("OLLAMA_MODEL",
                                                                "qwen2.5-coder:7b-instruct"))
    openai_base_url: str = field(default_factory=lambda: os.getenv("OPENAI_BASE_URL", ""))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_model: str = field(default_factory=lambda: os.getenv(
        "OPENAI_MODEL", "Qwen/Qwen2.5-Coder-7B-Instruct"))
    llm_timeout: float = field(default_factory=lambda: float(os.getenv("LLM_TIMEOUT", "300")))
    llm_mode: str = field(default_factory=lambda: os.getenv("LLM_MODE", "auto"))
    llm_num_ctx: int = field(default_factory=lambda: int(os.getenv("LLM_NUM_CTX", "4096")))
    llm_temperature: float = field(default_factory=lambda: float(os.getenv("LLM_TEMPERATURE",
                                                                           "0.1")))
    use_ruff: bool = field(default_factory=lambda: _bool("USE_RUFF", True))
    sandbox_enabled: bool = field(default_factory=lambda: _bool("SANDBOX_ENABLED", True))
    sandbox_mode: str = field(default_factory=lambda: os.getenv("SANDBOX_MODE", "subprocess"))
    sandbox_timeout: float = field(default_factory=lambda: float(os.getenv("SANDBOX_TIMEOUT",
                                                                           "8")))
    cors_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")))


settings = Settings()
