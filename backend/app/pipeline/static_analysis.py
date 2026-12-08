"""② Analyse statique : constats déterministes (certains) et heuristiques (potentiels).

Deux sources complémentaires :
* un analyseur AST maison, dont chaque règle est expliquée en français ;
* Ruff (s'il est installé), pour des règles supplémentaires comme les noms non définis.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from collections import defaultdict
from functools import lru_cache
from typing import Iterable

from .findings import (ERREUR, HORS_PORTEE, MAUVAISE_PRATIQUE, PROBLEME_POTENTIEL, Finding)
from .preprocess import Preprocessed

AMBIGUOUS = {"l", "O", "I"}
SHORT_OK = {"x", "y", "z", "n", "m", "i", "j", "k", "a", "b", "c", "e", "f", "_", "t", "p", "q",
            "r", "s", "w", "h", "v", "u", "d"}
SHADOWABLE = {"list", "dict", "str", "int", "float", "set", "tuple", "sum", "max", "min", "len",
              "id", "input", "type", "filter", "map", "range", "sorted", "object", "format",
              "open", "print", "iter", "next", "all", "any", "bytes", "hash", "dir", "vars", "zip",
              "round", "abs", "bool", "slice", "pow", "compile", "reversed", "help", "exec",
              "eval"}
SNAKE = re.compile(r"^_{0,2}[a-z][a-z0-9_]*_{0,2}$")
CAPWORDS = re.compile(r"^_?[A-Z][A-Za-z0-9]*$")

MAX_LINE = 79
MAX_COMPLEXITY = 10
MAX_NESTING = 3
MAX_FUNC_LINES = 50
MAX_ARGS = 5

FuncNode = ast.FunctionDef | ast.AsyncFunctionDef


# --------------------------------------------------------------------------- helpers
def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    parents: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    return parents


def _loaded_names(node: ast.AST) -> set[str]:
    names: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Load, ast.Del)):
            names.add(n.id)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            # Noms cités dans __all__ ou dans des annotations sous forme de chaîne.
            if n.value.isidentifier():
                names.add(n.value)
    return names


def _stored_names(target: ast.AST) -> Iterable[ast.Name]:
    for n in ast.walk(target):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            yield n


def _is_len_call(node: ast.AST) -> str | None:
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "len" and len(node.args) == 1):
        return ast.unparse(node.args[0])
    return None


def _functions(tree: ast.AST) -> list[FuncNode]:
    return [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _own_nodes(fn: FuncNode) -> Iterable[ast.AST]:
    """Parcourt le corps d'une fonction sans descendre dans les fonctions imbriquées."""
    stack = list(fn.body)
    while stack:
        node = stack.pop()
        yield node
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                                      ast.Lambda)):
                stack.append(child)


def _param_names(fn: FuncNode) -> list[str]:
    a = fn.args
    names = [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs]
    if a.vararg:
        names.append(a.vararg.arg)
    if a.kwarg:
        names.append(a.kwarg.arg)
    return names


def _guards_against_empty(fn: FuncNode, name: str, before_line: int) -> bool:
    """Vrai si la fonction teste la vacuité de `name` (ou intercepte l'erreur) avant la ligne."""
    for node in _own_nodes(fn):
        if isinstance(node, (ast.If, ast.While, ast.Assert, ast.IfExp)) and \
                getattr(node, "lineno", 10**9) <= before_line:
            test = ast.unparse(node.test)
            if re.search(rf"\b{re.escape(name)}\b", test):
                return True
        if isinstance(node, ast.Try):
            for h in node.handlers:
                t = ast.unparse(h.type) if h.type else ""
                if not h.type or any(e in t for e in ("ZeroDivisionError", "IndexError",
                                                       "ArithmeticError", "Exception",
                                                       "LookupError")):
                    if node.lineno <= before_line <= (node.end_lineno or before_line):
                        return True
    return False


def _always_exits(stmts: list[ast.stmt]) -> bool:
    if not stmts:
        return False
    last = stmts[-1]
    if isinstance(last, (ast.Return, ast.Raise)):
        return True
    if isinstance(last, ast.If):
        return _always_exits(last.body) and _always_exits(last.orelse)
    if isinstance(last, ast.While) and isinstance(last.test, ast.Constant) and last.test.value:
        return not any(isinstance(n, ast.Break) for n in ast.walk(last))
    if isinstance(last, ast.Try):
        return (_always_exits(last.body + last.orelse) or _always_exits(last.finalbody)) and \
            all(_always_exits(h.body) for h in last.handlers)
    if isinstance(last, (ast.With, ast.AsyncWith)):
        return _always_exits(last.body)
    if isinstance(last, ast.Match):
        return all(_always_exits(c.body) for c in last.cases)
    if isinstance(last, ast.Expr) and isinstance(last.value, ast.Call):
        f = ast.unparse(last.value.func)
        return f in ("sys.exit", "exit", "quit", "os._exit")
    return False


