"""Déroulé pas à pas d'une fonction sur un jeu de données simple (F3).

Le code de l'utilisateur n'est JAMAIS exécuté par Python : un petit interpréteur parcourt
l'arbre syntaxique et n'accepte qu'un sous-ensemble sûr du langage (arithmétique, boucles,
conditions, listes, chaînes, dictionnaires, fonctions intégrées inoffensives). Tout le reste
(imports, attributs privés, fichiers, réseau…) interrompt la simulation.
"""
from __future__ import annotations

import ast
import re
from typing import Any

MAX_OPS = 20_000
MAX_STEPS = 60
MAX_SEQ = 10_000
MAX_DEPTH = 40


class Unsupported(Exception):
    pass


class _Return(Exception):
    def __init__(self, value: Any):
        self.value = value


class _Break(Exception):
    pass


class _Continue(Exception):
    pass


class UserError(Exception):
    """Exception levée par le code simulé (ZeroDivisionError, IndexError…)."""

    def __init__(self, exc: BaseException, line: int):
        self.exc = exc
        self.line = line


SAFE_BUILTINS: dict[str, Any] = {
    "range": range, "len": len, "sum": sum, "min": min, "max": max, "abs": abs, "enumerate": enumerate,
    "zip": zip, "sorted": sorted, "reversed": reversed, "list": list, "tuple": tuple,
    "set": set, "dict": dict, "str": str, "int": int, "float": float, "bool": bool,
    "round": round, "any": any, "all": all, "isinstance": isinstance, "divmod": divmod,
    "ord": ord, "chr": chr, "ValueError": ValueError, "TypeError": TypeError,
    "ZeroDivisionError": ZeroDivisionError, "IndexError": IndexError, "KeyError": KeyError,
    "Exception": Exception,
}
SAFE_METHODS = {
    list: {"append", "pop", "insert", "extend", "remove", "index", "count", "sort", "reverse",
           "copy"},
    str: {"lower", "upper", "split", "strip", "join", "replace", "startswith", "endswith",
          "isdigit", "isalpha", "isalnum", "count", "find", "title", "capitalize", "lstrip",
          "rstrip", "isupper", "islower", "isspace"},
    dict: {"items", "keys", "values", "get", "setdefault", "update", "pop", "copy"},
    set: {"add", "remove", "discard", "union", "intersection", "copy"},
    tuple: {"index", "count"},
    int: set(), float: {"is_integer"},
}

BINOPS = {
    ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b, ast.FloorDiv: lambda a, b: a // b, ast.Mod: lambda a, b: a % b,
    ast.Pow: lambda a, b: a ** b,
}
CMPOPS = {
    ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b, ast.Lt: lambda a, b: a < b,
    ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
    ast.Is: lambda a, b: a is b, ast.IsNot: lambda a, b: a is not b,
}


def _short(v: Any, limit: int = 60) -> str:
    r = repr(v)
    return r if len(r) <= limit else r[: limit - 1] + "…"


