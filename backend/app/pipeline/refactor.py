"""F8 — Version améliorée produite par transformations de l'arbre syntaxique.

Chaque transformation est ciblée, justifiée par un constat, et signale si elle modifie le
comportement observable. Les blocs de premier niveau non modifiés sont recopiés tels quels
(commentaires compris).
"""
from __future__ import annotations

import ast
import copy
import re
from dataclasses import dataclass, field
from typing import Any

from .explainer import infer_intention
from .findings import Finding
from .tracer import _usage

FuncNode = ast.FunctionDef | ast.AsyncFunctionDef

BUILTIN_RENAMES = {
    "list": "elements", "dict": "dictionnaire", "str": "texte", "sum": "total",
    "max": "maximum", "min": "minimum", "id": "identifiant", "input": "saisie",
    "type": "type_", "len": "longueur", "filter": "filtre", "map": "correspondance",
    "range": "intervalle", "sorted": "tries", "format": "format_", "open": "ouvert",
    "print": "afficher", "iter": "iterateur", "next": "suivant", "all": "tous",
    "any": "au_moins_un", "hash": "empreinte", "zip": "paires", "round": "arrondi",
    "abs": "absolu", "bool": "booleen", "set": "ensemble", "tuple": "n_uplet", "int": "entier",
    "float": "reel", "object": "objet", "bytes": "octets", "dir": "dossier",
    "vars": "variables", "slice": "tranche", "pow": "puissance", "reversed": "inverse",
    "help": "aide", "exec": "executer", "eval": "evaluer", "compile": "compiler",
}
SINGULAR = {"valeurs": "valeur", "values": "value", "nombres": "nombre", "notes": "note",
            "elements": "element", "items": "item", "mots": "mot", "words": "word",
            "numbers": "number", "nums": "num", "prix": "prix_unitaire", "lignes": "ligne",
            "lines": "line", "noms": "nom", "names": "name", "scores": "score"}
INF_TO_3RD = {"lire": "Lit", "produire": "Produit", "résoudre": "Résout",
              "convertir": "Convertit", "réaliser": "Réalise", "dialoguer": "Dialogue",
              "nettoyer": "Nettoie", "effectuer": "Effectue", "réunir": "Réunit"}


@dataclass
class Change:
    description: str
    lignes: list[int]
    constat: str | None = None
    comportement: str | None = None  # description du changement de comportement, s'il y en a

    def to_dict(self) -> dict[str, Any]:
        return {"description": self.description, "lignes": self.lignes,
                "constat": self.constat, "comportement": self.comportement}


@dataclass
class RefactorResult:
    code: str | None
    changes: list[Change] = field(default_factory=list)
    applied_codes: set[str] = field(default_factory=set)

    @property
    def behaviour_changes(self) -> list[str]:
        return [ch.comportement for ch in self.changes if ch.comportement]


# --------------------------------------------------------------------------- utilitaires
def _names_in(node: ast.AST) -> set[str]:
    names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
    names |= {a.arg for a in ast.walk(node) if isinstance(a, ast.arg)}
    return names


def _fresh(base: str, taken: set[str]) -> str:
    name = base
    i = 2
    while name in taken or name in BUILTIN_RENAMES:
        name = f"{base}_{i}" if not base.endswith("_") else f"{base}{i}"
        i += 1
    taken.add(name)
    return name


def _singular(name: str) -> str:
    if name in SINGULAR:
        return SINGULAR[name]
    if name.endswith("s") and len(name) > 3:
        return name[:-1]
    return "element"


def _body_start(fn: FuncNode) -> int:
    """Indice de la première instruction après la docstring."""
    if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(fn.body[0].value, ast.Constant) \
            and isinstance(fn.body[0].value.value, str):
        return 1
    return 0


def _rename_in(node: ast.AST, old: str, new: str) -> None:
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and n.id == old:
            n.id = new
        elif isinstance(n, ast.arg) and n.arg == old:
            n.arg = new
        elif isinstance(n, ast.keyword) and n.arg == old and False:
            n.arg = new


