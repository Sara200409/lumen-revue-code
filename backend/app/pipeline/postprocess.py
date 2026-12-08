"""⑤ Post-traitement : JSON valide ? code proposé valide (ast) ? calcul du diff ; fusion
prudente de la réponse du modèle avec les constats déterministes."""
from __future__ import annotations

import ast
import difflib
import json
import re
from typing import Any

from .findings import ERREUR, MAUVAISE_PRATIQUE, PROBLEME_POTENTIEL, Finding

TYPE_ALIASES = {
    "erreur": ERREUR, "erreur_averee": ERREUR, "erreur_avérée": ERREUR,
    "erreur_syntaxe": ERREUR, "error": ERREUR, "bug": ERREUR,
    "mauvaise_pratique": MAUVAISE_PRATIQUE, "bad_practice": MAUVAISE_PRATIQUE,
    "style": MAUVAISE_PRATIQUE, "convention": MAUVAISE_PRATIQUE,
    "probleme_potentiel": PROBLEME_POTENTIEL, "problème_potentiel": PROBLEME_POTENTIEL,
    "potentiel": PROBLEME_POTENTIEL, "warning": PROBLEME_POTENTIEL,
}
CERT_ALIASES = {"elevee": "elevee", "élevée": "elevee", "haute": "elevee", "high": "elevee",
                "moyenne": "moyenne", "medium": "moyenne", "faible": "faible", "low": "faible",
                "basse": "faible"}
PRIO_ALIASES = {"elevee": "elevee", "élevée": "elevee", "haute": "elevee", "high": "elevee",
                "moyenne": "moyenne", "medium": "moyenne", "faible": "faible", "low": "faible",
                "basse": "faible"}


def extract_json(text: str) -> dict[str, Any] | None:
    if not text:
        return None
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.M)
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    if start < 0:
        return None
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            esc = (ch == "\\") and not esc
            if ch == '"' and not esc:
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                chunk = re.sub(r",\s*([}\]])", r"\1", text[start:i + 1])
                try:
                    data = json.loads(chunk)
                    return data if isinstance(data, dict) else None
                except json.JSONDecodeError:
                    return None
    return None


def is_valid_python(code: str | None) -> tuple[bool, str | None]:
    if not code or not code.strip():
        return False, "vide"
    try:
        ast.parse(code)
        return True, None
    except SyntaxError as exc:
        return False, f"ligne {exc.lineno} : {exc.msg}"


def diff(original: str, improved: str | None) -> dict[str, Any] | None:
    if not improved:
        return None
    a, b = original.rstrip("\n").split("\n"), improved.rstrip("\n").split("\n")
    unified = "\n".join(difflib.unified_diff(a, b, "original.py", "ameliore.py", lineterm=""))
    sm = difflib.SequenceMatcher(None, a, b)
    added = removed = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "delete"):
            removed += i2 - i1
        if tag in ("replace", "insert"):
            added += j2 - j1
    return {"unifie": unified, "ajoutees": added, "supprimees": removed,
            "similarite": round(sm.ratio(), 2)}


_STOP = {"des", "les", "une", "pour", "dans", "avec", "par", "sur", "est", "sont", "qui",
         "que", "the", "and", "code", "fonction", "afin", "plus", "cette", "ces", "aux"}


def _tokens(s: str) -> set[str]:
    return {t[:6] for t in re.findall(r"[a-zà-ÿ0-9_]{3,}", s.lower()) if t not in _STOP}


def _similar(a: str, b: str) -> bool:
    """Recouvrement relatif au plus court des deux textes (racines de 6 lettres)."""
    ta, tb = _tokens(a), _tokens(b)
    return bool(ta and tb) and len(ta & tb) / min(len(ta), len(tb)) >= 0.6


