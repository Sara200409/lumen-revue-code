"""③ Construction du prompt : consignes + niveau + constats certains + règles récupérées (RAG)."""
from __future__ import annotations

import json
from typing import Any

from .findings import Finding

NIVEAU_CONSIGNE = {
    "debutant": "L'utilisateur débute : explique pas à pas, avec un vocabulaire simple, définis "
                "chaque notion, donne des exemples « avant / après ».",
    "etudiant": "L'utilisateur est étudiant : explications détaillées et reliées aux principes "
                "(PEP 8, lisibilité), pour qu'il comprenne pourquoi, pas seulement quoi.",
    "confirme": "L'utilisateur est un développeur expérimenté : sois synthétique, va aux points "
                "saillants, pas de pédagogie superflue.",
    "enseignant": "L'utilisateur est enseignant : produis des remarques structurées et "
                  "réutilisables comme commentaires pédagogiques ; l'évaluation reste la sienne.",
}

SYSTEM = """Tu es un relecteur de code Python bienveillant et rigoureux.
Tu réponds en français, UNIQUEMENT avec un objet JSON valide, sans texte autour.
Règles impératives :
- Ne présente jamais une hypothèse comme une certitude : un problème logique qui dépend de
  l'intention du développeur a la certitude "moyenne" ou "faible".
- Les constats déjà vérifiés par l'analyse statique sont certains : ne les contredis pas.
- Chaque recommandation est justifiée (raison, bénéfice, référence si utile).
- La version améliorée préserve le comportement attendu ; tout changement de comportement est
  listé explicitement dans "changements_de_comportement".
- N'invente pas de fonctions, de modules ni d'éléments absents du code."""

SCHEMA = {
    "explication": {"resume": "str", "intention": "str",
                    "details": [{"titre": "str", "lignes": [1, 5], "texte": "str"}]},
    "constats": [{"type": "erreur|mauvaise_pratique|probleme_potentiel", "ligne": 1,
                  "description": "str", "certitude": "elevee|moyenne|faible"}],
    "evaluation": {k: {"note": "0-10", "commentaire": "str"} for k in
                   ("lisibilite", "organisation", "simplicite", "maintenabilite")},
    "recommandations": [{"priorite": "elevee|moyenne|faible", "action": "str", "ligne": 1,
                         "justification": "str", "reference": "str|null"}],
    "code_ameliore": "str",
    "changements": ["str"],
    "changements_de_comportement": ["str"],
}

FEW_SHOT_CODE = """def moyenne(l):
    s = 0
    for i in range(len(l)):
        s = s + l[i]
    return s / len(l)"""

FEW_SHOT_ANSWER = {
    "explication": {
        "resume": "La fonction initialise un cumul s à 0, parcourt les positions de la liste, "
                  "ajoute chaque élément à s, puis divise le total par le nombre d'éléments.",
        "intention": "calculer la moyenne arithmétique d'une liste de nombres",
        "details": [{"titre": "moyenne()", "lignes": [1, 5],
                     "texte": "Avec [10, 20, 30], le cumul vaut 10, 30 puis 60 ; résultat 20.0."}],
    },
    "constats": [
        {"type": "probleme_potentiel", "ligne": 5, "certitude": "moyenne",
         "description": "Division par zéro si la liste est vide."},
        {"type": "mauvaise_pratique", "ligne": 1, "certitude": "elevee",
         "description": "Le nom 'l' est ambigu (confusion avec 1)."},
    ],
    "evaluation": {
        "lisibilite": {"note": 5, "commentaire": "Le nom l est peu explicite."},
        "organisation": {"note": 8, "commentaire": "Une seule fonction, une seule responsabilité."},
        "simplicite": {"note": 5, "commentaire": "La boucle indexée peut être remplacée par sum."},
        "maintenabilite": {"note": 4, "commentaire": "Pas de documentation, cas limite non traité."},
    },
    "recommandations": [
        {"priorite": "elevee", "action": "Traiter le cas de la liste vide", "ligne": 5,
         "justification": "Évite une erreur peu explicite.", "reference": None},
        {"priorite": "moyenne", "action": "Renommer 'l' en 'valeurs'", "ligne": 1,
         "justification": "Rôle du paramètre explicite.", "reference": "PEP 8"},
    ],
    "code_ameliore": 'def moyenne(valeurs: list[float]) -> float:\n    """Retourne la moyenne '
                     'arithmétique d\'une liste de nombres.\n\n    Lève ValueError si la liste '
                     'est vide.\n    """\n    if not valeurs:\n        raise ValueError("La liste '
                     'ne doit pas être vide.")\n    return sum(valeurs) / len(valeurs)\n',
    "changements": ["Renommage de l en valeurs", "Boucle remplacée par sum()",
                    "Garde sur la liste vide", "Docstring et annotations"],
    "changements_de_comportement": ["Liste vide : ValueError explicite au lieu de "
                                    "ZeroDivisionError."],
}


COMPACT_SYSTEM = ("Tu es un relecteur de code Python bienveillant et rigoureux. Tu réponds en "
                  "français, uniquement avec un objet JSON valide. Tu ne présentes jamais une "
                  "hypothèse comme une certitude.")

