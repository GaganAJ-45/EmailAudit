"""Small, reusable Ollama health-check client; no AI workflows are implemented."""
from dataclasses import dataclass

import requests
from django.conf import settings


@dataclass(frozen=True)
class OllamaHealth:
    available: bool
    models: tuple[str, ...] = ()
    error: str | None = None


def check_health() -> OllamaHealth:
    """Check Ollama's tags endpoint and return an actionable result."""
    try:
        response = requests.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=settings.OLLAMA_TIMEOUT)
        response.raise_for_status()
        models = response.json().get("models", [])
        return OllamaHealth(True, tuple(item.get("name", "") for item in models if item.get("name")))
    except (requests.RequestException, ValueError) as exc:
        return OllamaHealth(False, error=str(exc))
