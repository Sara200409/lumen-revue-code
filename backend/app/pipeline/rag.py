"""Base de règles et récupération (RAG).

Récupération hybride, sans dépendance lourde :
1. correspondance exacte entre le code du constat et les règles qui le référencent ;
2. classement lexical BM25 sur le titre, le contenu et les mots-clés (requête = constats).

Un index vectoriel (FAISS/ChromaDB + embeddings) peut remplacer l'étape 2 sans modifier
l'interface `RuleBase.retrieve`.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from .findings import Finding

DATA = Path(__file__).resolve().parent.parent / "data" / "rules.json"

STOP = set("""le la les un une des de du d l et ou a au aux en dans par pour sur avec sans ce
cette ces est sont qui que quoi ne pas plus se sa son ses leur leurs il elle on y the a an of to
is in it be on as by or not with this that if""".split())


def _tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return [t for t in re.findall(r"[a-z0-9_]+", text) if t not in STOP and len(t) > 1]


class RuleBase:
    def __init__(self, rules: list[dict[str, Any]]):
        self.rules = rules
        self.by_id = {r["id"]: r for r in rules}
        self.docs = [_tokens(" ".join([r["titre"], r["contenu"], " ".join(r["mots_cles"]) * 2,
                                       r["source"]])) for r in rules]
        self.avgdl = sum(map(len, self.docs)) / max(len(self.docs), 1)
        self.df: Counter[str] = Counter()
        for d in self.docs:
            self.df.update(set(d))
        self.tf = [Counter(d) for d in self.docs]

    def bm25(self, query: str, k1: float = 1.4, b: float = 0.75) -> list[tuple[float, int]]:
        q = _tokens(query)
        n = len(self.docs)
        scores = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            dl = len(self.docs[i])
            for t in q:
                if t not in tf:
                    continue
                idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * dl / self.avgdl))
            if s > 0:
                scores.append((s, i))
        return sorted(scores, reverse=True)

    def for_code(self, code: str) -> dict[str, Any] | None:
        for r in self.rules:
            if code in r["codes"]:
                return r
        return None

    def retrieve(self, findings: Iterable[Finding], k: int = 6) -> list[dict[str, Any]]:
        """Règles utiles pour un ensemble de constats, ordonnées par pertinence."""
        picked: dict[str, dict[str, Any]] = {}
        findings = list(findings)
        for f in findings:
            r = self.for_code(f.code)
            if r and r["id"] not in picked:
                picked[r["id"]] = {**r, "score": 1.0, "methode": "correspondance",
                                   "constats": [f.id]}
            elif r:
                picked[r["id"]]["constats"].append(f.id)
        query = " ".join(f"{f.titre} {f.description}" for f in findings)
        if query.strip():
            ranked = self.bm25(query)
            top = ranked[0][0] if ranked else 1
            for score, i in ranked:
                r = self.rules[i]
                if r["id"] in picked or len(picked) >= k + 2:
                    continue
                if score / top < 0.45:
                    break
                picked[r["id"]] = {**r, "score": round(score / top * 0.9, 2),
                                   "methode": "bm25", "constats": []}
        ordered = sorted(picked.values(), key=lambda r: (-r["score"], -len(r["constats"])))
        return ordered[: max(k, sum(1 for r in ordered if r["methode"] == "correspondance"))]

    def search(self, query: str, k: int = 8) -> list[dict[str, Any]]:
        ranked = self.bm25(query)
        top = ranked[0][0] if ranked else 1
        return [{**self.rules[i], "score": round(s / top, 2)} for s, i in ranked[:k]]


@lru_cache(maxsize=1)
def get_rulebase() -> RuleBase:
    return RuleBase(json.loads(DATA.read_text(encoding="utf-8")))
