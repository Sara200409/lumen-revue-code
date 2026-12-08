"""① Prétraitement : validation de l'entrée et lecture structurée du code (module ast).

Le code soumis n'est jamais exécuté : il est seulement analysé syntaxiquement.
"""
from __future__ import annotations

import ast
import builtins
import io
import tokenize
from dataclasses import dataclass, field
from typing import Any

MAX_CHARS = 60_000
MAX_LINES = 2_000

BUILTIN_NAMES = set(dir(builtins))


@dataclass
class Preprocessed:
    code: str
    lines: list[str]
    tree: ast.Module | None
    syntax_error: dict[str, Any] | None
    structure: dict[str, Any] = field(default_factory=dict)
    comments: dict[int, str] = field(default_factory=dict)


class InputError(ValueError):
    """Entrée refusée avant toute analyse (vide, trop longue, binaire)."""


def normalize(code: str) -> str:
    code = code.replace("\r\n", "\n").replace("\r", "\n")
    code = code.lstrip("﻿")
    # Les tabulations restent : leur mélange avec des espaces est un vrai constat.
    return code.rstrip() + "\n"


def validate_input(code: str) -> str:
    if code is None or not code.strip():
        raise InputError("Le code soumis est vide.")
    if "\x00" in code:
        raise InputError("Le contenu soumis semble binaire et non du code Python.")
    if len(code) > MAX_CHARS:
        raise InputError(
            f"Le code dépasse {MAX_CHARS:,} caractères. Découpez-le par fonction ou par classe."
        )
    code = normalize(code)
    if code.count("\n") > MAX_LINES:
        raise InputError(f"Le code dépasse {MAX_LINES} lignes. Découpez-le par module.")
    return code


# --------------------------------------------------------------------------- syntaxe
SYNTAX_HINTS = [
    ("expected ':'", "Il manque probablement les deux-points « : » en fin de ligne "
                     "(après def, if, for, while, class, try…)."),
    ("invalid syntax. Perhaps you forgot a comma", "Il manque probablement une virgule "
                                                   "entre deux éléments."),
    ("was never closed", "Une parenthèse, un crochet ou une accolade ouverte n'est jamais fermée."),
    ("unmatched", "Une parenthèse, un crochet ou une accolade fermante n'a pas d'ouvrante "
                  "correspondante."),
    ("unexpected indent", "Cette ligne est plus indentée que le bloc auquel elle appartient."),
    ("expected an indented block", "Un bloc (après def, if, for…) doit contenir au moins une "
                                   "instruction indentée."),
    ("unindent does not match", "L'indentation de cette ligne ne correspond à aucun niveau "
                                "précédent."),
    ("inconsistent use of tabs", "Tabulations et espaces sont mélangés dans l'indentation."),
    ("unterminated string", "Une chaîne de caractères n'est pas refermée par son guillemet."),
    ("unterminated triple-quoted", "Une chaîne entre triples guillemets n'est jamais refermée."),
    ("cannot assign to", "On ne peut pas affecter une valeur à cette expression "
                         "(peut-être « = » au lieu de « == » ?)."),
    ("Maybe you meant '==' or ':='", "Dans une condition, la comparaison s'écrit « == » "
                                     "et non « = »."),
    ("Missing parentheses in call to 'print'", "En Python 3, print est une fonction : "
                                               "print(...) avec des parenthèses."),
    ("'return' outside function", "return ne peut apparaître qu'à l'intérieur d'une fonction."),
    ("invalid character", "Un caractère non valide en Python est présent (guillemet "
                          "typographique, symbole copié depuis un document ?)."),
    ("invalid decimal literal", "Un nombre est collé à des lettres : un nom de variable "
                                "ne peut pas commencer par un chiffre."),
]


def explain_syntax_error(msg: str) -> str:
    for needle, hint in SYNTAX_HINTS:
        if needle.lower() in msg.lower():
            return hint
    return "Le code ne respecte pas la grammaire de Python à cet endroit."


def parse(code: str) -> tuple[ast.Module | None, dict[str, Any] | None]:
    try:
        return ast.parse(code, type_comments=False), None
    except (SyntaxError, ValueError) as exc:  # ValueError : octets nuls, etc.
        line = getattr(exc, "lineno", None) or 1
        col = getattr(exc, "offset", None) or 1
        msg = getattr(exc, "msg", str(exc))
        return None, {
            "ligne": line,
            "fin_ligne": getattr(exc, "end_lineno", None) or line,
            "colonne": col,
            "message": msg,
            "explication": explain_syntax_error(msg),
            "type": type(exc).__name__,
        }


def extract_comments(code: str) -> dict[int, str]:
    comments: dict[int, str] = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            if tok.type == tokenize.COMMENT:
                comments[tok.start[0]] = tok.string
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return comments


# --------------------------------------------------------------------------- structure
def cyclomatic_complexity(node: ast.AST) -> int:
    """Complexité cyclomatique de McCabe (approximation standard)."""
    score = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp,
                              ast.ExceptHandler, ast.With, ast.AsyncWith, ast.Assert)):
            score += 1 if not isinstance(child, (ast.With, ast.AsyncWith)) else 0
        elif isinstance(child, ast.BoolOp):
            score += len(child.values) - 1
        elif isinstance(child, ast.comprehension):
            score += 1 + len(child.ifs)
        elif isinstance(child, ast.match_case):
            score += 1
    return score


