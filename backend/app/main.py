"""Point d'entrée FastAPI de l'assistant de revue de code Python."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import settings
from .data.examples import EXAMPLES
from .pipeline.llm import engines_status
from .pipeline.orchestrator import ETAPES, review, review_stream
from .pipeline.preprocess import MAX_CHARS, InputError
from .pipeline.rag import get_rulebase

app = FastAPI(
    title="Assistant intelligent de revue de code Python",
    description="Analyse, explique, évalue et améliore du code Python (approche hybride : "
                "analyse statique + IA générative).",
    version="1.0.0",
)
app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins),
                   allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def _warmup() -> None:
    """Précharge le modèle local (s'il est disponible) sans bloquer le démarrage."""
    import threading

    from .pipeline.llm import providers

    def run() -> None:
        p = providers()["ollama"]
        if settings.engine in ("auto", "ollama") and p.status().get("disponible"):
            p.warmup()

    threading.Thread(target=run, daemon=True).start()


class ReviewRequest(BaseModel):
    code: str = Field(..., max_length=MAX_CHARS, description="Code Python à analyser")
    niveau: str = Field("etudiant", description="debutant | etudiant | confirme | enseignant")
    moteur: str | None = Field(None, description="auto | expert | ollama | openai")
    tests: str | None = Field(None, max_length=20_000,
                              description="Tests optionnels (fonctions test_*)")


@app.get("/api/sante")
def health() -> dict:
    return {"statut": "ok", "version": app.version}


@app.get("/api/moteurs")
def engines() -> dict:
    return {"moteurs": engines_status(), "defaut": settings.engine,
            "sandbox": {"active": settings.sandbox_enabled, "mode": settings.sandbox_mode},
            "etapes": [{"id": i, "nom": n, "description": d} for i, n, d in ETAPES]}


@app.get("/api/exemples")
def examples() -> list[dict]:
    return EXAMPLES


@app.get("/api/regles")
def rules(q: str | None = Query(None, max_length=200)) -> list[dict]:
    rb = get_rulebase()
    return rb.search(q, k=12) if q else rb.rules


@app.post("/api/revue")
def review_endpoint(req: ReviewRequest) -> dict:
    try:
        return review(req.code, req.niveau, req.moteur, req.tests)
    except InputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/revue/flux")
def review_stream_endpoint(req: ReviewRequest) -> StreamingResponse:
    """Même analyse, diffusée étape par étape (Server-Sent Events)."""

    def gen() -> Iterator[str]:
        try:
            for ev in review_stream(req.code, req.niveau, req.moteur, req.tests):
                yield f"data: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n"
        except Exception as exc:  # noqa: BLE001 — on renvoie l'erreur au client
            yield f"data: {json.dumps({'type': 'erreur', 'message': str(exc)})}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# Interface React compilée (npm run build) servie par le même serveur, si présente.
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        target = DIST / path
        if path and target.is_file() and DIST in target.resolve().parents:
            return FileResponse(target)
        return FileResponse(DIST / "index.html")