# --------------------------------------------------------------------------- analyseur
class Analyzer:
    def __init__(self, pre: Preprocessed):
        self.pre = pre
        self.tree = pre.tree
        self.findings: list[Finding] = []
        self.parents = _parents(self.tree) if self.tree else {}

    def add(self, **kw) -> None:
        self.findings.append(Finding(**kw))

    # ------------------------------------------------------------------ orchestration
    def run(self) -> list[Finding]:
        if self.pre.syntax_error:
            e = self.pre.syntax_error
            self.add(code="E999", type=ERREUR, titre="Erreur de syntaxe",
                     description=f"{e['explication']} (message de Python : « {e['message']} »)",
                     ligne=e["ligne"], fin_ligne=e["fin_ligne"], colonne=e["colonne"],
                     certitude="elevee", severite="critique", source="analyseur_syntaxique",
                     critere="fiabilite")
            self.check_lines()
            return self.findings
        for check in (self.check_imports, self.check_names, self.check_functions,
                      self.check_classes, self.check_exceptions, self.check_comparisons,
                      self.check_loops, self.check_calls, self.check_unreachable,
                      self.check_misc, self.check_potential, self.check_lines,
                      self.check_external):
            check()
        return self.findings

    # ------------------------------------------------------------------ importations
    def check_imports(self) -> None:
        loaded = _loaded_names(self.tree)
        attr_roots = {
            ast.unparse(n).split(".")[0] for n in ast.walk(self.tree) if isinstance(n, ast.Attribute)
        }
        used = loaded | attr_roots
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ImportFrom) and node.module == "__future__":
                continue
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    if alias.name == "*":
                        self.add(code="F403", type=MAUVAISE_PRATIQUE,
                                 titre="Importation avec joker",
                                 description=f"« from {node.module} import * » importe des noms "
                                             "inconnus dans l'espace de noms courant.",
                                 ligne=node.lineno, severite="majeure", critere="maintenabilite",
                                 symbole=node.module)
                        continue
                    bound = alias.asname or alias.name.split(".")[0]
                    if bound not in used:
                        self.add(code="F401", type=MAUVAISE_PRATIQUE,
                                 titre="Importation inutilisée",
                                 description=f"« {alias.name} » est importé mais jamais utilisé.",
                                 ligne=node.lineno, severite="mineure", critere="maintenabilite",
                                 symbole=bound)

    # ------------------------------------------------------------------ noms
    def check_names(self) -> None:
        seen_ambiguous: set[tuple[int, str]] = set()
        seen_shadow: set[tuple[int, str]] = set()

        def scope_id(node: ast.AST) -> int:
            p = self.parents.get(node)
            while p is not None and not isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                       ast.ClassDef, ast.Module)):
                p = self.parents.get(p)
            return id(p)

        def report(name: str, line: int, node: ast.AST, is_param: bool) -> None:
            sid = scope_id(node)
            if name in AMBIGUOUS and (sid, name) not in seen_ambiguous:
                seen_ambiguous.add((sid, name))
                lookalike = "1 (un)" if name in ("l", "I") else "0 (zéro)"
                self.add(code="E741", type=MAUVAISE_PRATIQUE, titre="Nom de variable ambigu",
                         description=f"Le nom « {name} » est ambigu : il se confond facilement "
                                     f"avec le chiffre {lookalike}.",
                         ligne=line, severite="mineure", critere="lisibilite", symbole=name,
                         extra={"parametre": is_param})
            if name in SHADOWABLE and (sid, name) not in seen_shadow:
                seen_shadow.add((sid, name))
                self.add(code="A002" if is_param else "A001", type=MAUVAISE_PRATIQUE,
                         titre="Nom qui masque une fonction intégrée",
                         description=f"« {name} » masque la fonction intégrée {name}() "
                                     "dans cette portée.",
                         ligne=line, severite="majeure", critere="fiabilite", symbole=name,
                         extra={"parametre": is_param})

        for node in ast.walk(self.tree):
            if isinstance(node, ast.arg):
                report(node.arg, node.lineno, node, True)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                report(node.id, node.lineno, node, False)

        for fn in _functions(self.tree):
            for arg in fn.args.args + fn.args.kwonlyargs:
                n = arg.arg
                if len(n) == 1 and n not in SHORT_OK and n not in AMBIGUOUS:
                    self.add(code="NOM-COURT", type=MAUVAISE_PRATIQUE,
                             titre="Paramètre peu descriptif",
                             description=f"Le paramètre « {n} » de {fn.name}() ne dit pas ce "
                                         "qu'il représente.",
                             ligne=arg.lineno, severite="info", critere="lisibilite", symbole=n,
                             certitude="moyenne")

    # ------------------------------------------------------------------ fonctions
    def check_functions(self) -> None:
        for fn in _functions(self.tree):
            name = fn.name
            is_method = isinstance(self.parents.get(fn), ast.ClassDef)
            if not name.startswith("__") and not SNAKE.match(name) and not (
                    is_method and re.match(r"^(setUp|tearDown|visit_|test)", name)):
                self.add(code="N802", type=MAUVAISE_PRATIQUE, titre="Nom de fonction non conforme",
                         description=f"« {name} » n'est pas en snake_case (ex. : "
                                     f"{_to_snake(name)}).",
                         ligne=fn.lineno, severite="mineure", critere="conventions", symbole=name,
                         extra={"suggestion": _to_snake(name)})
            public = not name.startswith("_")
            length = (fn.end_lineno or fn.lineno) - fn.lineno + 1
            if public and ast.get_docstring(fn) is None:
                self.add(code="D103", type=MAUVAISE_PRATIQUE, titre="Fonction non documentée",
                         description=f"{name}() n'a pas de docstring décrivant son rôle, ses "
                                     "paramètres et son résultat.",
                         ligne=fn.lineno, severite="mineure" if length > 3 else "info",
                         critere="maintenabilite", symbole=name)
            params = [a for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs
                      if a.arg not in ("self", "cls")]
            missing = [a.arg for a in params if a.annotation is None]
            if public and (missing or (fn.returns is None and name != "__init__")):
                self.add(code="ANN001", type=MAUVAISE_PRATIQUE, titre="Annotations de types "
                                                                      "absentes",
                         description=f"La signature de {name}() n'indique pas les types "
                                     + (f"des paramètres ({', '.join(missing)})" if missing
                                        else "") + (" ni " if missing and fn.returns is None
                                                    else "")
                                     + ("du résultat" if fn.returns is None else "") + ".",
                         ligne=fn.lineno, severite="info", critere="maintenabilite",
                         symbole=name, certitude="elevee")
            from .preprocess import cyclomatic_complexity, max_nesting
            cc = cyclomatic_complexity(fn)
            if cc > MAX_COMPLEXITY:
                self.add(code="C901", type=MAUVAISE_PRATIQUE, titre="Complexité élevée",
                         description=f"{name}() a une complexité cyclomatique de {cc} (seuil "
                                     f"recommandé : {MAX_COMPLEXITY}).",
                         ligne=fn.lineno, fin_ligne=fn.end_lineno, severite="majeure",
                         critere="simplicite", symbole=name, extra={"valeur": cc})
            depth = max_nesting(fn)
            if depth > MAX_NESTING:
                self.add(code="IMBRICATION", type=MAUVAISE_PRATIQUE,
                         titre="Imbrication profonde",
                         description=f"{name}() imbrique les blocs sur {depth} niveaux.",
                         ligne=fn.lineno, fin_ligne=fn.end_lineno, severite="mineure",
                         critere="simplicite", symbole=name, extra={"valeur": depth})
            if length > MAX_FUNC_LINES:
                self.add(code="FONCTION-LONGUE", type=MAUVAISE_PRATIQUE,
                         titre="Fonction trop longue",
                         description=f"{name}() s'étend sur {length} lignes "
                                     f"(repère : {MAX_FUNC_LINES}).",
                         ligne=fn.lineno, fin_ligne=fn.end_lineno, severite="mineure",
                         critere="organisation", symbole=name, extra={"valeur": length})
            if len(params) > MAX_ARGS:
                self.add(code="PLR0913", type=MAUVAISE_PRATIQUE, titre="Trop de paramètres",
                         description=f"{name}() reçoit {len(params)} paramètres "
                                     f"(repère : {MAX_ARGS}).",
                         ligne=fn.lineno, severite="mineure", critere="organisation",
                         symbole=name)
            # Valeurs par défaut mutables
            a = fn.args
            positional = a.posonlyargs + a.args
            pairs = list(zip(positional[len(positional) - len(a.defaults):], a.defaults)) + \
                [(k, d) for k, d in zip(a.kwonlyargs, a.kw_defaults) if d is not None]
            for arg, default in pairs:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)) or (
                        isinstance(default, ast.Call) and isinstance(default.func, ast.Name)
                        and default.func.id in ("list", "dict", "set")):
                    self.add(code="B006", type=MAUVAISE_PRATIQUE,
                             titre="Valeur par défaut mutable",
                             description=f"Le paramètre « {arg.arg} » a pour valeur par défaut "
                                         f"{ast.unparse(default)}, partagée entre tous les appels.",
                             ligne=default.lineno, severite="majeure", critere="fiabilite",
                             symbole=arg.arg)
            # Variables locales inutilisées
            self._unused_locals(fn)
            # Retours incohérents
            returns = [n for n in _own_nodes(fn) if isinstance(n, ast.Return)]
            with_value = [r for r in returns if r.value is not None and not (
                isinstance(r.value, ast.Constant) and r.value.value is None)]
            bare = [r for r in returns if r.value is None]
            if with_value and not isinstance(fn, ast.AsyncFunctionDef) and \
                    not any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in _own_nodes(fn)):
                falls_off = not _always_exits(fn.body)
                if bare or falls_off:
                    self.add(code="RET-INCOHERENT", type=PROBLEME_POTENTIEL,
                             titre="Retours incohérents",
                             description=f"{name}() renvoie une valeur sur certains chemins, mais "
                                         "None implicitement sur d'autres"
                                         + (" (la fin de la fonction peut être atteinte sans "
                                            "return)." if falls_off else "."),
                             ligne=(bare[0].lineno if bare else fn.end_lineno or fn.lineno),
                             severite="majeure", critere="fiabilite", certitude="moyenne",
                             symbole=name)
            # global
            for node in _own_nodes(fn):
                if isinstance(node, ast.Global):
                    for g in node.names:
                        self.add(code="PLW0603", type=MAUVAISE_PRATIQUE,
                                 titre="Utilisation de global",
                                 description=f"{name}() modifie la variable globale « {g} ».",
                                 ligne=node.lineno, severite="majeure", critere="organisation",
                                 symbole=g)

    def _unused_locals(self, fn: FuncNode) -> None:
        loaded = set()
        for n in ast.walk(fn):
            if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Load, ast.Del)):
                loaded.add(n.id)
        declared = {g for n in ast.walk(fn) if isinstance(n, (ast.Global, ast.Nonlocal))
                    for g in n.names}
        has_locals_call = any(isinstance(n, ast.Call) and ast.unparse(n.func) in
                              ("locals", "vars") for n in ast.walk(fn))
        if has_locals_call:
            return
        reported: set[str] = set()
        for node in _own_nodes(fn):
            targets: list[ast.AST] = []
            if isinstance(node, ast.Assign):
                targets = [t for t in node.targets if isinstance(t, ast.Name)]
            elif isinstance(node, ast.AnnAssign) and node.value is not None and \
                    isinstance(node.target, ast.Name):
                targets = [node.target]
            for t in targets:
                n = t.id
                if n.startswith("_") or n in loaded or n in declared or n in reported:
                    continue
                reported.add(n)
                self.add(code="F841", type=MAUVAISE_PRATIQUE, titre="Variable inutilisée",
                         description=f"« {n} » est affectée dans {fn.name}() mais jamais lue.",
                         ligne=t.lineno, severite="mineure", critere="maintenabilite",
                         symbole=n)

    # ------------------------------------------------------------------ classes
    def check_classes(self) -> None:
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ClassDef):
                if not CAPWORDS.match(node.name):
                    self.add(code="N801", type=MAUVAISE_PRATIQUE,
                             titre="Nom de classe non conforme",
                             description=f"« {node.name} » ne suit pas la convention CapWords.",
                             ligne=node.lineno, severite="mineure", critere="conventions",
                             symbole=node.name)
                if not node.name.startswith("_") and ast.get_docstring(node) is None:
                    self.add(code="D101", type=MAUVAISE_PRATIQUE, titre="Classe non documentée",
                             description=f"La classe {node.name} n'a pas de docstring.",
                             ligne=node.lineno, severite="mineure", critere="maintenabilite",
                             symbole=node.name)

    # ------------------------------------------------------------------ exceptions
    def check_exceptions(self) -> None:
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.ExceptHandler):
                continue
            only_pass = all(isinstance(s, (ast.Pass, ast.Continue)) or (
                isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)) for s in node.body)
            reraises = any(isinstance(s, ast.Raise) for s in ast.walk(node))
            if node.type is None:
                self.add(code="E722", type=MAUVAISE_PRATIQUE, titre="Clause except nue",
                         description="« except: » intercepte toutes les exceptions, y compris "
                                     "KeyboardInterrupt et SystemExit.",
                         ligne=node.lineno, severite="majeure", critere="fiabilite")
            elif ast.unparse(node.type) in ("Exception", "BaseException") and not reraises \
                    and not only_pass:
                self.add(code="BLE001", type=MAUVAISE_PRATIQUE,
                         titre="Exception trop générale",
                         description=f"« except {ast.unparse(node.type)} » traite de la même "
                                     "façon des erreurs de natures très différentes.",
                         ligne=node.lineno, severite="mineure", critere="fiabilite",
                         certitude="moyenne")
            if only_pass:
                self.add(code="S110", type=MAUVAISE_PRATIQUE,
                         titre="Exception ignorée silencieusement",
                         description="Le bloc except ne fait rien : l'erreur disparaît sans "
                                     "aucune trace.",
                         ligne=node.lineno, severite="majeure", critere="fiabilite")

    # ------------------------------------------------------------------ comparaisons
    def check_comparisons(self) -> None:
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Compare):
                continue
            left = node.left
            for op, right in zip(node.ops, node.comparators):
                if isinstance(op, (ast.Eq, ast.NotEq)):
                    for side in (left, right):
                        if isinstance(side, ast.Constant) and side.value is None:
                            self.add(code="E711", type=MAUVAISE_PRATIQUE,
                                     titre="Comparaison à None avec ==",
                                     description=f"« {ast.unparse(node)} » : utiliser "
                                                 f"« {'is' if isinstance(op, ast.Eq) else 'is not'}"
                                                 " None ».",
                                     ligne=node.lineno, severite="mineure",
                                     critere="conventions")
                            break
                        if isinstance(side, ast.Constant) and isinstance(side.value, bool):
                            self.add(code="E712", type=MAUVAISE_PRATIQUE,
                                     titre="Comparaison à True/False",
                                     description=f"« {ast.unparse(node)} » : la condition est "
                                                 "déjà booléenne.",
                                     ligne=node.lineno, severite="mineure",
                                     critere="conventions")
                            break
                    if any(isinstance(s, ast.Call) and isinstance(s.func, ast.Name)
                           and s.func.id == "type" for s in (left, right)):
                        self.add(code="E721", type=MAUVAISE_PRATIQUE,
                                 titre="Comparaison de types",
                                 description=f"« {ast.unparse(node)} » : préférer isinstance().",
                                 ligne=node.lineno, severite="mineure", critere="conventions")
                    seq = _is_len_call(left)
                    if seq and isinstance(right, ast.Constant) and right.value == 0:
                        self.add(code="LEN-COMPARE", type=MAUVAISE_PRATIQUE,
                                 titre="Test de vacuité via len()",
                                 description=f"« {ast.unparse(node)} » peut s'écrire "
                                             f"« {'not ' if isinstance(op, ast.Eq) else ''}"
                                             f"{seq} ».",
                                 ligne=node.lineno, severite="info", critere="conventions",
                                 symbole=seq)
                if isinstance(op, (ast.Is, ast.IsNot)):
                    for side in (left, right):
                        if isinstance(side, ast.Constant) and side.value not in (None, True,
                                                                                  False, ...):
                            self.add(code="F632", type=ERREUR,
                                     titre="« is » utilisé avec un littéral",
                                     description=f"« {ast.unparse(node)} » compare l'identité "
                                                 "et non la valeur : le résultat n'est pas "
                                                 "fiable.",
                                     ligne=node.lineno, severite="majeure", critere="fiabilite")
                            break
                left = right

    # ------------------------------------------------------------------ boucles
    def check_loops(self) -> None:
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.For, ast.AsyncFor)):
                it = node.iter
                if (isinstance(it, ast.Call) and isinstance(it.func, ast.Name)
                        and it.func.id == "range" and len(it.args) == 1):
                    seq = _is_len_call(it.args[0])
                    if seq and isinstance(node.target, ast.Name):
                        self.add(code="SIM-RANGE-LEN", type=MAUVAISE_PRATIQUE,
                                 titre="Boucle sur les indices",
                                 description=f"La boucle parcourt range(len({seq})) au lieu des "
                                             f"éléments de {seq} : construction peu idiomatique.",
                                 ligne=node.lineno, severite="mineure", critere="simplicite",
                                 symbole=seq, extra={"indice": node.target.id})
                # Modification de la séquence parcourue
                if isinstance(it, ast.Name):
                    for sub in ast.walk(node):
                        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and \
                                isinstance(sub.func.value, ast.Name) and \
                                sub.func.value.id == it.id and \
                                sub.func.attr in ("remove", "append", "pop", "insert", "clear",
                                                  "extend"):
                            self.add(code="MODIF-ITERATION", type=PROBLEME_POTENTIEL,
                                     titre="Liste modifiée pendant son parcours",
                                     description=f"{it.id}.{sub.func.attr}() est appelé pendant "
                                                 f"qu'on parcourt {it.id} : des éléments peuvent "
                                                 "être sautés ou la boucle ne jamais finir.",
                                     ligne=sub.lineno, severite="majeure", critere="fiabilite",
                                     certitude="elevee" if sub.func.attr in ("remove", "pop")
                                     else "moyenne", symbole=it.id)
                            break
            if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and \
                    node.test.value:
                if not self._loop_can_exit(node):
                    self.add(code="BOUCLE-INFINIE", type=PROBLEME_POTENTIEL,
                             titre="Boucle infinie",
                             description="while True sans break, return, raise ni sys.exit : "
                                         "la boucle ne se termine jamais.",
                             ligne=node.lineno, severite="critique", critere="fiabilite",
                             certitude="elevee")
        self._accumulators()

    def _loop_can_exit(self, loop: ast.While) -> bool:
        stack = list(loop.body)
        while stack:
            n = stack.pop()
            if isinstance(n, (ast.Return, ast.Raise)):
                return True
            if isinstance(n, ast.Break):
                return True
            if isinstance(n, ast.Call) and ast.unparse(n.func) in ("sys.exit", "exit", "quit",
                                                                  "os._exit"):
                return True
            for child in ast.iter_child_nodes(n):
                # un break dans une boucle imbriquée ne sort pas de celle-ci
                if isinstance(child, ast.Break) and isinstance(n, (ast.For, ast.While)):
                    continue
                if isinstance(child, (ast.For, ast.While, ast.AsyncFor)):
                    stack.extend(c for c in ast.walk(child) if isinstance(c, (ast.Return,
                                                                              ast.Raise)))
                    continue
                if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                    stack.append(child)
        return False

    def _accumulators(self) -> None:
        """Repère « total = 0 » suivi d'une boucle qui ne fait qu'additionner."""
        for node in ast.walk(self.tree):
            body = getattr(node, "body", None)
            if not isinstance(body, list):
                continue
            for prev, cur in zip(body, body[1:]):
                if not (isinstance(prev, ast.Assign) and len(prev.targets) == 1
                        and isinstance(prev.targets[0], ast.Name)
                        and isinstance(prev.value, ast.Constant) and prev.value.value == 0
                        and isinstance(cur, ast.For) and len(cur.body) == 1 and not cur.orelse):
                    continue
                acc = prev.targets[0].id
                stmt = cur.body[0]
                added = None
                if isinstance(stmt, ast.AugAssign) and isinstance(stmt.op, ast.Add) and \
                        isinstance(stmt.target, ast.Name) and stmt.target.id == acc:
                    added = stmt.value
                elif isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and \
                        isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == acc and \
                        isinstance(stmt.value, ast.BinOp) and isinstance(stmt.value.op, ast.Add):
                    l, r = stmt.value.left, stmt.value.right
                    if isinstance(l, ast.Name) and l.id == acc:
                        added = r
                    elif isinstance(r, ast.Name) and r.id == acc:
                        added = l
                if added is None or acc in ast.unparse(added):
                    continue
                self.add(code="ACCUMULATEUR", type=MAUVAISE_PRATIQUE,
                         titre="Boucle d'accumulation manuelle",
                         description=f"« {acc} » est initialisé à 0 puis cumulé dans une boucle : "
                                     "c'est exactement ce que fait sum().",
                         ligne=prev.lineno, fin_ligne=cur.end_lineno, severite="info",
                         critere="simplicite", symbole=acc, certitude="elevee")

    # ------------------------------------------------------------------ appels
    def check_calls(self) -> None:
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Call):
                continue
            fname = ast.unparse(node.func)
            if fname in ("eval", "exec"):
                self.add(code="S307", type=MAUVAISE_PRATIQUE, titre=f"Utilisation de {fname}()",
                         description=f"{fname}() exécute du code arbitraire : dangereux si "
                                     "l'argument provient d'une saisie ou d'un fichier.",
                         ligne=node.lineno, severite="critique", critere="fiabilite",
                         symbole=fname)
            if fname == "open":
                parent = self.parents.get(node)
                if not isinstance(parent, ast.withitem):
                    self.add(code="SIM115", type=MAUVAISE_PRATIQUE,
                             titre="Fichier ouvert sans with",
                             description="open() est appelé hors d'un bloc with : la fermeture "
                                         "du fichier n'est pas garantie.",
                             ligne=node.lineno, severite="mineure", critere="fiabilite")
            if fname in ("int", "float") and node.args and isinstance(node.args[0], ast.Call) \
                    and ast.unparse(node.args[0].func) == "input":
                if not self._inside_try(node, ("ValueError", "Exception")):
                    self.add(code="INPUT-CONVERSION", type=PROBLEME_POTENTIEL,
                             titre="Saisie convertie sans validation",
                             description=f"{fname}(input(...)) lève ValueError si la saisie "
                                         "n'est pas un nombre.",
                             ligne=node.lineno, severite="majeure", critere="fiabilite",
                             certitude="moyenne")

    def _inside_try(self, node: ast.AST, names: tuple[str, ...]) -> bool:
        p = self.parents.get(node)
        while p is not None:
            if isinstance(p, ast.Try):
                for h in p.handlers:
                    if h.type is None or any(n in ast.unparse(h.type) for n in names):
                        return True
            p = self.parents.get(p)
        return False

    # ------------------------------------------------------------------ code mort
    def check_unreachable(self) -> None:
        for node in ast.walk(self.tree):
            for field in ("body", "orelse", "finalbody"):
                stmts = getattr(node, field, None)
                if not isinstance(stmts, list):
                    continue
                for i, s in enumerate(stmts[:-1]):
                    if isinstance(s, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
                        nxt = stmts[i + 1]
                        kw = {ast.Return: "return", ast.Raise: "raise", ast.Break: "break",
                              ast.Continue: "continue"}[type(s)]
                        self.add(code="CODE-INACCESSIBLE", type=MAUVAISE_PRATIQUE,
                                 titre="Code inaccessible",
                                 description=f"Les instructions après « {kw} » (ligne "
                                             f"{s.lineno}) ne seront jamais exécutées.",
                                 ligne=nxt.lineno, fin_ligne=stmts[-1].end_lineno,
                                 severite="majeure", critere="fiabilite")
                        break

    # ------------------------------------------------------------------ divers
    def check_misc(self) -> None:
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Assert) and isinstance(node.test, ast.Tuple) and \
                    node.test.elts:
                self.add(code="F631", type=ERREUR, titre="assert toujours vrai",
                         description="assert porte sur un tuple non vide : il ne peut jamais "
                                     "échouer.",
                         ligne=node.lineno, severite="critique", critere="fiabilite")
            if isinstance(node, ast.If) and len(node.body) == 1 and len(node.orelse) == 1:
                a, b = node.body[0], node.orelse[0]
                if isinstance(a, ast.Return) and isinstance(b, ast.Return) and \
                        isinstance(a.value, ast.Constant) and isinstance(b.value, ast.Constant) \
                        and {a.value.value, b.value.value} == {True, False} and \
                        isinstance(a.value.value, bool):
                    self.add(code="SIM103", type=MAUVAISE_PRATIQUE,
                             titre="Retour booléen superflu",
                             description=f"« if {ast.unparse(node.test)}: return "
                                         f"{a.value.value} else: return {b.value.value} » peut "
                                         "s'écrire en une seule instruction return.",
                             ligne=node.lineno, fin_ligne=node.end_lineno, severite="info",
                             critere="simplicite")
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and any(
                    isinstance(s, ast.Call) and isinstance(s.func, ast.Name)
                    and s.func.id == "str" for s in (node.left, node.right)) and not isinstance(
                    self.parents.get(node), ast.BinOp):
                self.add(code="CONCAT-STR", type=MAUVAISE_PRATIQUE,
                         titre="Concaténation avec str()",
                         description="La chaîne est construite par concaténation : une f-string "
                                     "serait plus lisible.",
                         ligne=node.lineno, severite="info", critere="lisibilite",
                         certitude="moyenne")
            for field in ("body", "orelse"):
                stmts = getattr(node, field, None)
                if isinstance(stmts, list):
                    for a, b in zip(stmts, stmts[1:]):
                        if a.lineno == b.lineno:
                            self.add(code="E702", type=MAUVAISE_PRATIQUE,
                                     titre="Plusieurs instructions sur une ligne",
                                     description="Plusieurs instructions partagent la même ligne.",
                                     ligne=b.lineno, severite="info", critere="lisibilite")

    # ------------------------------------------------------------------ problèmes potentiels
    def check_potential(self) -> None:
        for fn in _functions(self.tree):
            params = set(_param_names(fn))
            reported: set[tuple[str, str]] = set()
            for node in _own_nodes(fn):
                if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div, ast.FloorDiv,
                                                                       ast.Mod)):
                    seq = _is_len_call(node.right)
                    if seq and ("DIV-LEN", seq) not in reported and \
                            not _guards_against_empty(fn, seq, node.lineno):
                        reported.add(("DIV-LEN", seq))
                        self.add(code="DIV-LEN", type=PROBLEME_POTENTIEL,
                                 titre="Division par zéro possible",
                                 description=f"Si {seq} est vide, len({seq}) vaut 0 et la "
                                             "division lève ZeroDivisionError. La gravité dépend "
                                             f"de l'intention : une séquence vide est-elle un cas "
                                             "admis ?",
                                 ligne=node.lineno, severite="majeure", critere="fiabilite",
                                 certitude="moyenne", symbole=seq)
                    elif isinstance(node.right, ast.Name) and node.right.id in params and \
                            ("DIV-PARAM", node.right.id) not in reported and \
                            not _guards_against_empty(fn, node.right.id, node.lineno):
                        reported.add(("DIV-PARAM", node.right.id))
                        self.add(code="DIV-LEN", type=PROBLEME_POTENTIEL,
                                 titre="Division par un paramètre non vérifié",
                                 description=f"Si « {node.right.id} » vaut 0, la division lève "
                                             "ZeroDivisionError.",
                                 ligne=node.lineno, severite="mineure", critere="fiabilite",
                                 certitude="faible", symbole=node.right.id,
                                 extra={"diviseur": True})
                if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and \
                        node.value.id in params and isinstance(node.ctx, ast.Load):
                    sl = node.slice
                    idx = sl.value if isinstance(sl, ast.Constant) else (
                        -sl.operand.value if isinstance(sl, ast.UnaryOp) and
                        isinstance(sl.operand, ast.Constant) else None)
                    name = node.value.id
                    if idx in (0, -1) and ("INDEX", name) not in reported and \
                            not _guards_against_empty(fn, name, node.lineno):
                        reported.add(("INDEX", name))
                        self.add(code="INDEX-VIDE", type=PROBLEME_POTENTIEL,
                                 titre="Accès à un élément sans vérification",
                                 description=f"{ast.unparse(node)} lève IndexError si "
                                             f"« {name} » est vide.",
                                 ligne=node.lineno, severite="majeure", critere="fiabilite",
                                 certitude="moyenne", symbole=name)

    # ------------------------------------------------------------------ lignes
    def check_lines(self) -> None:
        long_lines = [i for i, l in enumerate(self.pre.lines, 1) if len(l) > MAX_LINE]
        if long_lines:
            self.add(code="E501", type=MAUVAISE_PRATIQUE, titre="Lignes trop longues",
                     description=f"{len(long_lines)} ligne(s) dépassent {MAX_LINE} caractères "
                                 f"(lignes {', '.join(map(str, long_lines[:8]))}"
                                 f"{'…' if len(long_lines) > 8 else ''}).",
                     ligne=long_lines[0], severite="info", critere="conventions",
                     extra={"lignes": long_lines})
        trailing = [i for i, l in enumerate(self.pre.lines, 1) if l != l.rstrip()]
        if trailing:
            self.add(code="W291", type=MAUVAISE_PRATIQUE, titre="Espaces en fin de ligne",
                     description=f"{len(trailing)} ligne(s) se terminent par des espaces "
                                 "invisibles.",
                     ligne=trailing[0], severite="info", critere="conventions",
                     extra={"lignes": trailing})
        tabs = [i for i, l in enumerate(self.pre.lines, 1) if l.startswith("\t")]
        if tabs and not self.pre.syntax_error:
            self.add(code="W191", type=MAUVAISE_PRATIQUE, titre="Indentation par tabulations",
                     description="PEP 8 recommande 4 espaces par niveau d'indentation.",
                     ligne=tabs[0], severite="info", critere="conventions")

    # ------------------------------------------------------------------ hors portée
    def check_external(self) -> None:
        stdlib = getattr(sys, "stdlib_module_names", set())
        external = sorted({
            imp["module"].split(".")[0] for imp in self.pre.structure.get("imports", [])
            if imp["module"] and imp["module"] != "." and
            imp["module"].split(".")[0] not in stdlib
        })
        io_calls = sorted({
            ast.unparse(n.func) for n in ast.walk(self.tree) if isinstance(n, ast.Call)
            and ast.unparse(n.func) in ("open", "input", "requests.get", "requests.post",
                                        "urllib.request.urlopen")
        })
        if external or io_calls:
            parts = []
            if external:
                parts.append("modules externes : " + ", ".join(external))
            if io_calls:
                parts.append("entrées/sorties : " + ", ".join(f"{c}()" for c in io_calls))
            first = next((imp["ligne"] for imp in self.pre.structure.get("imports", [])
                          if imp["module"].split(".")[0] in external), 1)
            self.add(code="HORS-PORTEE", type=HORS_PORTEE,
                     titre="Comportement dépendant d'éléments externes",
                     description="Une partie du comportement dépend d'éléments absents du code "
                                 f"soumis ({' ; '.join(parts)}). Ils ne peuvent pas être évalués "
                                 "complètement.",
                     ligne=first, severite="info", critere="fiabilite", certitude="faible",
                     extra={"modules": external, "entrees_sorties": io_calls})


