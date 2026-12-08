"""F5 — Évaluation par critère, et F6/F7 — recommandations hiérarchisées et justifiées."""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from .findings import CERTITUDE_ORDER, SEVERITE_ORDER, Finding, catalogue_for
from .rag import RuleBase

CRITERES = {
    "lisibilite": ("Lisibilité", 0.20),
    "organisation": ("Organisation", 0.10),
    "simplicite": ("Simplicité", 0.15),
    "maintenabilite": ("Maintenabilité", 0.20),
    "fiabilite": ("Fiabilité", 0.25),
    "conventions": ("Conventions", 0.10),
}
SEV_WEIGHT = {"critique": 6.0, "majeure": 3.5, "mineure": 2.0, "info": 0.5}
CERT_WEIGHT = {"elevee": 1.0, "moyenne": 0.7, "faible": 0.3}

POSITIF = {
    "lisibilite": "Les noms et la mise en forme rendent le code facile à lire.",
    "organisation": "Le code est découpé en blocs aux responsabilités claires.",
    "simplicite": "Les constructions utilisées sont directes et idiomatiques.",
    "maintenabilite": "Le code est documenté et facile à faire évoluer.",
    "fiabilite": "Aucun cas limite ni risque d'erreur n'a été repéré.",
    "conventions": "Le code respecte les conventions PEP 8 vérifiées.",
}


def label(note: float) -> str:
    if note >= 9:
        return "Excellente"
    if note >= 7.5:
        return "Bonne"
    if note >= 6:
        return "Correcte"
    if note >= 4.5:
        return "Moyenne"
    if note >= 3:
        return "Perfectible"
    return "Insuffisante"


def grade(score: float) -> str:
    return "A" if score >= 85 else "B" if score >= 70 else "C" if score >= 55 else \
        "D" if score >= 40 else "E"


def evaluate(findings: list[Finding], metrics: dict[str, Any], syntax_ok: bool,
             structure: dict[str, Any]) -> dict[str, Any]:
    sloc = max(metrics.get("lignes_code", 1), 1)
    size_factor = math.sqrt(min(max(15 / sloc, 1.0), 2.5))
    # Au-delà de 15 lignes, on rapporte les pénalités à la taille du code.
    density = 1.0 if sloc <= 40 else math.sqrt(40 / sloc)
    penalties: dict[str, float] = defaultdict(float)
    worst: dict[str, list[Finding]] = defaultdict(list)
    for f in findings:
        if f.type == "hors_portee":
            continue
        p = SEV_WEIGHT[f.severite] * CERT_WEIGHT[f.certitude] * size_factor * density
        penalties[f.critere] += p
        worst[f.critere].append(f)

    criteres: dict[str, Any] = {}
    for key, (nom, _) in CRITERES.items():
        note = 10 - min(penalties[key], 10)
        if key == "maintenabilite":
            mi = metrics.get("indice_maintenabilite", 60) / 10
            note = 0.65 * note + 0.35 * mi
        if key == "simplicite" and metrics.get("complexite_max", 0) > 10:
            note -= min((metrics["complexite_max"] - 10) * 0.3, 3)
        if key == "organisation" and structure.get("instructions_module", 0) > 3 and \
                not structure.get("garde_main") and structure.get("fonctions"):
            note -= 1.0
            worst[key].append(Finding(code="MAIN", type="mauvaise_pratique",
                                      titre="Code exécuté au chargement du module",
                                      description="Des instructions s'exécutent au niveau du "
                                                  "module sans garde if __name__ == "
                                                  "'__main__'.",
                                      ligne=1, severite="mineure"))
        if not syntax_ok:
            note = min(note, 2.0 if key == "fiabilite" else 5.0)
        note = round(max(0.0, min(10.0, note)) * 2) / 2
        issues = sorted(worst[key], key=lambda f: (-SEVERITE_ORDER[f.severite],
                                                   -CERTITUDE_ORDER[f.certitude]))
        if issues:
            seen, parts = set(), []
            for f in issues:
                if f.titre in seen:
                    continue
                seen.add(f.titre)
                parts.append(f.titre.lower() + (f" ({f.symbole})" if f.symbole and
                                                len(f.symbole) < 20 else ""))
                if len(parts) == 3:
                    break
            comment = "Points à revoir : " + " ; ".join(parts) + "."
        else:
            comment = POSITIF[key]
        criteres[key] = {"nom": nom, "note": note, "appreciation": label(note),
                         "commentaire": comment, "constats": [f.id for f in issues if f.id]}

    score = sum(criteres[k]["note"] * w for k, (_, w) in CRITERES.items()) * 10
    score = round(score)
    best = max(criteres.values(), key=lambda c: c["note"])
    weakest = min(criteres.values(), key=lambda c: c["note"])
    if not syntax_ok:
        synthese = ("Le code contient une erreur de syntaxe : il ne peut pas s'exécuter. "
                    "Corrigez-la en priorité, l'évaluation complète suivra.")
    elif score >= 85:
        synthese = (f"Code de bonne qualité. Point fort : {best['nom'].lower()}. Les remarques "
                    "restantes sont des améliorations de détail.")
    else:
        synthese = (f"Qualité globale {label(score / 10).lower()} ({score}/100). Point fort : "
                    f"{best['nom'].lower()} ; axe de progrès prioritaire : "
                    f"{weakest['nom'].lower()} — {weakest['commentaire'][0].lower()}"
                    f"{weakest['commentaire'][1:]}")
    return {"criteres": criteres, "score_global": score, "grade": grade(score),
            "synthese": synthese,
            "avertissement": "Appréciation indicative fondée sur des critères explicites ; "
                             "ce n'est pas une mesure normalisée."}


