"""Métriques objectives du code : taille, commentaires, complexité, indice de maintenabilité."""
from __future__ import annotations

import io
import keyword
import math
import tokenize
from typing import Any

from .preprocess import Preprocessed, cyclomatic_complexity


def _halstead(code: str) -> dict[str, float]:
    operators: dict[str, int] = {}
    operands: dict[str, int] = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            if tok.type == tokenize.OP or (tok.type == tokenize.NAME and keyword.iskeyword(tok.string)):
                operators[tok.string] = operators.get(tok.string, 0) + 1
            elif tok.type in (tokenize.NAME, tokenize.NUMBER, tokenize.STRING):
                operands[tok.string] = operands.get(tok.string, 0) + 1
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    n1, n2 = len(operators), len(operands)
    N1, N2 = sum(operators.values()), sum(operands.values())
    vocabulary = n1 + n2
    length = N1 + N2
    volume = length * math.log2(vocabulary) if vocabulary > 1 else 0.0
    difficulty = (n1 / 2) * (N2 / n2) if n2 else 0.0
    return {"vocabulaire": vocabulary, "longueur": length, "volume": round(volume, 1),
            "difficulte": round(difficulty, 1), "effort": round(volume * difficulty, 1)}


def compute(pre: Preprocessed) -> dict[str, Any]:
    lines = pre.lines
    if lines and lines[-1] == "":
        lines = lines[:-1]
    blank = sum(1 for l in lines if not l.strip())
    comment_only = sum(1 for l in lines if l.strip().startswith("#"))
    docstring_lines = 0
    complexities: list[int] = []
    if pre.tree is not None:
        import ast
        for node in ast.walk(pre.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
                body = getattr(node, "body", [])
                if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                        and isinstance(body[0].value.value, str):
                    docstring_lines += (body[0].end_lineno or body[0].lineno) - body[0].lineno + 1
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                complexities.append(cyclomatic_complexity(node))
    sloc = max(len(lines) - blank - comment_only - docstring_lines, 0)
    hal = _halstead(pre.code)
    cc_total = sum(complexities) if complexities else 1
    if sloc > 0 and hal["volume"] > 0:
        mi = 171 - 5.2 * math.log(hal["volume"]) - 0.23 * cc_total - 16.2 * math.log(sloc)
        mi = max(0.0, min(100.0, mi * 100 / 171))
        # bonus commentaires (formule SEI), plafonné
        ratio = (comment_only + docstring_lines + len(pre.comments) * 0.5) / max(len(lines), 1)
        mi = min(100.0, mi + 50 * math.sin(math.sqrt(2.4 * min(ratio, 1))) * 0.25)
    else:
        mi = 100.0 if sloc == 0 else 50.0
    return {
        "lignes": len(lines),
        "lignes_code": sloc,
        "lignes_vides": blank,
        "commentaires": len(pre.comments),
        "lignes_docstring": docstring_lines,
        "ratio_commentaires": round((len(pre.comments) + docstring_lines) / max(len(lines), 1), 2),
        "complexite_moyenne": round(sum(complexities) / len(complexities), 1) if complexities else 0,
        "complexite_max": max(complexities) if complexities else 0,
        "indice_maintenabilite": round(mi, 1),
        "halstead": hal,
        "nb_fonctions": len(pre.structure.get("fonctions", [])),
        "nb_classes": len(pre.structure.get("classes", [])),
    }