def _to_snake(name: str) -> str:
    s = re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", name)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    return s.lower()


# --------------------------------------------------------------------------- Ruff
RUFF_SELECT = ["F821", "F811", "F541", "F601", "F823", "B007", "B008", "B011", "B018", "B023",
               "E731", "SIM102", "SIM108", "SIM110", "SIM118", "SIM201", "SIM300", "C400",
               "C401", "C402", "C403", "C404", "C408", "C416", "C419", "UP031", "UP032",
               "RET505", "RET506", "PERF401", "PLR1714", "PLW0120", "PLW2901", "PIE790"]

RUFF_FR: dict[str, tuple[str, str, str, str]] = {
    # code: (titre, type, critere, severite)
    "F821": ("Nom non défini", ERREUR, "fiabilite", "critique"),
    "F823": ("Variable locale utilisée avant affectation", ERREUR, "fiabilite", "critique"),
    "F811": ("Redéfinition d'un nom inutilisé", MAUVAISE_PRATIQUE, "maintenabilite", "mineure"),
    "F541": ("f-string sans champ à remplacer", MAUVAISE_PRATIQUE, "simplicite", "info"),
    "F601": ("Clé de dictionnaire répétée", ERREUR, "fiabilite", "majeure"),
    "B007": ("Variable de boucle inutilisée", MAUVAISE_PRATIQUE, "lisibilite", "info"),
    "B008": ("Appel de fonction dans une valeur par défaut", MAUVAISE_PRATIQUE, "fiabilite",
             "majeure"),
    "B011": ("assert False (désactivé avec -O)", MAUVAISE_PRATIQUE, "fiabilite", "mineure"),
    "B018": ("Expression sans effet", MAUVAISE_PRATIQUE, "fiabilite", "mineure"),
    "B023": ("Variable de boucle capturée par une fonction", PROBLEME_POTENTIEL, "fiabilite",
             "majeure"),
    "E731": ("Lambda affectée à une variable", MAUVAISE_PRATIQUE, "conventions", "info"),
    "SIM102": ("Conditions imbriquées fusionnables", MAUVAISE_PRATIQUE, "simplicite", "info"),
    "SIM108": ("Expression conditionnelle possible", MAUVAISE_PRATIQUE, "simplicite", "info"),
    "SIM110": ("Boucle remplaçable par any()/all()", MAUVAISE_PRATIQUE, "simplicite", "mineure"),
    "SIM118": ("Utiliser « clé in dict »", MAUVAISE_PRATIQUE, "simplicite", "info"),
    "SIM201": ("Négation d'égalité à simplifier", MAUVAISE_PRATIQUE, "simplicite", "info"),
    "SIM300": ("Comparaison « Yoda »", MAUVAISE_PRATIQUE, "lisibilite", "info"),
    "UP031": ("Formatage % à moderniser", MAUVAISE_PRATIQUE, "conventions", "info"),
    "UP032": ("Utiliser une f-string", MAUVAISE_PRATIQUE, "conventions", "info"),
    "RET505": ("else superflu après return", MAUVAISE_PRATIQUE, "simplicite", "info"),
    "RET506": ("else superflu après raise", MAUVAISE_PRATIQUE, "simplicite", "info"),
    "PERF401": ("Compréhension de liste possible", MAUVAISE_PRATIQUE, "simplicite", "mineure"),
    "PLR1714": ("Comparaisons multiples fusionnables avec in", MAUVAISE_PRATIQUE, "simplicite",
                "info"),
    "PLW0120": ("else de boucle sans break", MAUVAISE_PRATIQUE, "fiabilite", "mineure"),
    "PLW2901": ("Variable de boucle écrasée", MAUVAISE_PRATIQUE, "lisibilite", "mineure"),
    "PIE790": ("pass superflu", MAUVAISE_PRATIQUE, "simplicite", "info"),
}


