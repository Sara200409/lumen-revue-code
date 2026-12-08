"""API back-end (orchestrateur) : enchaîne les modules ① à ⑦ et émet un événement par étape.

Déroulement progressif :
1. le moteur expert local (AST + règles + RAG) produit un rapport complet en < 1 s ;
2. si un LLM (Qwen2.5-Coder) est joignable, sa génération est diffusée en direct, puis sa
   réponse — vérifiée — enrichit le rapport, qui est renvoyé une seconde fois.
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Iterator

from ..config import settings
from . import assessment, explainer, metrics, postprocess, preprocess, sandbox
from .llm import LLMError, LLMResponse, resolve
from .prompt import build_compact_prompt, build_prompt, compact_to_full
from .rag import get_rulebase
from .refactor import refactor
from .static_analysis import analyze

ETAPES = [
    ("pretraitement", "Prétraitement", "Validation de l'entrée et analyse syntaxique (ast)"),
    ("analyse_statique", "Analyse statique", "Règles AST et Ruff : constats certains"),
    ("prompt", "Prompt & RAG", "Consignes, niveau, constats et règles utiles"),
    ("modele", "Modèle", "Explication, évaluation, recommandations, code révisé"),
    ("post_traitement", "Post-traitement", "JSON valide ? code valide ? calcul du diff"),
    ("execution", "Exécution isolée", "Tests sur les deux versions (optionnel)"),
    ("rapport", "Rapport", "Assemblage F2 à F8 et avertissements"),
]

LIMITES = [
    "Une aide, non une garantie : l'assistant ne garantit ni l'absence d'erreurs ni la "
    "correction parfaite du code. Une absence de remarque n'est pas une preuve de correction.",
    "Les problèmes logiques potentiels dépendent de votre intention, que l'assistant ne peut "
    "qu'inférer : ils sont signalés comme hypothèses.",
    "Toute modification proposée doit être relue, exécutée et testée avant d'être adoptée.",
    "La portée est limitée au code soumis : autres modules, données et environnement ne sont "
    "pas évalués.",
    "Les formulations peuvent varier d'une analyse à l'autre ; chaque justification permet "
    "d'en juger la pertinence.",
]


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)


class Pipeline:
    def __init__(self, code: str, niveau: str, moteur: str | None, tests: str | None):
        self.raw = code
        self.niveau = niveau if niveau in explainer.NIVEAUX else "etudiant"
        self.moteur = moteur or settings.engine
        self.tests = tests if tests and tests.strip() else None
        self.log: dict[str, dict[str, Any]] = {}
        self.warnings: list[str] = []
        self.started = time.perf_counter()

    def ev(self, step: str, status: str, summary: str = "", ms: int | None = None
           ) -> dict[str, Any]:
        ev = {"type": "etape", "etape": step, "statut": status, "resume": summary,
              "duree_ms": ms}
        if status != "en_cours":
            self.log[step] = {k: v for k, v in ev.items() if k != "type"}
        return ev

    # ------------------------------------------------------------------ post-traitement
    def finalize(self, improved: str | None) -> Iterator[dict[str, Any]]:
        pre = self.pre
        t0 = time.perf_counter()
        yield self.ev("post_traitement", "en_cours")
        ok, err = postprocess.is_valid_python(improved) if improved else (None, None)
        self.verification["code_ameliore_valide"] = ok
        if improved and not ok:
            self.warnings.append(f"Version améliorée écartée : {err}.")
            improved = None
        self.improved = improved
        self.the_diff = postprocess.diff(pre.code, improved)
        self.after = None
        if improved:
            pre2 = preprocess.preprocess(improved)
            f2, _ = analyze(pre2, use_ruff=settings.use_ruff)
            ev2 = assessment.evaluate(f2, metrics.compute(pre2), pre2.syntax_error is None,
                                      pre2.structure)
            self.after = {"score_global": ev2["score_global"], "grade": ev2["grade"],
                          "criteres": {k: v["note"] for k, v in ev2["criteres"].items()},
                          "constats": len(f2),
                          "constats_restants": [{"code": f.code, "titre": f.titre,
                                                 "ligne": f.ligne} for f in f2][:10]}
        yield self.ev("post_traitement", "termine",
                      ("Code révisé valide (ast)" if improved else
                       "Aucune réécriture nécessaire")
                      + (f" · +{self.the_diff['ajoutees']} / -{self.the_diff['supprimees']}"
                         " lignes" if self.the_diff else ""), _ms(t0))

        t0 = time.perf_counter()
        self.test_report = None
        if self.tests and pre.tree is not None:
            yield self.ev("execution", "en_cours")
            self.test_report = sandbox.run_tests(pre.code, improved, self.tests)
            if self.test_report.get("active"):
                o, a = self.test_report["original"], self.test_report.get("ameliore")
                summ = f"Original {o['reussis']}/{o['total']}" + (
                    f" · Amélioré {a['reussis']}/{a['total']}" if a else "")
            else:
                summ = self.test_report.get("raison", "")
            yield self.ev("execution", "termine", summ, _ms(t0))
        else:
            yield self.ev("execution", "ignore", "Aucun test fourni", 0)

    def report(self, provisional: bool) -> dict[str, Any]:
        pre = self.pre
        counts: dict[str, int] = {}
        for f in self.findings:
            counts[f.type] = counts.get(f.type, 0) + 1
        warnings = list(self.warnings)
        if self.engine_info["id"] == "expert" and not provisional:
            warnings.append("Rapport produit par le moteur expert local (sans modèle de "
                            "langage) : explications générées à partir de l'arbre syntaxique.")
        if not self.findings and pre.tree is not None:
            warnings.insert(0, "Aucun constat : cela ne prouve pas que le code est correct. "
                               "Exécutez-le et testez-le.")
        return {
            "id": self.id,
            "cree_le": self.created,
            "provisoire": provisional,
            "niveau": self.niveau,
            "moteur": self.engine_info,
            "code": pre.code,
            "syntaxe_valide": pre.syntax_error is None,
            "erreur_syntaxe": pre.syntax_error,
            "structure": pre.structure,
            "metriques": self.metrics,
            "explication": self.explanation,
            "constats": [f.to_dict() for f in self.findings],
            "compte_constats": counts,
            "evaluation": self.evaluation,
            "recommandations": self.recommendations,
            "code_ameliore": self.improved,
            "versions": self.versions,
            "changements": self.changes,
            "changements_de_comportement": self.behaviour,
            "diff": self.the_diff,
            "apres": self.after,
            "verification": self.verification,
            "tests": self.test_report,
            "regles_utilisees": [{k: r[k] for k in ("id", "titre", "source", "url", "contenu",
                                                    "score", "methode", "constats")}
                                 for r in self.rules],
            "prompt": {"apercu": self.prompt.get("apercu_modele") or self.prompt["apercu"],
                       "taille": self.prompt["taille_caracteres"],
                       "mode": self.prompt.get("mode"), "regles": self.prompt["regles"]},
            "fusion_modele": self.merge_report,
            "analyse": self.analysis_meta,
            "avertissements": warnings,
            "limites": LIMITES,
            "pipeline": [self.log[s] for s, _, _ in ETAPES if s in self.log],
            "duree_ms": _ms(self.started),
        }

    # ------------------------------------------------------------------ déroulé
    def run(self) -> Iterator[dict[str, Any]]:
        yield {"type": "debut", "etapes": [{"id": i, "nom": n, "description": d}
                                           for i, n, d in ETAPES]}
        self.id = uuid.uuid4().hex[:12]
        self.created = datetime.now(timezone.utc).isoformat()

        # ① Prétraitement
        t0 = time.perf_counter()
        yield self.ev("pretraitement", "en_cours")
        try:
            pre = self.pre = preprocess.preprocess(self.raw)
        except preprocess.InputError as exc:
            yield self.ev("pretraitement", "erreur", str(exc), _ms(t0))
            yield {"type": "erreur", "message": str(exc)}
            return
        s = pre.structure
        yield self.ev("pretraitement", "termine",
                      f"Erreur de syntaxe ligne {pre.syntax_error['ligne']}" if pre.syntax_error
                      else f"{len(s['fonctions'])} fonction(s), {len(s['classes'])} classe(s), "
                           f"{s['boucles']} boucle(s)", _ms(t0))

        # ② Analyse statique
        t0 = time.perf_counter()
        yield self.ev("analyse_statique", "en_cours")
        self.findings, self.analysis_meta = analyze(pre, use_ruff=settings.use_ruff)
        self.metrics = metrics.compute(pre)
        certain = sum(1 for f in self.findings if f.certitude == "elevee")
        yield self.ev("analyse_statique", "termine",
                      f"{len(self.findings)} constat(s), dont {certain} certain(s)"
                      + (" · Ruff actif" if self.analysis_meta.get("ruff") else ""), _ms(t0))

        # ③ Prompt & RAG
        t0 = time.perf_counter()
        yield self.ev("prompt", "en_cours")
        rulebase = get_rulebase()
        self.rules = rulebase.retrieve(self.findings, k=6)
        self.prompt = build_prompt(pre.code, self.niveau, self.findings, self.rules, s)
        yield self.ev("prompt", "termine",
                      f"{len(self.rules)} règle(s) récupérée(s) · "
                      f"{self.prompt['taille_caracteres']:,} caractères".replace(",", " "),
                      _ms(t0))

        # ④ Modèle — passe 1 : moteur expert local
        t0 = time.perf_counter()
        provider, engine_id, w = resolve(self.moteur)
        self.warnings += w
        if pre.tree is None:
            provider = None
        yield self.ev("modele", "en_cours", "Moteur expert local")
        self.explanation = explainer.explain(pre.tree, s, pre.lines, self.niveau,
                                             pre.syntax_error)
        self.evaluation = assessment.evaluate(self.findings, self.metrics,
                                              pre.syntax_error is None, s)
        refacto = refactor(pre.tree, self.findings, pre.code, pre.comments)
        self.recommendations = assessment.recommend(self.findings, rulebase,
                                                    refacto.applied_codes, pre.lines,
                                                    self.niveau)
        self.engine_info = {"id": "expert", "nom": "Moteur expert local",
                            "modele": "AST + règles + RAG", "repli": False}
        self.versions = {"expert": refacto.code} if refacto.code else {}
        self.changes = [c.to_dict() for c in refacto.changes]
        self.behaviour = refacto.behaviour_changes
        self.verification: dict[str, Any] = {"json_valide": None}
        self.merge_report = None
        yield self.ev("modele", "termine" if provider is None else "en_cours",
                      f"{len(self.recommendations)} recommandation(s)"
                      + (" · code révisé" if refacto.code else "")
                      + ("" if provider is None else f" · {provider.model} en attente"),
                      _ms(t0) if provider is None else None)
        yield from self.finalize(refacto.code)
        t_r = time.perf_counter()
        yield self.ev("rapport", "termine" if provider is None else "en_cours",
                      f"Score {self.evaluation['score_global']}/100 "
                      f"({self.evaluation['grade']})", _ms(t_r))
        yield {"type": "resultat", "rapport": self.report(provisional=provider is not None)}
        if provider is None:
            return

        # ④ Modèle — passe 2 : LLM en streaming
        t0 = time.perf_counter()
        yield self.ev("modele", "en_cours", f"{provider.model} génère l'analyse…")
        mode = provider.mode()
        if mode == "compact":
            messages = build_compact_prompt(pre.code, self.niveau, self.findings)
            self.prompt["apercu_modele"] = messages[-1]["content"]
        else:
            messages = self.prompt["messages"]
        self.prompt["mode"] = mode
        yield {"type": "llm_debut", "modele": provider.model, "fournisseur": engine_id,
               "mode": mode, "caracteres": sum(len(m["content"]) for m in messages)}
        text, n, last = [], 0, 0.0
        resp: LLMResponse | None = None
        try:
            for chunk in provider.stream(messages, 400 if mode == "compact" else None):
                if isinstance(chunk, LLMResponse):
                    resp = chunk
                    break
                text.append(chunk)
                n += 1
                now = time.perf_counter()
                if now - last > 0.25:
                    last = now
                    yield {"type": "jetons", "n": n, "texte": "".join(text)[-1200:],
                           "duree_ms": _ms(t0)}
        except LLMError as exc:
            self.warnings.append(f"{exc}. Le rapport du moteur expert local est conservé.")
            self.engine_info["repli"] = True
        if resp is not None:
            data = postprocess.extract_json(resp.text)
            self.verification["json_valide"] = data is not None
            if data is not None and mode == "compact":
                data = compact_to_full(data)
            self.engine_info = {"id": engine_id, "nom": "Qwen2.5-Coder" if "qwen" in
                                resp.model.lower() else resp.model, "modele": resp.model,
                                "repli": data is None, "duree_ms": resp.duration_ms,
                                "jetons": resp.tokens, "hybride": True, "mode": mode}
            if data is None:
                self.warnings.append("La réponse du modèle n'était pas un JSON valide : le "
                                     "rapport repose sur le moteur expert local.")
            else:
                self.merge_report = postprocess.merge_llm(
                    data, self.findings, self.explanation, self.evaluation,
                    self.recommendations, len(pre.lines))
                # recalcul du score après fusion des notes
                self.evaluation["score_global"] = round(sum(
                    self.evaluation["criteres"][k]["note"] * wgt
                    for k, (_, wgt) in assessment.CRITERES.items()) * 10)
                self.evaluation["grade"] = assessment.grade(self.evaluation["score_global"])
                llm_code = data.get("code_ameliore")
                if isinstance(llm_code, str) and llm_code.strip():
                    ok, err = postprocess.is_valid_python(llm_code)
                    self.verification["code_modele_valide"] = ok
                    if ok:
                        self.versions["modele"] = llm_code.rstrip() + "\n"
                        self.merge_report["code_modele"] = True
                        self.merge_report["changements_modele"] = [
                            str(c) for c in data.get("changements") or []][:15]
                        self.merge_report["comportement_modele"] = [
                            str(c) for c in data.get("changements_de_comportement") or []][:10]
                    else:
                        self.warnings.append(f"Le code proposé par le modèle est invalide "
                                             f"({err}) : il a été écarté.")
        yield self.ev("modele", "termine",
                      f"{n} fragment(s) générés par {provider.model}"
                      + (f" · {self.merge_report['constats_ajoutes']} constat(s) et "
                         f"{self.merge_report['recommandations_ajoutees']} recommandation(s) "
                         "ajoutés" if self.merge_report else " · repli expert"), _ms(t0))
        t_r = time.perf_counter()
        yield self.ev("rapport", "termine", f"Score {self.evaluation['score_global']}/100 "
                                            f"({self.evaluation['grade']}) · rapport hybride",
                      _ms(t_r))
        yield {"type": "resultat", "rapport": self.report(provisional=False)}


def review_stream(code: str, niveau: str = "etudiant", moteur: str | None = None,
                  tests: str | None = None) -> Iterator[dict[str, Any]]:
    yield from Pipeline(code, niveau, moteur, tests).run()


def review(code: str, niveau: str = "etudiant", moteur: str | None = None,
           tests: str | None = None) -> dict[str, Any]:
    result = None
    for ev in review_stream(code, niveau, moteur, tests):
        if ev["type"] == "erreur":
            raise preprocess.InputError(ev["message"])
        if ev["type"] == "resultat":
            result = ev["rapport"]
    assert result is not None
    return result