NIVEAU_COURT = {
    "debutant": "débutant : phrases simples, vocabulaire accessible",
    "etudiant": "étudiant : explication claire reliée aux bonnes pratiques",
    "confirme": "développeur confirmé : très synthétique",
    "enseignant": "enseignant : formulation réutilisable en commentaire",
}


def build_compact_prompt(code: str, level: str, findings: list[Finding]) -> list[dict[str, str]]:
    """Prompt court pour petits modèles / exécution sur CPU : le moteur expert a déjà établi
    les constats certains, le LLM se concentre sur l'explication et les hypothèses."""
    known = [f"- l.{f.ligne} : {f.titre}" + (f" ({f.symbole})" if f.symbole else "")
             for f in findings if f.type != "hors_portee"][:8]
    lines = code.rstrip("\n").split("\n")
    if len(lines) > 120:
        lines = lines[:120] + ["# … (suite tronquée)"]
    numbered = "\n".join(f"{i:>3}| {l}" for i, l in enumerate(lines, 1))
    user = (f"Public : {NIVEAU_COURT.get(level, NIVEAU_COURT['etudiant'])}.\n"
            f"Constats déjà établis par les outils (ne pas répéter) :\n"
            f"{chr(10).join(known) or '- aucun'}\n\n"
            f"Code :\n{numbered}\n\n"
            'Réponds avec ce JSON : {"resume": "ce que fait le code, en 2 ou 3 phrases", '
            '"intention": "intention probable, en quelques mots", '
            '"remarques": [{"ligne": 1, "description": "problème potentiel NON listé '
            'ci-dessus", "certitude": "moyenne ou faible"}], '
            '"conseil": "le conseil le plus utile et pourquoi"}')
    return [{"role": "system", "content": COMPACT_SYSTEM}, {"role": "user", "content": user}]


def compact_to_full(data: dict[str, Any]) -> dict[str, Any]:
    """Convertit la réponse compacte vers le schéma complet attendu par la fusion."""
    out: dict[str, Any] = {"explication": {}, "constats": [], "recommandations": []}
    if isinstance(data.get("resume"), str):
        out["explication"]["resume"] = data["resume"]
    if isinstance(data.get("intention"), str):
        out["explication"]["intention"] = data["intention"]
    for r in data.get("remarques") or []:
        if isinstance(r, dict) and r.get("description"):
            out["constats"].append({"type": "probleme_potentiel", "ligne": r.get("ligne", 1),
                                    "description": r["description"],
                                    "certitude": r.get("certitude", "moyenne")})
    conseil = data.get("conseil")
    if isinstance(conseil, str) and conseil.strip():
        first, _, rest = conseil.strip().partition(". ")
        out["recommandations"].append({"priorite": "moyenne", "action": first.rstrip("."),
                                       "justification": rest, "reference": None})
    return out


def _numbered(code: str) -> str:
    return "\n".join(f"{i:>4} | {line}" for i, line in enumerate(code.rstrip("\n").split("\n"), 1))


def build_prompt(code: str, level: str, findings: list[Finding], rules: list[dict[str, Any]],
                 structure: dict[str, Any]) -> dict[str, Any]:
    certain = [f"- ligne {f.ligne} [{f.code}] {f.titre} : {f.description}"
               for f in findings if f.certitude == "elevee" and f.type != "hors_portee"][:25]
    potential = [f"- ligne {f.ligne} [{f.code}] {f.titre} : {f.description}"
                 for f in findings if f.certitude != "elevee"][:15]
    rules_txt = [f"- [{r['source']}] {r['titre']} : {r['contenu']}" for r in rules]
    struct = {
        "fonctions": [f"{f['qualifie']}({', '.join(p['nom'] for p in f['parametres'])})"
                      for f in structure.get("fonctions", [])][:20],
        "classes": [c["nom"] for c in structure.get("classes", [])],
        "imports": sorted({i["module"] for i in structure.get("imports", [])}),
    }
    user = f"""Niveau de l'utilisateur : {level}
Consigne de niveau : {NIVEAU_CONSIGNE.get(level, NIVEAU_CONSIGNE['etudiant'])}

Structure reconnue par l'analyseur syntaxique (ast) :
{json.dumps(struct, ensure_ascii=False)}

Constats déjà vérifiés par l'analyse statique (certains) :
{chr(10).join(certain) or '- aucun'}

Pistes heuristiques à confirmer ou infirmer (non certaines) :
{chr(10).join(potential) or '- aucune'}

Règles de référence utiles (base de connaissances) :
{chr(10).join(rules_txt) or '- aucune'}

Analyse le code ci-dessous et réponds UNIQUEMENT en JSON respectant ce schéma :
{json.dumps(SCHEMA, ensure_ascii=False)}

Code (numéroté) :
{_numbered(code)}"""
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "Niveau de l'utilisateur : debutant\nAnalyse ce code et "
                                    "réponds en JSON.\nCode :\n" + _numbered(FEW_SHOT_CODE)},
        {"role": "assistant", "content": json.dumps(FEW_SHOT_ANSWER, ensure_ascii=False)},
        {"role": "user", "content": user},
    ]
    return {
        "messages": messages,
        "taille_caracteres": sum(len(m["content"]) for m in messages),
        "apercu": user[:2500] + ("…" if len(user) > 2500 else ""),
        "regles": [r["id"] for r in rules],
    }