class Interpreter:
    def __init__(self, module: ast.Module, source_lines: list[str]):
        self.functions = {n.name: n for n in module.body
                          if isinstance(n, ast.FunctionDef)}
        self.lines = source_lines
        self.ops = 0
        self.steps: list[dict[str, Any]] = []
        self.truncated = False
        self.output: list[str] = []
        self.depth = 0
        self.history: dict[str, list[Any]] = {}

    # ------------------------------------------------------------------ utilitaires
    def tick(self) -> None:
        self.ops += 1
        if self.ops > MAX_OPS:
            raise Unsupported("trop d'opérations (boucle très longue ou infinie)")

    def record(self, node: ast.stmt, env: dict[str, Any], note: str | None = None) -> None:
        if self.depth != 1:
            return
        if len(self.steps) >= MAX_STEPS:
            self.truncated = True
            return
        line = self.lines[node.lineno - 1].strip() if node.lineno - 1 < len(self.lines) else ""
        self.steps.append({
            "ligne": node.lineno,
            "code": line,
            "variables": {k: _short(v) for k, v in env.items()},
            "note": note,
        })

    def track(self, name: str, value: Any) -> None:
        if self.depth == 1:
            self.history.setdefault(name, []).append(value)

    # ------------------------------------------------------------------ appel
    def call(self, fn: ast.FunctionDef, args: list[Any]) -> Any:
        if self.depth >= MAX_DEPTH:
            raise Unsupported("récursion trop profonde")
        a = fn.args
        if a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs:
            raise Unsupported("signature non prise en charge")
        params = [p.arg for p in a.args]
        defaults = [None] * (len(params) - len(a.defaults)) + list(a.defaults)
        env: dict[str, Any] = {}
        for i, p in enumerate(params):
            if i < len(args):
                env[p] = args[i]
            elif defaults[i] is not None:
                env[p] = self.eval(defaults[i], {})
            else:
                raise Unsupported("argument manquant")
        self.depth += 1
        try:
            self.exec_block(fn.body, env)
            return None
        except _Return as r:
            return r.value
        finally:
            self.depth -= 1

    # ------------------------------------------------------------------ instructions
    def exec_block(self, stmts: list[ast.stmt], env: dict[str, Any]) -> None:
        for s in stmts:
            self.exec_stmt(s, env)

    def exec_stmt(self, s: ast.stmt, env: dict[str, Any]) -> None:
        self.tick()
        try:
            self._exec_stmt(s, env)
        except (_Return, _Break, _Continue, Unsupported, UserError):
            raise
        except Exception as exc:  # erreur levée par le code simulé
            raise UserError(exc, s.lineno) from None

    def _exec_stmt(self, s: ast.stmt, env: dict[str, Any]) -> None:
        if isinstance(s, ast.Expr):
            if isinstance(s.value, ast.Constant) and isinstance(s.value.value, str):
                return  # docstring
            self.eval(s.value, env)
            self.record(s, env)
        elif isinstance(s, ast.Assign):
            value = self.eval(s.value, env)
            for t in s.targets:
                self.assign(t, value, env)
            self.record(s, env, self._assign_note(s.targets[0], env))
        elif isinstance(s, ast.AnnAssign):
            if s.value is not None:
                self.assign(s.target, self.eval(s.value, env), env)
                self.record(s, env, self._assign_note(s.target, env))
        elif isinstance(s, ast.AugAssign):
            if isinstance(s.target, ast.Name):
                current = self.eval(ast.Name(id=s.target.id, ctx=ast.Load()), env)
            elif isinstance(s.target, ast.Subscript):
                current = self.eval(ast.Subscript(value=s.target.value, slice=s.target.slice,
                                                  ctx=ast.Load()), env)
            else:
                raise Unsupported("affectation augmentée complexe")
            value = self.binop(type(s.op), current, self.eval(s.value, env))
            self.assign(s.target, value, env)
            self.record(s, env, self._assign_note(s.target, env))
        elif isinstance(s, ast.Return):
            value = self.eval(s.value, env) if s.value is not None else None
            self.record(s, env, f"renvoie {_short(value)}")
            raise _Return(value)
        elif isinstance(s, ast.If):
            cond = bool(self.eval(s.test, env))
            self.record(s, env, f"condition {'vraie' if cond else 'fausse'}")
            self.exec_block(s.body if cond else s.orelse, env)
        elif isinstance(s, ast.For):
            iterable = self.eval(s.iter, env)
            items = list(iterable) if not isinstance(iterable, range) or len(iterable) <= MAX_SEQ \
                else None
            if items is None or len(items) > MAX_SEQ:
                raise Unsupported("itération trop longue")
            broke = False
            for item in items:
                self.tick()
                self.assign(s.target, item, env)
                self.record(s, env, f"itération : {ast.unparse(s.target)} = {_short(item)}")
                try:
                    self.exec_block(s.body, env)
                except _Break:
                    broke = True
                    break
                except _Continue:
                    continue
            if not broke and s.orelse:
                self.exec_block(s.orelse, env)
        elif isinstance(s, ast.While):
            broke = False
            while True:
                self.tick()
                cond = bool(self.eval(s.test, env))
                self.record(s, env, f"condition {'vraie' if cond else 'fausse'}")
                if not cond:
                    break
                try:
                    self.exec_block(s.body, env)
                except _Break:
                    broke = True
                    break
                except _Continue:
                    continue
            if not broke and s.orelse:
                self.exec_block(s.orelse, env)
        elif isinstance(s, ast.Raise):
            exc = self.eval(s.exc, env) if s.exc is not None else RuntimeError()
            if isinstance(exc, type):
                exc = exc()
            self.record(s, env, f"lève {type(exc).__name__}")
            raise UserError(exc, s.lineno)
        elif isinstance(s, ast.Assert):
            if not self.eval(s.test, env):
                raise UserError(AssertionError(self.eval(s.msg, env) if s.msg else ""), s.lineno)
        elif isinstance(s, ast.Pass):
            pass
        elif isinstance(s, ast.Break):
            raise _Break()
        elif isinstance(s, ast.Continue):
            raise _Continue()
        elif isinstance(s, ast.Try):
            try:
                self.exec_block(s.body, env)
            except UserError as ue:
                for h in s.handlers:
                    types = self.eval(h.type, env) if h.type is not None else BaseException
                    if isinstance(ue.exc, types):
                        if h.name:
                            env[h.name] = ue.exc
                        self.exec_block(h.body, env)
                        break
                else:
                    raise
            else:
                self.exec_block(s.orelse, env)
            finally:
                self.exec_block(s.finalbody, env)
        else:
            raise Unsupported(type(s).__name__)

    def _assign_note(self, target: ast.AST, env: dict[str, Any]) -> str | None:
        if isinstance(target, ast.Name) and target.id in env:
            return f"{target.id} = {_short(env[target.id])}"
        return None

    def assign(self, target: ast.AST, value: Any, env: dict[str, Any]) -> None:
        if isinstance(target, ast.Name):
            env[target.id] = value
            self.track(target.id, value)
        elif isinstance(target, (ast.Tuple, ast.List)):
            values = list(value)
            if len(values) != len(target.elts):
                raise ValueError("nombre de valeurs incorrect pour le dépaquetage")
            for t, v in zip(target.elts, values):
                self.assign(t, v, env)
        elif isinstance(target, ast.Subscript):
            container = self.eval(target.value, env)
            if not isinstance(container, (list, dict)):
                raise Unsupported("affectation indexée")
            container[self.eval(target.slice, env)] = value
        else:
            raise Unsupported("cible d'affectation")

    # ------------------------------------------------------------------ expressions
    def binop(self, op: type, a: Any, b: Any) -> Any:
        if op not in BINOPS:
            raise Unsupported("opérateur")
        if op is ast.Mult and (isinstance(a, (str, list, tuple)) and isinstance(b, int) and
                               b * len(a) > MAX_SEQ or isinstance(b, (str, list, tuple))
                               and isinstance(a, int) and a * len(b) > MAX_SEQ):
            raise Unsupported("séquence trop grande")
        if op is ast.Pow and isinstance(b, (int, float)) and abs(b) > 512:
            raise Unsupported("puissance trop grande")
        return BINOPS[op](a, b)

    def eval(self, n: ast.AST, env: dict[str, Any]) -> Any:
        self.tick()
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            if n.id in env:
                return env[n.id]
            if n.id in SAFE_BUILTINS:
                return SAFE_BUILTINS[n.id]
            if n.id in self.functions:
                return self.functions[n.id]
            if n.id in ("True", "False", "None"):
                return {"True": True, "False": False, "None": None}[n.id]
            raise NameError(f"name '{n.id}' is not defined")
        if isinstance(n, ast.BinOp):
            return self.binop(type(n.op), self.eval(n.left, env), self.eval(n.right, env))
        if isinstance(n, ast.UnaryOp):
            v = self.eval(n.operand, env)
            if isinstance(n.op, ast.Not):
                return not v
            if isinstance(n.op, ast.USub):
                return -v
            if isinstance(n.op, ast.UAdd):
                return +v
            raise Unsupported("opérateur unaire")
        if isinstance(n, ast.BoolOp):
            if isinstance(n.op, ast.And):
                v: Any = True
                for x in n.values:
                    v = self.eval(x, env)
                    if not v:
                        return v
                return v
            v = False
            for x in n.values:
                v = self.eval(x, env)
                if v:
                    return v
            return v
        if isinstance(n, ast.Compare):
            left = self.eval(n.left, env)
            for op, comp in zip(n.ops, n.comparators):
                right = self.eval(comp, env)
                if not CMPOPS[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(n, ast.IfExp):
            return self.eval(n.body if self.eval(n.test, env) else n.orelse, env)
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            vals = [self.eval(e, env) for e in n.elts]
            return {ast.List: list, ast.Tuple: tuple, ast.Set: set}[type(n)](vals)
        if isinstance(n, ast.Dict):
            if any(k is None for k in n.keys):
                raise Unsupported("dépaquetage de dictionnaire")
            return {self.eval(k, env): self.eval(v, env) for k, v in zip(n.keys, n.values)}
        if isinstance(n, ast.Subscript):
            container = self.eval(n.value, env)
            if isinstance(n.slice, ast.Slice):
                sl = slice(*(self.eval(x, env) if x is not None else None
                             for x in (n.slice.lower, n.slice.upper, n.slice.step)))
                return container[sl]
            return container[self.eval(n.slice, env)]
        if isinstance(n, ast.JoinedStr):
            parts = []
            for v in n.values:
                if isinstance(v, ast.Constant):
                    parts.append(str(v.value))
                elif isinstance(v, ast.FormattedValue):
                    val = self.eval(v.value, env)
                    spec = ast.unparse(v.format_spec)[2:-1] if v.format_spec else ""
                    parts.append(format(val, spec) if re.fullmatch(r"[\w.,<>^+\-%]*", spec)
                                 else str(val))
            return "".join(parts)
        if isinstance(n, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            return self.comprehension(n, env)
        if isinstance(n, ast.Call):
            return self.eval_call(n, env)
        if isinstance(n, ast.Attribute):
            raise Unsupported("accès à un attribut")
        raise Unsupported(type(n).__name__)

    def comprehension(self, n: ast.AST, env: dict[str, Any]) -> Any:
        local = dict(env)
        results: list[Any] = []

        def loop(gens: list[ast.comprehension]) -> None:
            if not gens:
                if isinstance(n, ast.DictComp):
                    results.append((self.eval(n.key, local), self.eval(n.value, local)))
                else:
                    results.append(self.eval(n.elt, local))
                if len(results) > MAX_SEQ:
                    raise Unsupported("compréhension trop grande")
                return
            g = gens[0]
            for item in self.eval(g.iter, local):
                self.tick()
                self.assign(g.target, item, local) if not isinstance(g.target, ast.Name) \
                    else local.__setitem__(g.target.id, item)
                if all(self.eval(c, local) for c in g.ifs):
                    loop(gens[1:])

        loop(n.generators)
        if isinstance(n, ast.SetComp):
            return set(results)
        if isinstance(n, ast.DictComp):
            return dict(results)
        return results

    def eval_call(self, n: ast.Call, env: dict[str, Any]) -> Any:
        if any(isinstance(a, ast.Starred) for a in n.args) or n.keywords and \
                any(k.arg is None for k in n.keywords):
            raise Unsupported("arguments étoilés")
        args = [self.eval(a, env) for a in n.args]
        kwargs = {k.arg: self.eval(k.value, env) for k in n.keywords}
        if isinstance(n.func, ast.Attribute):
            obj = self.eval(n.func.value, env)
            name = n.func.attr
            allowed = SAFE_METHODS.get(type(obj), set())
            if name.startswith("_") or name not in allowed:
                raise Unsupported(f"méthode {name}")
            return getattr(obj, name)(*args, **kwargs)
        if isinstance(n.func, ast.Name) and n.func.id == "print":
            self.output.append(" ".join(str(a) for a in args))
            return None
        fn = self.eval(n.func, env)
        if isinstance(fn, ast.FunctionDef):
            if kwargs:
                raise Unsupported("arguments nommés")
            return self.call(fn, args)
        if fn is range:
            r = range(*args)
            if len(r) > MAX_SEQ:
                raise Unsupported("séquence trop grande")
            return r
        if any(fn is b for b in SAFE_BUILTINS.values()):
            return fn(*args, **kwargs)
        raise Unsupported("appel non autorisé")


# --------------------------------------------------------------------------- entrées types
LIST_NAMES = re.compile(r"^(l|lst|liste|list_?\w*|valeurs|values|nombres|numbers|nums|notes|"
                        r"items|elements|elems|tab|tableau|data|donnees|arr|array|seq|sequence|"
                        r"scores|prix|ages|tailles|\w+s)$", re.I)
STR_NAMES = re.compile(r"^(s|texte|text|txt|mot|word|chaine|string|phrase|nom|name|msg|"
                       r"message|ch|mdp|password)$", re.I)
INT_NAMES = re.compile(r"^(n|nb|nombre|num|number|x|y|a|b|k|i|j|m|p|q|entier|annee|age|taille|"
                       r"size|limite|limit|max_?\w*|min_?\w*|count|compteur|base|exp|exposant|"
                       r"degre|valeur|value|val|seuil|start|end|debut|fin)$", re.I)


def _usage(fn: ast.FunctionDef, name: str) -> set[str]:
    uses: set[str] = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.args and \
                isinstance(node.args[0], ast.Name) and node.args[0].id == name:
            f = node.func.id
            if f in ("len", "sum", "sorted", "max", "min", "enumerate", "reversed", "list", "set"):
                uses.add("seq")
            if f == "range":
                uses.add("int")
            if f == fn.name:
                uses.add("rec")
        if isinstance(node, (ast.For, ast.comprehension)) and isinstance(node.iter, ast.Name) \
                and node.iter.id == name:
            uses.add("seq")
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and \
                node.value.id == name:
            uses.add("seq")
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and \
                node.value.id == name:
            if node.attr in SAFE_METHODS[str] - SAFE_METHODS[list]:
                uses.add("str")
            elif node.attr in ("items", "keys", "values", "get"):
                uses.add("dict")
            elif node.attr in SAFE_METHODS[list]:
                uses.add("seq")
        if isinstance(node, (ast.BinOp, ast.Compare)):
            operands = [node.left, node.right] if isinstance(node, ast.BinOp) else \
                [node.left, *node.comparators]
            if any(isinstance(o, ast.Name) and o.id == name for o in operands) and any(
                    isinstance(o, ast.Constant) and isinstance(o.value, (int, float))
                    and not isinstance(o.value, bool) for o in operands):
                uses.add("int")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and \
                node.func.id == fn.name:
            for a in node.args:
                if isinstance(a, ast.BinOp) and isinstance(a.left, ast.Name) and \
                        a.left.id == name:
                    uses.add("int")
    return uses


def sample_inputs(fn: ast.FunctionDef) -> list[Any] | None:
    values: list[Any] = []
    a = fn.args
    if a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or len(a.args) > 3:
        return None
    n_defaults_start = len(a.args) - len(a.defaults)
    for i, p in enumerate(a.args):
        if p.arg in ("self", "cls"):
            return None
        ann = ast.unparse(p.annotation).lower() if p.annotation else ""
        uses = _usage(fn, p.arg)
        if "list" in ann or "sequence" in ann or "iterable" in ann:
            values.append([10, 20, 30] if "str" not in ann else ["pomme", "kiwi", "banane"])
        elif ann in ("int",):
            values.append(5)
        elif ann == "float":
            values.append(2.5)
        elif ann == "str":
            values.append("radar" if "palin" in fn.name.lower() else "Bonjour le monde")
        elif ann.startswith("dict"):
            values.append({"a": 1, "b": 2})
        elif i >= n_defaults_start:
            break  # les paramètres suivants prennent leur valeur par défaut
        elif "str" in uses:
            values.append("radar" if "palin" in fn.name.lower() else "Bonjour le monde")
        elif "dict" in uses:
            values.append({"a": 1, "b": 2})
        elif "seq" in uses and "int" not in uses:
            values.append([10, 20, 30] if not re.search(r"tri|sort", fn.name, re.I)
                          else [30, 10, 20])
        elif "int" in uses or "rec" in uses:
            values.append(5 if not re.search(r"premier|prime", fn.name, re.I) else 7)
        elif LIST_NAMES.match(p.arg):
            values.append([10, 20, 30])
        elif STR_NAMES.match(p.arg):
            values.append("Bonjour le monde")
        elif INT_NAMES.match(p.arg):
            values.append(5)
        else:
            return None
    return values


def _fmt_args(fn: ast.FunctionDef, args: list[Any]) -> str:
    return ", ".join(f"{p.arg}={_short(v, 40)}" for p, v in zip(fn.args.args, args))


def _successive(values: list[Any]) -> str:
    vals = [_short(v, 25) for v in values]
    if len(vals) > 6:
        vals = vals[:5] + ["…", vals[-1]]
    if len(vals) == 1:
        return vals[0]
    return ", ".join(vals[:-1]) + " puis " + vals[-1]


def trace_function(module: ast.Module, fn: ast.FunctionDef, lines: list[str]
                   ) -> dict[str, Any] | None:
    args = sample_inputs(fn)
    if args is None:
        return None
    interp = Interpreter(module, lines)
    result: dict[str, Any] = {"fonction": fn.name, "entree": _fmt_args(fn, args)}
    try:
        value = interp.call(fn, list(args))
        result.update(resultat=_short(value, 80), erreur=None)
    except UserError as ue:
        result.update(resultat=None, erreur=f"{type(ue.exc).__name__}: {ue.exc}",
                      ligne_erreur=ue.line)
    except Unsupported:
        return None
    except RecursionError:
        return None
    if not interp.steps:
        return None
    result["etapes"] = interp.steps
    result["tronque"] = interp.truncated
    result["sorties"] = interp.output[:20]
    # Résumé en langage naturel : variable la plus modifiée (cumul, compteur…)
    params = {p.arg for p in fn.args.args}
    evolving = sorted(((k, v) for k, v in interp.history.items()
                       if k not in params and len(v) >= 2 and
                       all(isinstance(x, (int, float, str)) for x in v)),
                      key=lambda kv: -len(kv[1]))
    summary = f"Avec {result['entree']}"
    if evolving:
        name, vals = evolving[0]
        summary += f", la variable « {name} » vaut successivement {_successive(vals)}"
    if result["erreur"]:
        summary += f", et l'exécution s'arrête sur l'erreur {result['erreur']}."
    else:
        summary += f", et le résultat est {result['resultat']}."
    result["resume"] = summary

    # Cas limite : séquence vide
    seq_idx = [i for i, v in enumerate(args) if isinstance(v, (list, str)) and v]
    if seq_idx:
        edge_args = list(args)
        edge_args[seq_idx[0]] = type(args[seq_idx[0]])()
        edge = Interpreter(module, lines)
        try:
            ev = edge.call(fn, edge_args)
            result["cas_limite"] = {"entree": _fmt_args(fn, edge_args), "resultat": _short(ev),
                                    "erreur": None}
        except UserError as ue:
            result["cas_limite"] = {"entree": _fmt_args(fn, edge_args), "resultat": None,
                                    "erreur": f"{type(ue.exc).__name__}: {ue.exc}",
                                    "ligne": ue.line}
        except (Unsupported, RecursionError):
            pass
    return result