@lru_cache(maxsize=1)
def _ruff_bin() -> tuple[str | None, str | None]:
    try:
        from ruff.__main__ import find_ruff_bin  # type: ignore[import-not-found]
        binary = str(find_ruff_bin())
        version = subprocess.run([binary, "--version"], capture_output=True, text=True,
                                 timeout=10).stdout.strip() or None
        return binary, version
    except (ImportError, OSError, FileNotFoundError, subprocess.SubprocessError):
        return None, None


def run_ruff(code: str) -> tuple[list[Finding], str | None]:
    """Lance Ruff sur stdin. Renvoie (constats, version) ; ([], None) si indisponible."""
    binary, version = _ruff_bin()
    if binary is None:
        return [], None
    cmd = [binary, "check", "--isolated", "--no-cache",
           "--output-format", "json", "--select", ",".join(RUFF_SELECT),
           "--target-version", "py311", "--stdin-filename", "soumission.py", "-"]
    try:
        proc = subprocess.run(cmd, input=code, capture_output=True, text=True, timeout=15,
                              encoding="utf-8")
    except (OSError, subprocess.SubprocessError):
        return [], None
    try:
        items = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError:
        return [], version
    out: list[Finding] = []
    for it in items:
        code_id = it.get("code") or "RUFF"
        titre, typ, crit, sev = RUFF_FR.get(code_id, (it.get("message", code_id),
                                                       MAUVAISE_PRATIQUE, "conventions", "info"))
        sym = re.search(r"`([^`]+)`", it.get("message", ""))
        desc = it.get("message", "")
        if code_id == "F821" and sym:
            desc = f"« {sym.group(1)} » n'est ni défini ni importé : NameError à l'exécution."
        out.append(Finding(code=code_id, type=typ, titre=titre,
                           description=desc + ("" if code_id == "F821" else
                                               f" (règle Ruff {code_id})"),
                           ligne=it["location"]["row"], fin_ligne=it["end_location"]["row"],
                           colonne=it["location"]["column"], severite=sev, critere=crit,
                           source="ruff", symbole=sym.group(1) if sym else None,
                           extra={"url": it.get("url")}))
    return out, version


# --------------------------------------------------------------------------- point d'entrée
def analyze(pre: Preprocessed, use_ruff: bool = True) -> tuple[list[Finding], dict]:
    findings = Analyzer(pre).run()
    meta = {"ruff": None, "regles_ast": True}
    if use_ruff and not pre.syntax_error:
        ruff_findings, version = run_ruff(pre.code)
        meta["ruff"] = version
        existing = {(f.code, f.ligne) for f in findings}
        findings.extend(f for f in ruff_findings if (f.code, f.ligne) not in existing)
    # dédoublonnage (même code, même ligne, même symbole)
    uniq: dict[tuple, Finding] = {}
    for f in findings:
        uniq.setdefault((f.code, f.ligne, f.symbole), f)
    findings = sorted(uniq.values(), key=lambda f: (f.ligne, f.code))
    counts: dict[str, int] = defaultdict(int)
    for i, f in enumerate(findings, 1):
        f.id = f"C{i}"
        counts[f.type] += 1
    meta["compte"] = dict(counts)
    return findings, meta