def _semantic_name(fn: FuncNode, old: str, is_param: bool) -> str:
    uses = _usage(fn, old)
    src = ast.unparse(fn)
    if "str" in uses:
        return "texte"
    if "dict" in uses:
        return "dictionnaire"
    if "seq" in uses:
        return "valeurs" if (f"sum({old})" in src or "/ len(" in src or re.search(
            rf"{old}\[\w+\] *[+\-*/]|[+\-*/] *{old}\[", src)) else "elements"
    if "int" in uses:
        return "nombre"
    if not is_param:
        # variable de boucle : `for l in lignes` → ligne
        for n in ast.walk(fn):
            if isinstance(n, ast.For) and isinstance(n.target, ast.Name) and n.target.id == old \
                    and isinstance(n.iter, ast.Name):
                return _singular(n.iter.id)
    return {"l": "valeurs" if is_param else "valeur", "O": "objet", "I": "indice"}.get(old,
                                                                                    "valeur")


# --------------------------------------------------------------------------- transformations
class Refactorer:
    def __init__(self, tree: ast.Module, findings: list[Finding]):
        self.orig = tree
        self.tree = copy.deepcopy(tree)
        self.findings = findings
        self.codes = {f.code for f in findings}
        self.changes: list[Change] = []
        self.applied: set[str] = set()

    def note(self, description: str, lignes: list[int], code: str | None = None,
             comportement: str | None = None) -> None:
        self.changes.append(Change(description, sorted(set(lignes)), code, comportement))
        if code:
            self.applied.add(code)

    def findings_for(self, code: str) -> list[Finding]:
        return [f for f in self.findings if f.code == code]

    # ------------------------------------------------------------------ importations
    def unused_imports(self) -> None:
        unused = {f.symbole for f in self.findings_for("F401")}
        if not unused:
            return
        new_body = []
        for node in self.tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                kept = [a for a in node.names if (a.asname or a.name.split(".")[0]) not in unused]
                removed = [a for a in node.names if a not in kept]
                if removed:
                    self.note("Suppression de l'importation inutilisée "
                              + ", ".join(f"« {a.name} »" for a in removed), [node.lineno], "F401")
                if not kept:
                    continue
                node.names = kept
            new_body.append(node)
        self.tree.body = new_body

    # ------------------------------------------------------------------ renommages
    def renames(self, fn: FuncNode) -> None:
        taken = _names_in(fn) | {n.name for n in self.tree.body
                                 if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        params = {a.arg for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs}
        candidates: list[tuple[str, str]] = []
        for f in self.findings:
            if f.code in ("E741", "A001", "A002") and f.symbole and \
                    fn.lineno <= f.ligne <= (fn.end_lineno or fn.lineno):
                candidates.append((f.code, f.symbole))
        done: set[str] = set()
        for code, old in candidates:
            if old in done or old not in taken:
                continue
            done.add(old)
            is_param = old in params
            base = _semantic_name(fn, old, is_param) if code == "E741" else BUILTIN_RENAMES.get(
                old, old + "_")
            new = _fresh(base, taken)
            _rename_in(fn, old, new)
            lines = sorted({n.lineno for n in ast.walk(fn) if isinstance(n, (ast.Name, ast.arg))
                            and getattr(n, "id", getattr(n, "arg", None)) == new})
            why = "nom ambigu" if code == "E741" else "masquait la fonction intégrée " + old + "()"
            self.note(f"Renommage de « {old} » en « {new} » dans {fn.name}() ({why})", lines[:6],
                      code, f"Le paramètre « {old} » de {fn.name}() s'appelle désormais "
                            f"« {new} » : les appels qui utilisent l'argument nommé {old}=… "
                            "doivent être mis à jour." if is_param else None)

    # ------------------------------------------------------------------ boucles
    def range_len_loops(self, fn: FuncNode) -> None:
        for node in list(ast.walk(fn)):
            if not (isinstance(node, ast.For) and isinstance(node.target, ast.Name)
                    and isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name)
                    and node.iter.func.id == "range" and len(node.iter.args) == 1
                    and isinstance(node.iter.args[0], ast.Call)
                    and ast.unparse(node.iter.args[0].func) == "len"
                    and isinstance(node.iter.args[0].args[0], ast.Name)):
                continue
            idx = node.target.id
            seq = node.iter.args[0].args[0].id
            subs, other_uses, unsafe = [], 0, False
            for n in ast.walk(ast.Module(body=node.body, type_ignores=[])):
                if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and \
                        n.value.id == seq and isinstance(n.slice, ast.Name) and n.slice.id == idx:
                    if not isinstance(n.ctx, ast.Load):
                        unsafe = True
                    subs.append(n)
                elif isinstance(n, ast.Name) and n.id == seq and isinstance(n.ctx, ast.Store):
                    unsafe = True
                elif isinstance(n, ast.Name) and n.id == idx:
                    other_uses += 1
                elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and \
                        isinstance(n.func.value, ast.Name) and n.func.value.id == seq:
                    unsafe = True
            other_uses -= len(subs)  # chaque X[i] contient lui-même un Name i
            if unsafe or not subs:
                continue
            taken = _names_in(fn)
            elem = _fresh(_singular(seq), taken)
            for s in subs:
                s.__class__ = ast.Name
                s.__dict__.clear()
                s.id, s.ctx = elem, ast.Load()
            line = node.lineno
            if other_uses <= 0:
                node.target = ast.Name(id=elem, ctx=ast.Store())
                node.iter = ast.Name(id=seq, ctx=ast.Load())
                self.note(f"Boucle « for {idx} in range(len({seq})) » remplacée par un parcours "
                          f"direct « for {elem} in {seq} »", [line], "SIM-RANGE-LEN")
            else:
                node.target = ast.Tuple(elts=[ast.Name(id=idx, ctx=ast.Store()),
                                              ast.Name(id=elem, ctx=ast.Store())],
                                        ctx=ast.Store())
                node.iter = ast.Call(func=ast.Name(id="enumerate", ctx=ast.Load()),
                                     args=[ast.Name(id=seq, ctx=ast.Load())], keywords=[])
                self.note(f"Boucle sur les indices remplacée par enumerate({seq})", [line],
                          "SIM-RANGE-LEN")

    def accumulators(self, fn: FuncNode) -> None:
        def process(body: list[ast.stmt]) -> list[ast.stmt]:
            out: list[ast.stmt] = []
            i = 0
            while i < len(body):
                prev = body[i]
                cur = body[i + 1] if i + 1 < len(body) else None
                replaced = False
                if (cur is not None and isinstance(prev, ast.Assign) and len(prev.targets) == 1
                        and isinstance(prev.targets[0], ast.Name)
                        and isinstance(prev.value, ast.Constant) and prev.value.value == 0
                        and not isinstance(prev.value.value, bool)
                        and isinstance(cur, ast.For) and isinstance(cur.target, ast.Name)
                        and len(cur.body) == 1 and not cur.orelse):
                    acc, tgt = prev.targets[0].id, cur.target.id
                    st = cur.body[0]
                    added = None
                    if isinstance(st, ast.AugAssign) and isinstance(st.op, ast.Add) and \
                            isinstance(st.target, ast.Name) and st.target.id == acc:
                        added = st.value
                    elif isinstance(st, ast.Assign) and len(st.targets) == 1 and \
                            isinstance(st.targets[0], ast.Name) and st.targets[0].id == acc and \
                            isinstance(st.value, ast.BinOp) and isinstance(st.value.op, ast.Add):
                        if isinstance(st.value.left, ast.Name) and st.value.left.id == acc:
                            added = st.value.right
                        elif isinstance(st.value.right, ast.Name) and st.value.right.id == acc:
                            added = st.value.left
                    if added is not None and acc not in _names_in(added):
                        if isinstance(added, ast.Name) and added.id == tgt:
                            arg: ast.expr = cur.iter
                        else:
                            arg = ast.GeneratorExp(elt=added, generators=[ast.comprehension(
                                target=cur.target, iter=cur.iter, ifs=[], is_async=0)])
                        new = ast.Assign(targets=[ast.Name(id=acc, ctx=ast.Store())],
                                         value=ast.Call(func=ast.Name(id="sum", ctx=ast.Load()),
                                                        args=[arg], keywords=[]),
                                         lineno=prev.lineno)
                        out.append(new)
                        self.note(f"Boucle d'accumulation dans « {acc} » remplacée par sum()",
                                  [prev.lineno, cur.lineno], "ACCUMULATEUR",
                                  None if (isinstance(prev.value.value, float) or True) else None)
                        i += 2
                        replaced = True
                if not replaced:
                    for fld in ("body", "orelse", "finalbody"):
                        if isinstance(getattr(prev, fld, None), list) and \
                                not isinstance(prev, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                      ast.ClassDef)):
                            setattr(prev, fld, process(getattr(prev, fld)))
                    out.append(prev)
                    i += 1
            return out

        fn.body = process(fn.body)
        self._inline_returns(fn)

    def _inline_returns(self, fn: FuncNode) -> None:
        """`total = sum(x)` immédiatement suivi de `return total / n` → `return sum(x) / n`."""
        body = fn.body
        for i in range(len(body) - 1):
            a, b = body[i], body[i + 1]
            if not (isinstance(a, ast.Assign) and len(a.targets) == 1 and
                    isinstance(a.targets[0], ast.Name) and isinstance(b, ast.Return) and
                    b.value is not None and isinstance(a.value, ast.Call) and
                    ast.unparse(a.value.func) == "sum"):
                continue
            name = a.targets[0].id
            uses = [n for n in ast.walk(b.value) if isinstance(n, ast.Name) and n.id == name]
            elsewhere = [n for s in body[:i] + body[i + 2:] for n in ast.walk(s)
                         if isinstance(n, ast.Name) and n.id == name]
            if len(uses) == 1 and not elsewhere:
                class Sub(ast.NodeTransformer):
                    def visit_Name(self, node: ast.Name) -> ast.AST:
                        return a.value if node.id == name else node
                b.value = Sub().visit(b.value)
                del body[i]
                self.note(f"Variable intermédiaire « {name} » intégrée directement dans le "
                          "return", [b.lineno])
                return

    # ------------------------------------------------------------------ cas limites
    def empty_guards(self, fn: FuncNode) -> list[str]:
        params = [a.arg for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs]
        guarded: list[str] = []
        fn_range = (fn.lineno, fn.end_lineno or fn.lineno)
        for f in self.findings:
            if f.code not in ("DIV-LEN", "INDEX-VIDE") or f.extra.get("diviseur"):
                continue
            if not (fn_range[0] <= f.ligne <= fn_range[1]):
                continue
            # le paramètre a pu être renommé : on retrouve son nom actuel par position
            orig_fn = next((n for n in ast.walk(self.orig)
                            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                            and n.lineno == fn.lineno), None)
            if orig_fn is None:
                continue
            orig_params = [a.arg for a in orig_fn.args.posonlyargs + orig_fn.args.args +
                           orig_fn.args.kwonlyargs]
            if f.symbole not in orig_params:
                continue
            name = params[orig_params.index(f.symbole)]
            if name in guarded:
                continue
            guarded.append(name)
            kind = "liste" if "valeur" in name or "liste" in name or name.endswith("s") \
                else "séquence"
            msg = f"La {kind} ne doit pas être vide." if len(params) == 1 else \
                f"La {kind} « {name} » ne doit pas être vide."
            guard = ast.parse(f"if not {name}:\n    raise ValueError({msg!r})").body[0]
            fn.body.insert(_body_start(fn), guard)
            err = "ZeroDivisionError" if f.code == "DIV-LEN" else "IndexError"
            self.note(f"Ajout d'une garde : ValueError explicite si « {name} » est vide",
                      [f.ligne], f.code,
                      f"Pour une {kind} vide, l'erreur {err} peu explicite est remplacée par "
                      "ValueError avec un message clair — choix à valider selon l'intention "
                      "(une valeur par défaut serait une autre option).")
        return guarded

    def mutable_defaults(self, fn: FuncNode) -> None:
        a = fn.args
        positional = a.posonlyargs + a.args
        pairs = list(zip(positional[len(positional) - len(a.defaults):],
                         range(len(a.defaults))))
        inserts = []
        for arg, i in pairs:
            d = a.defaults[i]
            if isinstance(d, (ast.List, ast.Dict, ast.Set)) or (
                    isinstance(d, ast.Call) and isinstance(d.func, ast.Name)
                    and d.func.id in ("list", "dict", "set") and not d.args):
                a.defaults[i] = ast.Constant(value=None)
                inserts.append(ast.parse(f"if {arg.arg} is None:\n    {arg.arg} = "
                                         f"{ast.unparse(d)}").body[0])
                self.note(f"Valeur par défaut mutable de « {arg.arg} » remplacée par None",
                          [fn.lineno], "B006",
                          f"Chaque appel de {fn.name}() sans « {arg.arg} » reçoit désormais un "
                          "objet neuf au lieu d'un objet partagé entre les appels.")
        for ins in reversed(inserts):
            fn.body.insert(_body_start(fn), ins)

    # ------------------------------------------------------------------ expressions
    def simplify_tests(self) -> None:
        refactorer = self

        def simplify(test: ast.expr) -> ast.expr:
            if isinstance(test, ast.BoolOp):
                test.values = [simplify(v) for v in test.values]
                return test
            if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
                test.operand = simplify(test.operand)
                return test
            if not (isinstance(test, ast.Compare) and len(test.ops) == 1):
                return test
            op, right, left = test.ops[0], test.comparators[0], test.left
            line = test.lineno
            if isinstance(right, ast.Constant) and isinstance(right.value, bool) and \
                    isinstance(op, (ast.Eq, ast.NotEq)):
                positive = (right.value is True) == isinstance(op, ast.Eq)
                refactorer.note(f"Comparaison « {ast.unparse(test)} » simplifiée", [line], "E712")
                return left if positive else ast.UnaryOp(op=ast.Not(), operand=left)
            seq = left.args[0] if (isinstance(left, ast.Call) and isinstance(left.func, ast.Name)
                                   and left.func.id == "len" and len(left.args) == 1) else None
            if seq is not None and isinstance(right, ast.Constant) and right.value == 0:
                if isinstance(op, ast.Eq):
                    refactorer.note(f"« {ast.unparse(test)} » remplacé par « not "
                                    f"{ast.unparse(seq)} »", [line], "LEN-COMPARE")
                    return ast.UnaryOp(op=ast.Not(), operand=seq)
                if isinstance(op, (ast.NotEq, ast.Gt)):
                    refactorer.note(f"« {ast.unparse(test)} » remplacé par « {ast.unparse(seq)} »",
                                    [line], "LEN-COMPARE")
                    return seq
            return test

        class T(ast.NodeTransformer):
            def visit_Compare(self, node: ast.Compare) -> ast.AST:
                self.generic_visit(node)
                if len(node.ops) == 1:
                    op, right = node.ops[0], node.comparators[0]
                    if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(right, ast.Constant) \
                            and right.value is None:
                        node.ops = [ast.Is() if isinstance(op, ast.Eq) else ast.IsNot()]
                        refactorer.note(f"Comparaison à None corrigée en « {ast.unparse(node)} »",
                                        [node.lineno], "E711")
                    elif isinstance(op, (ast.Eq, ast.NotEq)) and \
                            isinstance(node.left, ast.Call) and \
                            isinstance(node.left.func, ast.Name) and node.left.func.id == "type" \
                            and len(node.left.args) == 1:
                        new = ast.Call(func=ast.Name(id="isinstance", ctx=ast.Load()),
                                       args=[node.left.args[0], right], keywords=[])
                        refactorer.note("type(...) == ... remplacé par isinstance()",
                                        [node.lineno], "E721",
                                        "isinstance() accepte aussi les sous-classes.")
                        return new if isinstance(op, ast.Eq) else ast.UnaryOp(op=ast.Not(),
                                                                              operand=new)
                return node

            def visit_If(self, node: ast.If) -> ast.AST:
                self.generic_visit(node)
                node.test = simplify(node.test)
                return node

            def visit_While(self, node: ast.While) -> ast.AST:
                self.generic_visit(node)
                node.test = simplify(node.test)
                return node

            def visit_ExceptHandler(self, node: ast.ExceptHandler) -> ast.AST:
                self.generic_visit(node)
                if node.type is None:
                    node.type = ast.Name(id="Exception", ctx=ast.Load())
                    refactorer.note("« except: » remplacé par « except Exception: »",
                                    [node.lineno], "E722",
                                    "KeyboardInterrupt et SystemExit ne sont plus interceptées : "
                                    "le programme redevient interruptible (Ctrl+C).")
                return node

            def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
                self.generic_visit(node)
                return refactorer._fstring(node) or node

        self.tree = T().visit(self.tree)

    def _fstring(self, node: ast.BinOp) -> ast.AST | None:
        parts: list[ast.expr] = []

        def flatten(n: ast.expr) -> bool:
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
                return flatten(n.left) and flatten(n.right)
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                parts.append(n)
                return True
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "str" \
                    and len(n.args) == 1 and not n.keywords:
                parts.append(ast.FormattedValue(value=n.args[0], conversion=-1, format_spec=None))
                return True
            return False

        if not flatten(node) or not any(isinstance(p, ast.FormattedValue) for p in parts) or \
                not any(isinstance(p, ast.Constant) for p in parts):
            return None
        values: list[ast.expr] = []
        for p in parts:
            if isinstance(p, ast.Constant) and values and isinstance(values[-1], ast.Constant):
                values[-1] = ast.Constant(value=values[-1].value + p.value)
            else:
                values.append(p)
        self.note("Concaténation avec str() convertie en f-string", [node.lineno], "CONCAT-STR")
        return ast.JoinedStr(values=values)

    def needless_bool(self) -> None:
        refactorer = self

        class T(ast.NodeTransformer):
            def visit_If(self, node: ast.If) -> ast.AST:
                self.generic_visit(node)
                if len(node.body) == 1 and len(node.orelse) == 1:
                    a, b = node.body[0], node.orelse[0]
                    if isinstance(a, ast.Return) and isinstance(b, ast.Return) and \
                            isinstance(a.value, ast.Constant) and \
                            isinstance(b.value, ast.Constant) and \
                            isinstance(a.value.value, bool) and \
                            {a.value.value, b.value.value} == {True, False}:
                        test = node.test
                        if a.value.value is False:
                            test = ast.UnaryOp(op=ast.Not(), operand=test)
                        elif not isinstance(test, (ast.Compare, ast.BoolOp, ast.UnaryOp)):
                            test = ast.Call(func=ast.Name(id="bool", ctx=ast.Load()),
                                            args=[test], keywords=[])
                        refactorer.note("if/else renvoyant True/False remplacé par un return "
                                        "direct de la condition", [node.lineno], "SIM103")
                        return ast.Return(value=test, lineno=node.lineno)
                return node

        self.tree = T().visit(self.tree)

    # ------------------------------------------------------------------ documentation, types
    def docstring(self, fn: FuncNode, orig_fn: FuncNode, guards: list[str]) -> None:
        if fn.name.startswith("_") or ast.get_docstring(fn) is not None:
            return
        if "D103" not in self.codes:
            return
        intention, _ = infer_intention(orig_fn)
        intention = re.sub(r"\s*\(d'après le nom [^)]*\)", "", intention).strip()
        verb, _, rest = intention.partition(" ")
        if verb in INF_TO_3RD:
            verb3 = INF_TO_3RD[verb]
        elif verb.endswith("er"):
            verb3 = verb[:-1].capitalize()
        elif verb.endswith("ir"):
            verb3 = verb[:-1].capitalize() + "t"
        else:
            verb3 = verb.capitalize()
        first = f"{verb3} {rest}".strip().rstrip(".") + "."
        if first.startswith("Calcule") and re.search(r"moyenne|somme|factorielle|médiane", first):
            first = "Retourne" + first[len("Calcule"):]
        lines = [first]
        if guards:
            lines += ["", "Lève ValueError si " + " ou ".join(f"« {g} »" for g in guards)
                      + (" est vide." if len(guards) == 1 else " sont vides.")
                      if len(fn.args.args) > 1 else "Lève ValueError si la liste est vide."]
        indent = "    " * (1 + sum(1 for _ in self._ancestors(fn)))
        text = lines[0] if len(lines) == 1 else "\n".join(
            [lines[0]] + [indent + l if l else "" for l in lines[1:]]) + "\n" + indent
        fn.body.insert(0, ast.Expr(value=ast.Constant(value=text)))
        self.note(f"Ajout d'une docstring à {fn.name}()", [fn.lineno], "D103")

    def _ancestors(self, fn: FuncNode):
        for node in ast.walk(self.tree):
            for child in ast.iter_child_nodes(node):
                if child is fn and not isinstance(node, ast.Module):
                    yield node

    def annotations(self, fn: FuncNode) -> None:
        if fn.name.startswith("_") and fn.name != "__init__":
            return
        if "ANN001" not in self.codes:
            return
        added: list[str] = []
        for arg in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs:
            if arg.annotation is not None or arg.arg in ("self", "cls"):
                continue
            uses = _usage(fn, arg.arg)
            src = ast.unparse(fn)
            ann = None
            if "str" in uses:
                ann = "str"
            elif "dict" in uses:
                ann = "dict"
            elif "seq" in uses and "int" not in uses:
                numeric = f"sum({arg.arg})" in src or re.search(r"/ ?len\(", src) or any(
                    isinstance(n, ast.Call) and ast.unparse(n.func) == "sum" and n.args and
                    arg.arg in ast.unparse(n.args[0]) for n in ast.walk(fn))
                ann = "list[float]" if numeric else "list"
            elif "int" in uses and "seq" not in uses:
                ann = "int"
            if ann:
                arg.annotation = ast.parse(ann, mode="eval").body
                added.append(f"{arg.arg}: {ann}")
        if fn.returns is None and fn.name != "__init__":
            rets = [n.value for n in ast.walk(fn) if isinstance(n, ast.Return)]
            kinds = set()
            for r in rets:
                if r is None:
                    kinds.add("None")
                elif isinstance(r, ast.BinOp) and isinstance(r.op, ast.Div):
                    kinds.add("float")
                elif isinstance(r, (ast.Compare, ast.BoolOp)) or (
                        isinstance(r, ast.UnaryOp) and isinstance(r.op, ast.Not)) or (
                        isinstance(r, ast.Constant) and isinstance(r.value, bool)) or (
                        isinstance(r, ast.Call) and ast.unparse(r.func) in ("bool", "isinstance",
                                                                           "all", "any")):
                    kinds.add("bool")
                elif isinstance(r, ast.Call) and ast.unparse(r.func) == "len":
                    kinds.add("int")
                elif isinstance(r, ast.JoinedStr) or (isinstance(r, ast.Constant)
                                                      and isinstance(r.value, str)):
                    kinds.add("str")
                elif isinstance(r, (ast.List, ast.ListComp)):
                    kinds.add("list")
                elif isinstance(r, ast.Constant) and isinstance(r.value, int):
                    kinds.add("int")
                else:
                    kinds.add("?")
            if not rets and not any(isinstance(n, (ast.Yield, ast.YieldFrom))
                                    for n in ast.walk(fn)):
                kinds = {"None"}
            if len(kinds) == 1 and "?" not in kinds:
                k = kinds.pop()
                fn.returns = ast.Constant(value=None) if k == "None" else \
                    ast.parse(k, mode="eval").body
                added.append(f"-> {k}")
        if added:
            self.note(f"Annotations de types ajoutées à {fn.name}() ({', '.join(added)})",
                      [fn.lineno], "ANN001")

    # ------------------------------------------------------------------ exécution
    def run(self) -> ast.Module:
        for i, node in enumerate(self.tree.body):
            node._orig_index = i  # type: ignore[attr-defined]
        self.unused_imports()
        orig_funcs = {(n.lineno, n.name): n for n in ast.walk(self.orig)
                      if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for fn in [n for n in ast.walk(self.tree)
                   if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            orig_fn = orig_funcs.get((fn.lineno, fn.name), fn)
            self.renames(fn)
            self.range_len_loops(fn)
            self.accumulators(fn)
            self.mutable_defaults(fn)
            guards = self.empty_guards(fn)
            self.docstring(fn, orig_fn, guards)
            self.annotations(fn)
        self.simplify_tests()
        self.needless_bool()
        ast.fix_missing_locations(self.tree)
        return self.tree


def _render(orig: ast.Module, new: ast.Module, source: str) -> str:
    """Recopie les blocs inchangés (avec leurs commentaires), régénère les autres."""
    lines = source.split("\n")

    def start_line(node: ast.stmt) -> int:
        decos = getattr(node, "decorator_list", [])
        return min([node.lineno] + [d.lineno for d in decos])

    pieces: list[str] = []
    prev_end = 0
    for node in new.body:
        idx = getattr(node, "_orig_index", None)
        o = orig.body[idx] if idx is not None and idx < len(orig.body) else None
        if o is not None:
            gap = lines[prev_end:start_line(o) - 1]
            if ast.dump(o) == ast.dump(node):
                body = "\n".join(lines[start_line(o) - 1:o.end_lineno])
            else:
                body = ast.unparse(node)
            prev_end = o.end_lineno or o.lineno
            pieces.append("\n".join(gap + [body]) if gap else body)
        else:
            pieces.append(ast.unparse(node))
    tail = lines[prev_end:]
    text = "\n".join(pieces + ([("\n".join(tail)).rstrip()] if any(t.strip() for t in tail)
                               else []))
    return text.strip("\n") + "\n"


def refactor(tree: ast.Module | None, findings: list[Finding], source: str,
             comments: dict[int, str]) -> RefactorResult:
    if tree is None:
        return RefactorResult(code=None)
    r = Refactorer(tree, findings)
    new_tree = r.run()
    if not r.changes:
        return RefactorResult(code=None, changes=[])
    code = _render(tree, new_tree, source)
    try:
        ast.parse(code)
    except SyntaxError:
        code = ast.unparse(new_tree) + "\n"
    # Commentaires perdus dans les blocs régénérés ?
    lost = []
    for node in new_tree.body:
        idx = getattr(node, "_orig_index", None)
        if idx is None:
            continue
        o = tree.body[idx]
        if ast.dump(o) != ast.dump(node):
            lost += [ln for ln in comments if o.lineno <= ln <= (o.end_lineno or o.lineno)]
    if lost:
        r.changes.append(Change(
            "Les commentaires internes des blocs réécrits (lignes "
            + ", ".join(map(str, lost[:6])) + ") sont à reporter manuellement.", lost[:6]))
    return RefactorResult(code=code, changes=r.changes, applied_codes=r.applied)