# --------------------------------------------------------------------------- recommandations
PRIORITY_ORDER = {"elevee": 3, "moyenne": 2, "faible": 1}


def recommend(findings: list[Finding], rulebase: RuleBase, applied_codes: set[str],
              lines: list[str], level: str) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str | None], list[Finding]] = defaultdict(list)
    for f in findings:
        key_symbol = f.symbole if f.code in ("E741", "A001", "A002", "F401", "F841", "D103",
                                             "N802", "N801", "DIV-LEN", "INDEX-VIDE",
                                             "SIM-RANGE-LEN", "B006", "F821", "C901",
                                             "FONCTION-LONGUE") else None
        groups[(f.code, key_symbol)].append(f)

    recs: list[dict[str, Any]] = []
    for (code, symbol), group in groups.items():
        first = group[0]
        cat = catalogue_for(code)
        fmt = {"symbole": symbol or first.symbole or "", "titre": first.titre,
               "description": first.description}
        rule = rulebase.by_id.get(cat["regle"]) if cat.get("regle") else rulebase.for_code(code)
        best_cert = max(group, key=lambda f: CERTITUDE_ORDER[f.certitude]).certitude
        priority = cat["priorite"]
        if first.type == "probleme_potentiel" and best_cert == "faible":
            priority = "faible"
        line_nums = sorted({f.ligne for f in group})
        snippet = "\n".join(lines[first.ligne - 1:min((first.fin_ligne or first.ligne),
                                                       first.ligne + 2)]) \
            if 0 < first.ligne <= len(lines) else ""
        raison = cat["raison"].format(**fmt)
        if level == "debutant" and rule:
            raison += f" Repère : {rule['contenu']}"
        recs.append({
            "priorite": priority,
            "action": cat["action"].format(**fmt),
            "lignes": line_nums,
            "constats_lies": [f.id for f in group],
            "type_constat": first.type,
            "critere": first.critere,
            "appliquee": code in applied_codes,
            "avant": snippet,
            "justification": {
                "constat": first.description if len(group) == 1 else
                f"{first.description} ({len(group)} occurrences)",
                "raison": raison,
                "benefice": cat["benefice"].format(**fmt),
                "reference": {"id": rule["id"], "titre": rule["titre"], "source": rule["source"],
                              "url": rule["url"], "extrait": rule["contenu"]} if rule else None,
                "confiance": best_cert,
            },
            "_sev": max(SEVERITE_ORDER[f.severite] for f in group),
        })
    recs.sort(key=lambda r: (-PRIORITY_ORDER[r["priorite"]], -r["_sev"], r["lignes"][0]))
    for i, r in enumerate(recs, 1):
        r["id"] = f"R{i}"
        r.pop("_sev")
    return recs