def max_nesting(node: ast.AST, depth: int = 0) -> int:
    nested_types = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With,
                    ast.AsyncWith, ast.Match)
    best = depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        d = depth + 1 if isinstance(child, nested_types) else depth
        best = max(best, max_nesting(child, d))
    return best


def _arg_names(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[dict[str, Any]]:
    a = fn.args
    positional = a.posonlyargs + a.args
    defaults = [None] * (len(positional) - len(a.defaults)) + list(a.defaults)
    out = []
    for arg, default in zip(positional, defaults):
        out.append({
            "nom": arg.arg,
            "annotation": ast.unparse(arg.annotation) if arg.annotation else None,
            "defaut": ast.unparse(default) if default is not None else None,
        })
    if a.vararg:
        out.append({"nom": "*" + a.vararg.arg, "annotation": None, "defaut": None})
    for arg, default in zip(a.kwonlyargs, a.kw_defaults):
        out.append({
            "nom": arg.arg,
            "annotation": ast.unparse(arg.annotation) if arg.annotation else None,
            "defaut": ast.unparse(default) if default is not None else None,
        })
    if a.kwarg:
        out.append({"nom": "**" + a.kwarg.arg, "annotation": None, "defaut": None})
    return out


def _count(node: ast.AST, types: tuple[type, ...]) -> int:
    return sum(1 for n in ast.walk(node) if isinstance(n, types))


def _is_recursive(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for n in ast.walk(fn):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == fn.name:
            return True
    return False


def describe_function(fn: ast.FunctionDef | ast.AsyncFunctionDef, owner: str | None = None
                      ) -> dict[str, Any]:
    end = getattr(fn, "end_lineno", fn.lineno)
    return {
        "nom": fn.name,
        "qualifie": f"{owner}.{fn.name}" if owner else fn.name,
        "classe": owner,
        "ligne": fn.lineno,
        "fin_ligne": end,
        "nb_lignes": end - fn.lineno + 1,
        "parametres": _arg_names(fn),
        "retour": ast.unparse(fn.returns) if fn.returns else None,
        "docstring": ast.get_docstring(fn),
        "async": isinstance(fn, ast.AsyncFunctionDef),
        "decorateurs": [ast.unparse(d) for d in fn.decorator_list],
        "complexite": cyclomatic_complexity(fn),
        "imbrication": max_nesting(fn),
        "boucles": _count(fn, (ast.For, ast.AsyncFor, ast.While)),
        "conditions": _count(fn, (ast.If, ast.IfExp)),
        "returns": _count(fn, (ast.Return,)),
        "recursive": _is_recursive(fn),
        "appels": sorted({
            ast.unparse(n.func) for n in ast.walk(fn)
            if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))
        })[:20],
    }


def extract_structure(tree: ast.Module) -> dict[str, Any]:
    functions: list[dict[str, Any]] = []
    classes: list[dict[str, Any]] = []
    imports: list[dict[str, Any]] = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(describe_function(node))
        elif isinstance(node, ast.ClassDef):
            methods = [describe_function(m, node.name) for m in node.body
                       if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            classes.append({
                "nom": node.name,
                "ligne": node.lineno,
                "fin_ligne": getattr(node, "end_lineno", node.lineno),
                "bases": [ast.unparse(b) for b in node.bases],
                "docstring": ast.get_docstring(node),
                "methodes": methods,
                "attributs": sorted({
                    t.attr for m in ast.walk(node) if isinstance(m, ast.Assign)
                    for t in m.targets
                    if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name)
                    and t.value.id == "self"
                }),
                "dataclass": any("dataclass" in ast.unparse(d) for d in node.decorator_list),
            })
            functions.extend(methods)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append({"module": alias.name, "alias": alias.asname,
                                "ligne": node.lineno, "noms": []})
        elif isinstance(node, ast.ImportFrom):
            imports.append({"module": node.module or ".", "alias": None, "ligne": node.lineno,
                            "noms": [a.name for a in node.names]})

    top_level_statements = [
        n for n in tree.body
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                              ast.Import, ast.ImportFrom))
        and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
                 and isinstance(n.value.value, str))
    ]
    has_main_guard = any(
        isinstance(n, ast.If) and "__name__" in ast.unparse(n.test) for n in tree.body
    )

    return {
        "fonctions": functions,
        "classes": classes,
        "imports": imports,
        "boucles": _count(tree, (ast.For, ast.AsyncFor, ast.While)),
        "conditions": _count(tree, (ast.If, ast.IfExp)),
        "try": _count(tree, (ast.Try,)),
        "comprehensions": _count(tree, (ast.ListComp, ast.SetComp, ast.DictComp,
                                        ast.GeneratorExp)),
        "lambdas": _count(tree, (ast.Lambda,)),
        "returns": _count(tree, (ast.Return,)),
        "appels": _count(tree, (ast.Call,)),
        "instructions_module": len(top_level_statements),
        "garde_main": has_main_guard,
        "docstring_module": ast.get_docstring(tree),
    }


def preprocess(code: str) -> Preprocessed:
    code = validate_input(code)
    tree, err = parse(code)
    pre = Preprocessed(code=code, lines=code.split("\n"), tree=tree, syntax_error=err,
                       comments=extract_comments(code))
    # Même forme qu'un module vide en cas d'erreur de syntaxe : l'interface n'a pas à le deviner.
    pre.structure = extract_structure(tree if tree is not None else ast.Module(body=[], type_ignores=[]))
    return pre