def merge_llm(data: dict[str, Any], findings: list[Finding], explanation: dict[str, Any],
              evaluation: dict[str, Any], recommendations: list[dict[str, Any]],
              n_lines: int) -> dict[str, Any]:
    """Intègre la réponse du modèle sans jamais lui laisser décider seul de ce qui est certain."""
    report: dict[str, Any] = {"constats_ajoutes": 0, "recommandations_ajoutees": 0,
                              "champs_valides": []}
    # Explication
    exp = data.get("explication")
    if isinstance(exp, dict):
        if isinstance(exp.get("resume"), str) and exp["resume"].strip():
            explanation["resume_modele"] = exp["resume"].strip()
            report["champs_valides"].append("explication")
        if isinstance(exp.get("intention"), str) and exp["intention"].strip():
            explanation["intention_modele"] = exp["intention"].strip()
        if isinstance(exp.get("details"), list):
            explanation["details_modele"] = [
                {"titre": str(d.get("titre", "")), "texte": str(d.get("texte", "")),
                 "lignes": d.get("lignes") if isinstance(d.get("lignes"), list) else None}
                for d in exp["details"] if isinstance(d, dict) and d.get("texte")][:12]
    elif isinstance(exp, str) and exp.strip():
        explanation["resume_modele"] = exp.strip()
        report["champs_valides"].append("explication")

    # Constats : ajout des seules hypothèses nouvelles, certitude plafonnée à « moyenne »
    existing_lines = {(f.ligne, f.type) for f in findings}
    next_id = len(findings) + 1
    for c in data.get("constats") or []:
        if not isinstance(c, dict) or not c.get("description"):
            continue
        typ = TYPE_ALIASES.get(str(c.get("type", "")).lower().strip(), PROBLEME_POTENTIEL)
        try:
            line = max(1, min(int(c.get("ligne") or 1), n_lines))
        except (TypeError, ValueError):
            line = 1
        desc = str(c["description"]).strip()
        if any(_similar(desc, f.description) or _similar(desc, f.titre) for f in findings
               if abs(f.ligne - line) <= 1):
            continue
        if (line, typ) in existing_lines and typ != PROBLEME_POTENTIEL:
            continue
        if typ == ERREUR:  # une « erreur » non confirmée par les outils reste une hypothèse
            typ = PROBLEME_POTENTIEL
        cert = CERT_ALIASES.get(str(c.get("certitude", "moyenne")).lower(), "moyenne")
        if cert == "elevee":
            cert = "moyenne"
        findings.append(Finding(code="LLM", type=typ, titre="Remarque du modèle",
                                description=desc, ligne=line, certitude=cert,
                                severite="mineure" if typ == MAUVAISE_PRATIQUE else "majeure",
                                source="llm", critere="fiabilite" if typ == PROBLEME_POTENTIEL
                                else "lisibilite", id=f"C{next_id}"))
        next_id += 1
        report["constats_ajoutes"] += 1
    if report["constats_ajoutes"]:
        report["champs_valides"].append("constats")

    # Évaluation : notes mêlées (70 % déterministe / 30 % modèle), commentaires enrichis
    ev = data.get("evaluation")
    if isinstance(ev, dict):
        for key, val in ev.items():
            crit = evaluation["criteres"].get(key)
            if not crit or not isinstance(val, dict):
                continue
            try:
                note = float(val.get("note"))
                if 0 <= note <= 10:
                    crit["note_modele"] = note
                    crit["note"] = round((0.7 * crit["note"] + 0.3 * note) * 2) / 2
            except (TypeError, ValueError):
                pass
            if isinstance(val.get("commentaire"), str) and val["commentaire"].strip():
                crit["commentaire_modele"] = val["commentaire"].strip()
        report["champs_valides"].append("evaluation")

    # Recommandations nouvelles
    for r in data.get("recommandations") or []:
        if not isinstance(r, dict) or not r.get("action"):
            continue
        action = str(r["action"]).strip()
        if any(_similar(action, x["action"]) or _similar(action, x["justification"]["constat"])
               for x in recommendations):
            continue
        try:
            line = max(1, min(int(r.get("ligne") or 1), n_lines))
        except (TypeError, ValueError):
            line = 1
        recommendations.append({
            "id": f"R{len(recommendations) + 1}",
            "priorite": PRIO_ALIASES.get(str(r.get("priorite", "faible")).lower(), "faible"),
            "action": action, "lignes": [line], "constats_lies": [], "source": "llm",
            "type_constat": PROBLEME_POTENTIEL, "critere": "maintenabilite", "appliquee": False,
            "avant": "",
            "justification": {"constat": "Suggestion du modèle de langage.",
                              "raison": str(r.get("justification") or "").strip(),
                              "benefice": "", "confiance": "moyenne",
                              "reference": {"id": None, "titre": str(r["reference"]),
                                            "source": str(r["reference"]), "url": None,
                                            "extrait": ""} if r.get("reference") else None},
        })
        report["recommandations_ajoutees"] += 1
    return report
