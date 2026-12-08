"""④ Modèle de langage : Qwen2.5-Coder-7B-Instruct servi par Ollama ou vLLM (API OpenAI).

Le moteur « expert » local (déterministe) est toujours disponible : il sert de solution de repli
si aucun modèle n'est joignable, et garantit que l'application fonctionne hors ligne.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Iterator

import httpx

from ..config import settings


class LLMError(RuntimeError):
    pass


def _client() -> httpx.Client:
    # trust_env=False : un proxy système ne doit pas intercepter un modèle local.
    return httpx.Client(timeout=httpx.Timeout(settings.llm_timeout, connect=5.0),
                        trust_env=False)


def _check_budget(t0: float) -> None:
    if time.perf_counter() - t0 > settings.llm_timeout * 2:
        raise LLMError(f"génération interrompue après {settings.llm_timeout * 2:.0f} s")


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    duration_ms: int
    tokens: dict[str, int] | None = None


class OllamaProvider:
    id = "ollama"

    def __init__(self, url: str, model: str):
        self.url = url.rstrip("/")
        self.model = model
        self.params_b: float | None = None  # taille du modèle, en milliards de paramètres

    def status(self) -> dict[str, Any]:
        try:
            r = httpx.get(f"{self.url}/api/tags", timeout=1.5, trust_env=False)
            r.raise_for_status()
            entries = r.json().get("models", [])
            models = [m["name"] for m in entries]
        except (httpx.HTTPError, ValueError, KeyError):
            return {"disponible": False, "raison": f"Ollama injoignable sur {self.url}"}
        base = self.model.split(":")[0]
        match = next((m for m in models if m == self.model), None) or \
            next((m for m in models if m.split(":")[0] == base), None)
        if not match:
            return {"disponible": False, "raison": f"Modèle {self.model} absent "
                                                   f"(ollama pull {self.model})",
                    "modeles": models}
        self.model = match
        size = next((e.get("details", {}).get("parameter_size") for e in entries
                     if e["name"] == match), None)
        try:
            self.params_b = float(str(size).upper().rstrip("B")) if size else None
        except ValueError:
            self.params_b = None
        return {"disponible": True, "modele": match, "modeles": models,
                "taille": size, "mode": self.mode()}

    def mode(self) -> str:
        if settings.llm_mode in ("complet", "compact"):
            return settings.llm_mode
        return "compact" if (self.params_b or 7) < 7 else "complet"

    def warmup(self) -> None:
        """Charge le modèle en mémoire pour éviter le temps de chargement à la 1re analyse."""
        try:
            httpx.post(f"{self.url}/api/generate", trust_env=False, timeout=120, json={
                "model": self.model, "prompt": "", "keep_alive": "30m",
                "options": {"num_ctx": settings.llm_num_ctx}})
        except httpx.HTTPError:
            pass

    def stream(self, messages: list[dict[str, str]], max_tokens: int | None = None
               ) -> Iterator[str | LLMResponse]:
        """Produit les fragments de texte au fil de la génération, puis la réponse finale."""
        t0 = time.perf_counter()
        parts: list[str] = []
        final: dict[str, Any] = {}
        options: dict[str, Any] = {"temperature": settings.llm_temperature,
                                   "num_ctx": settings.llm_num_ctx, "seed": 7}
        if max_tokens:
            options["num_predict"] = max_tokens
        try:
            with _client() as client, client.stream(
                    "POST", f"{self.url}/api/chat", json={
                        "model": self.model, "messages": messages, "stream": True,
                        "format": "json", "keep_alive": "30m", "options": options}) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise LLMError(f"Ollama : {data['error']}")
                    chunk = data.get("message", {}).get("content", "")
                    if chunk:
                        parts.append(chunk)
                        yield chunk
                    if data.get("done"):
                        final = data
                    _check_budget(t0)
        except (httpx.HTTPError, ValueError) as exc:
            raise LLMError(f"Échec de l'appel à Ollama : {exc}") from exc
        yield LLMResponse(text="".join(parts), model=self.model, provider=self.id,
                          duration_ms=int((time.perf_counter() - t0) * 1000),
                          tokens={"entree": final.get("prompt_eval_count", 0),
                                  "sortie": final.get("eval_count", len(parts))})


class OpenAICompatProvider:
    """Tout serveur compatible OpenAI : vLLM, LM Studio, llama.cpp server…"""
    id = "openai"

    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def status(self) -> dict[str, Any]:
        if not self.base_url:
            return {"disponible": False, "raison": "OPENAI_BASE_URL non configurée"}
        try:
            r = httpx.get(f"{self.base_url}/models", headers=self._headers(), timeout=1.5,
                          trust_env=False)
            r.raise_for_status()
            models = [m.get("id") for m in r.json().get("data", [])]
        except (httpx.HTTPError, ValueError):
            return {"disponible": False, "raison": f"Serveur injoignable : {self.base_url}"}
        return {"disponible": True, "modele": self.model, "modeles": models}

    def mode(self) -> str:
        return settings.llm_mode if settings.llm_mode in ("complet", "compact") else "complet"

    def warmup(self) -> None:
        return None

    def stream(self, messages: list[dict[str, str]], max_tokens: int | None = None
               ) -> Iterator[str | LLMResponse]:
        t0 = time.perf_counter()
        parts: list[str] = []
        try:
            with _client() as client, client.stream(
                    "POST", f"{self.base_url}/chat/completions", headers=self._headers(),
                    json={"model": self.model, "messages": messages, "stream": True,
                          "temperature": settings.llm_temperature,
                          **({"max_tokens": max_tokens} if max_tokens else {}),
                          "response_format": {"type": "json_object"}}) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    data = json.loads(payload)
                    delta = (data.get("choices") or [{}])[0].get("delta", {}).get("content")
                    if delta:
                        parts.append(delta)
                        yield delta
                    _check_budget(t0)
        except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
            raise LLMError(f"Échec de l'appel au serveur LLM : {exc}") from exc
        yield LLMResponse(text="".join(parts), model=self.model, provider=self.id,
                          duration_ms=int((time.perf_counter() - t0) * 1000),
                          tokens={"entree": 0, "sortie": len(parts)})


def providers() -> dict[str, Any]:
    return {
        "ollama": OllamaProvider(settings.ollama_url, settings.ollama_model),
        "openai": OpenAICompatProvider(settings.openai_base_url, settings.openai_api_key,
                                       settings.openai_model),
    }


def engines_status() -> list[dict[str, Any]]:
    p = providers()
    out = [{"id": "expert", "nom": "Moteur expert local",
            "description": "Analyse AST + règles + réécriture déterministe. Hors ligne, "
                           "instantané, reproductible.",
            "disponible": True, "modele": "règles expertes"}]
    o = p["ollama"].status()
    out.append({"id": "ollama", "nom": "Qwen2.5-Coder (Ollama)",
                "description": "LLM local spécialisé code, exécuté sur votre machine.",
                **o, "modele": o.get("modele", settings.ollama_model)})
    v = p["openai"].status()
    out.append({"id": "openai", "nom": "Serveur vLLM / compatible OpenAI",
                "description": "Qwen2.5-Coder servi par vLLM ou tout serveur compatible.",
                **v, "modele": settings.openai_model})
    return out


def resolve(preference: str) -> tuple[Any | None, str, list[str]]:
    """Renvoie (fournisseur ou None pour le moteur expert, identifiant, avertissements)."""
    warnings: list[str] = []
    p = providers()
    pref = (preference or "auto").lower()
    if pref == "expert":
        return None, "expert", warnings
    order = [pref] if pref in p else ["ollama", "openai"]
    for key in order:
        st = p[key].status()
        if st.get("disponible"):
            return p[key], key, warnings
        if pref != "auto":
            warnings.append(f"Moteur « {key} » indisponible ({st.get('raison')}) : le moteur "
                            "expert local a été utilisé à la place.")
    return None, "expert", warnings
