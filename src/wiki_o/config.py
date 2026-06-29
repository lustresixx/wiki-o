from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LLMSettings:
    provider: str = "openai_compatible"
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None
    timeout_seconds: int = 60
    max_retries: int = 2
    json_mode: bool = True


@dataclass(frozen=True)
class EmbeddingSettings:
    enabled: bool = False
    provider: str = "ollama"
    base_url: str = "http://127.0.0.1:11434"
    model: str = "nomic-embed-text"


@dataclass(frozen=True)
class Settings:
    profile_mode: str = "heuristic"
    cache_dir: str = ".wiki-o-cache"
    llm: LLMSettings = LLMSettings()
    embedding: EmbeddingSettings = EmbeddingSettings()


def load_settings(env_path: Path | str | None = None) -> Settings:
    values = dict(os.environ)
    if env_path is not None:
        values.update(parse_env_file(Path(env_path)))

    llm = LLMSettings(
        provider=values.get("WIKIO_LLM_PROVIDER", "openai_compatible"),
        base_url=values.get("WIKIO_LLM_BASE_URL"),
        api_key=values.get("WIKIO_LLM_API_KEY"),
        model=values.get("WIKIO_LLM_MODEL"),
        timeout_seconds=_int(values.get("WIKIO_LLM_TIMEOUT_SECONDS"), 60),
        max_retries=_int(values.get("WIKIO_LLM_MAX_RETRIES"), 2),
        json_mode=_bool(values.get("WIKIO_LLM_JSON_MODE"), True),
    )
    embedding = EmbeddingSettings(
        enabled=_bool(values.get("WIKIO_EMBEDDING_ENABLED"), False),
        provider=values.get("WIKIO_EMBEDDING_PROVIDER", "ollama"),
        base_url=values.get("WIKIO_OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        model=values.get("WIKIO_EMBEDDING_MODEL", "nomic-embed-text"),
    )
    return Settings(
        profile_mode=values.get("WIKIO_DEFAULT_PROFILE_MODE", "heuristic"),
        cache_dir=values.get("WIKIO_CACHE_DIR", ".wiki-o-cache"),
        llm=llm,
        embedding=embedding,
    )


def parse_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    out: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        out[key.strip()] = value
    return out


def _bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(value: str | None, default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default
