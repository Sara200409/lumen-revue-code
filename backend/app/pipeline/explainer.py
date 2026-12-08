"""F2/F3 — Intention probable et explication en langage naturel, adaptées au niveau.

Moteur local (sans modèle de langage) : il traduit l'arbre syntaxique en phrases françaises.
Lorsqu'un LLM est disponible, son explication remplace ou enrichit celle-ci.
"""
from __future__ import annotations

import ast
import re
from typing import Any

from .tracer import trace_function

NIVEAUX = {"debutant", "etudiant", "confirme", "enseignant"}


def c(node_or_text: ast.AST | str) -> str:
    """Met un fragment de code en forme `code`."""
    txt = node_or_text if isinstance(node_or_text, str) else ast.unparse(node_or_text)
    return f"`{txt}`"


# --------------------------------------------------------------------------- expressions
CMP_FR = {ast.Eq: "est égal à", ast.NotEq: "est différent de", ast.Lt: "est inférieur à",
          ast.LtE: "est inférieur ou égal à", ast.Gt: "est supérieur à",
          ast.GtE: "est supérieur ou égal à", ast.In: "appartient à",
          ast.NotIn: "n'appartient pas à", ast.Is: "est", ast.IsNot: "n'est pas"}

CALL_FR = {
    "len": "le nombre d'éléments de {0}", "sum": "la somme des éléments de {0}",
    "max": "le plus grand élément de {0}", "min": "le plus petit élément de {0}",
    "sorted": "une copie triée de {0}", "abs": "la valeur absolue de {0}",
    "int": "la conversion en entier de {0}", "float": "la conversion en nombre décimal de {0}",
    "str": "la conversion en texte de {0}", "list": "une liste construite à partir de {0}",
    "round": "l'arrondi de {0}", "input": "le texte saisi par l'utilisateur",
    "reversed": "les éléments de {0} dans l'ordre inverse", "set": "l'ensemble des valeurs "
                                                                   "distinctes de {0}",
    "any": "vrai si au moins un élément de {0} est vrai",
    "all": "vrai si tous les éléments de {0} sont vrais",
    "enumerate": "les couples (indice, élément) de {0}", "open": "le fichier {0} ouvert",
    "isinstance": "vrai si {0} est du type {1}", "range": "les entiers de 0 à {0} - 1",
}
METHOD_FR = {
    "append": "ajoute {1} à la fin de {0}", "pop": "retire et récupère un élément de {0}",
    "remove": "retire {1} de {0}", "insert": "insère un élément dans {0}",
    "extend": "ajoute les éléments de {1} à {0}", "sort": "trie {0} sur place",
    "split": "le découpage de {0} en mots", "join": "les éléments de {1} réunis avec {0}",
    "lower": "{0} en minuscules", "upper": "{0} en majuscules", "strip": "{0} sans les "
                                                                         "espaces aux extrémités",
    "replace": "{0} avec remplacement de {1}", "items": "les couples (clé, valeur) de {0}",
    "keys": "les clés de {0}", "values": "les valeurs de {0}", "get": "la valeur associée à {1} "
                                                                     "dans {0}",
    "read": "le contenu de {0}", "readlines": "les lignes de {0}", "write": "écrit {1} dans {0}",
    "count": "le nombre d'occurrences de {1} dans {0}", "format": "le texte {0} formaté",
}


def expr(n: ast.AST, depth: int = 0) -> str:
    src = ast.unparse(n)
    if depth > 2 or (len(src) > 55 and depth > 0):
        return c(src)
    if isinstance(n, ast.Constant):
        return repr(n.value) if not isinstance(n.value, str) else f"« {n.value} »"
    if isinstance(n, ast.Name):
        return c(n.id)
    if isinstance(n, ast.BinOp):
        a, b = expr(n.left, depth + 1), expr(n.right, depth + 1)
        return {ast.Add: f"la somme de {a} et {b}", ast.Sub: f"{a} moins {b}",
                ast.Mult: f"le produit de {a} par {b}", ast.Div: f"le quotient de {a} par {b}",
                ast.FloorDiv: f"la division entière de {a} par {b}",
                ast.Mod: f"le reste de la division de {a} par {b}",
                ast.Pow: f"{a} à la puissance {b}"}.get(type(n.op), c(src))
    if isinstance(n, ast.Compare) and len(n.ops) == 1:
        op = n.ops[0]
        right = n.comparators[0]
        if isinstance(op, ast.Eq) and isinstance(right, ast.Constant) and right.value == 0 and \
                isinstance(n.left, ast.BinOp) and isinstance(n.left.op, ast.Mod):
            return f"{expr(n.left.left, depth + 1)} est divisible par {expr(n.left.right, depth + 1)}"
        return f"{expr(n.left, depth + 1)} {CMP_FR.get(type(op), '?')} {expr(right, depth + 1)}"
    if isinstance(n, ast.BoolOp):
        joiner = " et " if isinstance(n.op, ast.And) else " ou "
        return joiner.join(expr(v, depth + 1) for v in n.values)
    if isinstance(n, ast.UnaryOp):
        if isinstance(n.op, ast.Not):
            inner = n.operand
            if isinstance(inner, ast.Name):
                return f"{c(inner)} est vide ou nul"
            return f"il est faux que {expr(inner, depth + 1)}"
        if isinstance(n.op, ast.USub):
            return f"l'opposé de {expr(n.operand, depth + 1)}"
    if isinstance(n, ast.Subscript):
        if isinstance(n.slice, ast.Slice):
            if ast.unparse(n.slice) == "::-1":
                return f"{expr(n.value, depth + 1)} à l'envers"
            return f"une portion de {expr(n.value, depth + 1)}"
        idx = n.slice
        if isinstance(idx, ast.Constant) and idx.value == 0:
            return f"le premier élément de {expr(n.value, depth + 1)}"
        if isinstance(idx, ast.UnaryOp) and ast.unparse(idx) == "-1":
            return f"le dernier élément de {expr(n.value, depth + 1)}"
        return f"l'élément d'indice {c(idx)} de {expr(n.value, depth + 1)}"
    if isinstance(n, ast.Call):
        args = [expr(a, depth + 1) for a in n.args]
        if isinstance(n.func, ast.Name):
            tpl = CALL_FR.get(n.func.id)
            if tpl and len(args) >= tpl.count("{"):
                if n.func.id == "range" and len(n.args) >= 2:
                    return f"les entiers de {args[0]} à {args[1]} - 1"
                return tpl.format(*args) if args else tpl.replace(" de {0}", "")
            return f"le résultat de l'appel {c(src)}"
        if isinstance(n.func, ast.Attribute):
            tpl = METHOD_FR.get(n.func.attr)
            if tpl:
                return tpl.format(expr(n.func.value, depth + 1), *(args or ["…"]))
        return f"le résultat de {c(src)}"
    if isinstance(n, ast.ListComp):
        g = n.generators[0]
        cond = f" qui vérifient {expr(g.ifs[0], depth + 1)}" if g.ifs else ""
        return (f"la liste des {expr(n.elt, depth + 1)} pour chaque {c(g.target)} de "
                f"{expr(g.iter, depth + 1)}{cond}")
    if isinstance(n, ast.IfExp):
        return (f"{expr(n.body, depth + 1)} si {expr(n.test, depth + 1)}, sinon "
                f"{expr(n.orelse, depth + 1)}")
    if isinstance(n, ast.List) and not n.elts:
        return "une liste vide"
    if isinstance(n, ast.Dict) and not n.keys:
        return "un dictionnaire vide"
    if isinstance(n, ast.JoinedStr):
        return f"le texte formaté {c(src)}"
    return c(src)


# --------------------------------------------------------------------------- instructions
GLOSSAIRE = {
    "for": "Une boucle for répète un bloc d'instructions pour chaque élément d'une séquence.",
    "while": "Une boucle while répète un bloc tant que sa condition reste vraie.",
    "if": "Une instruction if n'exécute un bloc que si sa condition est vraie.",
    "return": "return termine la fonction et renvoie une valeur à l'appelant.",
    "try": "try/except permet de réagir à une erreur au lieu d'arrêter le programme.",
    "def": "def définit une fonction : un bloc réutilisable qui reçoit des paramètres.",
    "class": "Une classe décrit un type d'objet : ses données (attributs) et ses actions "
             "(méthodes).",
    "with": "with garantit que la ressource (fichier…) est libérée à la fin du bloc.",
    "range": "range(n) produit les entiers de 0 à n - 1.",
    "append": "liste.append(x) ajoute x à la fin de la liste.",
    "comprehension": "Une compréhension de liste construit une liste en une seule expression.",
}


class Narrator:
    def __init__(self, level: str):
        self.level = level
        self.concepts: set[str] = set()

    def block(self, stmts: list[ast.stmt], depth: int = 0) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for s in stmts:
            out.extend(self.stmt(s, depth))
        return out

    def step(self, s: ast.AST, text: str, depth: int) -> dict[str, Any]:
        return {"ligne": s.lineno, "fin_ligne": getattr(s, "end_lineno", s.lineno),
                "texte": text, "profondeur": depth}

    def stmt(self, s: ast.stmt, d: int) -> list[dict[str, Any]]:
        S = self.step
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and \
                isinstance(s.value.value, str):
            return []  # docstring
        if isinstance(s, ast.Assign):
            target = ", ".join(c(t) for t in s.targets)
            v = s.value
            if isinstance(v, ast.Constant):
                return [S(s, f"Initialise {target} à {expr(v)}.", d)]
            if isinstance(v, ast.ListComp):
                self.concepts.add("comprehension")
            return [S(s, f"Affecte à {target} {expr(v)}.", d)]
        if isinstance(s, ast.AnnAssign) and s.value is not None:
            return [S(s, f"Déclare {c(s.target)} (type {c(s.annotation)}) et lui affecte "
                         f"{expr(s.value)}.", d)]
        if isinstance(s, ast.AugAssign):
            t, v = c(s.target), expr(s.value)
            text = {ast.Add: f"Ajoute {v} à {t}.", ast.Sub: f"Retire {v} de {t}.",
                    ast.Mult: f"Multiplie {t} par {v}.", ast.Div: f"Divise {t} par {v}."
                    }.get(type(s.op), f"Met à jour {t} avec {c(s)}.")
            if isinstance(s.op, ast.Add) and isinstance(s.value, ast.Constant) and \
                    s.value.value == 1:
                text = f"Incrémente le compteur {t} de 1."
            return [S(s, text, d)]
        if isinstance(s, ast.For):
            self.concepts.add("for")
            it = s.iter
            tgt = c(s.target)
            if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range":
                self.concepts.add("range")
                if len(it.args) == 1 and isinstance(it.args[0], ast.Call) and \
                        ast.unparse(it.args[0].func) == "len":
                    seq = c(it.args[0].args[0])
                    head = f"Parcourt les positions {tgt} de {seq} (de 0 à len({ast.unparse(it.args[0].args[0])}) - 1)."
                else:
                    head = f"Pour chaque valeur {tgt} parmi {expr(it)} :"
            elif isinstance(it, ast.Call) and ast.unparse(it.func) == "enumerate":
                head = f"Parcourt {expr(it.args[0])} en récupérant à chaque tour l'indice et " \
                       f"l'élément ({tgt}) :"
            elif isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) and \
                    it.func.attr == "items":
                head = f"Parcourt chaque couple (clé, valeur) {tgt} de {c(it.func.value)} :"
            else:
                head = f"Pour chaque élément {tgt} de {expr(it)} :"
            out = [S(s, head, d)] + self.block(s.body, d + 1)
            if s.orelse:
                out.append(S(s.orelse[0], "Si la boucle n'a pas été interrompue par break :", d))
                out += self.block(s.orelse, d + 1)
            return out
        if isinstance(s, ast.While):
            self.concepts.add("while")
            if isinstance(s.test, ast.Constant) and s.test.value:
                head = "Répète indéfiniment (jusqu'à un break ou un return) :"
            else:
                head = f"Tant que {expr(s.test)}, répète :"
            return [S(s, head, d)] + self.block(s.body, d + 1)
        if isinstance(s, ast.If):
            self.concepts.add("if")
            out = [S(s, f"Si {expr(s.test)} :", d)] + self.block(s.body, d + 1)
            orelse = s.orelse
            while len(orelse) == 1 and isinstance(orelse[0], ast.If):
                el = orelse[0]
                out.append(S(el, f"Sinon, si {expr(el.test)} :", d))
                out += self.block(el.body, d + 1)
                orelse = el.orelse
            if orelse:
                out.append(S(orelse[0], "Sinon :", d))
                out += self.block(orelse, d + 1)
            return out
        if isinstance(s, ast.Return):
            self.concepts.add("return")
            if s.value is None:
                return [S(s, "Termine la fonction sans renvoyer de valeur.", d)]
            return [S(s, f"Renvoie {expr(s.value)}.", d)]
        if isinstance(s, ast.Raise):
            return [S(s, f"Lève l'exception {c(s.exc) if s.exc else '(relance)'} pour signaler "
                         "une erreur à l'appelant.", d)]
        if isinstance(s, ast.Try):
            self.concepts.add("try")
            out = [S(s, "Tente d'exécuter le bloc suivant :", d)] + self.block(s.body, d + 1)
            for h in s.handlers:
                kind = c(h.type) if h.type else "quelconque"
                out.append(S(h, f"En cas d'erreur {kind} :", d))
                out += self.block(h.body, d + 1)
            if s.finalbody:
                out.append(S(s.finalbody[0], "Dans tous les cas, pour finir :", d))
                out += self.block(s.finalbody, d + 1)
            return out
        if isinstance(s, ast.With):
            self.concepts.add("with")
            items = ", ".join(expr(i.context_expr) + (f" (nommé {c(i.optional_vars)})"
                                                      if i.optional_vars else "")
                              for i in s.items)
            return [S(s, f"Utilise {items}, libéré automatiquement à la fin du bloc :", d)] + \
                self.block(s.body, d + 1)
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call):
            call = s.value
            if isinstance(call.func, ast.Name) and call.func.id == "print":
                what = ", ".join(expr(a) for a in call.args) or "une ligne vide"
                return [S(s, f"Affiche {what}.", d)]
            if isinstance(call.func, ast.Attribute) and call.func.attr in METHOD_FR:
                self.concepts.add("append") if call.func.attr == "append" else None
                txt = expr(call)
                return [S(s, txt[0].upper() + txt[1:] + ".", d)]
            return [S(s, f"Appelle {c(call)}.", d)]
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return [S(s, f"Définit une fonction interne {c(s.name)}.", d)]
        if isinstance(s, ast.ClassDef):
            return [S(s, f"Définit la classe {c(s.name)}.", d)]
        if isinstance(s, (ast.Import, ast.ImportFrom)):
            return [S(s, f"Importe {c(s)}.", d)]
        if isinstance(s, ast.Break):
            return [S(s, "Interrompt la boucle (break).", d)]
        if isinstance(s, ast.Continue):
            return [S(s, "Passe directement au tour de boucle suivant (continue).", d)]
        if isinstance(s, ast.Pass):
            return [S(s, "Ne fait rien (pass).", d)]
        if isinstance(s, ast.Assert):
            return [S(s, f"Vérifie que {expr(s.test)} (sinon AssertionError).", d)]
        if isinstance(s, ast.Global):
            return [S(s, f"Déclare {', '.join(map(c, s.names))} comme variable(s) globale(s).", d)]
        return [S(s, f"Exécute {c(s)}.", d)]


# --------------------------------------------------------------------------- intention
NAME_INTENTS = [
    (r"moyenne|mean|avg|average", "calculer la moyenne de valeurs"),
    (r"median|mediane", "calculer la médiane de valeurs"),
    (r"somme|sum|total", "calculer une somme"),
    (r"factori|fact\b", "calculer la factorielle d'un entier"),
    (r"fibo|fib\b", "calculer un terme de la suite de Fibonacci"),
    (r"premier|prime", "déterminer si un nombre est premier"),
    (r"pgcd|gcd", "calculer le plus grand commun diviseur"),
    (r"palindrom", "tester si un texte est un palindrome"),
    (r"maxi|max\b|plus_grand|largest", "trouver la plus grande valeur"),
    (r"mini|min\b|plus_petit|smallest", "trouver la plus petite valeur"),
    (r"tri|sort", "trier des éléments"),
    (r"cherch|search|find|trouv", "rechercher un élément"),
    (r"compt|count", "compter des éléments"),
    (r"invers|revers", "inverser une séquence"),
    (r"voyelle|vowel", "compter ou repérer les voyelles d'un texte"),
    (r"lire|read|load|charg", "lire des données"),
    (r"ecri|write|save|sauv|enregistr", "enregistrer des données"),
    (r"valid|verif|check", "vérifier la validité d'une donnée"),
    (r"filtr|filter", "filtrer des éléments"),
    (r"convert|to_", "convertir une donnée"),
    (r"pair|even", "tester la parité"),
    (r"carre|square", "calculer des carrés"),
    (r"puissance|power|pow", "calculer une puissance"),
    (r"affich|display|show|print", "afficher des informations"),
    (r"nettoy|clean", "nettoyer des données"),
    (r"fusion|merge", "fusionner des données"),
    (r"calcul|compute|calc", "effectuer un calcul"),
    (r"note|grade", "traiter des notes"),
    (r"stat", "produire des statistiques"),
]


def _pattern_intent(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str | None:
    src = ast.unparse(fn)
    nodes = list(ast.walk(fn))
    returns = [n for n in nodes if isinstance(n, ast.Return) and n.value is not None]
    has_div_len = any(isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and
                      isinstance(n.right, ast.Call) and ast.unparse(n.right.func) == "len"
                      for n in nodes)
    has_accum = bool(re.search(r"\+=|= *\w+ \+ ", src)) or "sum(" in src
    if has_div_len and has_accum:
        return "calculer la moyenne arithmétique d'une liste de nombres"
    rec_calls = [n for n in nodes if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                 and n.func.id == fn.name]
    if rec_calls:
        if len(rec_calls) >= 2 and re.search(rf"{fn.name}\(\w+ - 1\) \+ {fn.name}\(\w+ - 2\)", src):
            return "calculer un terme de la suite de Fibonacci (version récursive)"
        if re.search(rf"\w+ \* {fn.name}\(\w+ - 1\)", src):
            return "calculer la factorielle d'un entier (version récursive)"
        return "résoudre le problème de manière récursive"
    if re.search(r"% *\w+ *== *0", src) and "return False" in src and "return True" in src:
        return "déterminer si un nombre est premier (recherche de diviseurs)"
    if "[::-1]" in src and "==" in src:
        return "tester si une séquence se lit pareil dans les deux sens (palindrome)"
    loops = [n for n in nodes if isinstance(n, (ast.For, ast.While))]
    if len(loops) >= 2 and re.search(r"(\w+\[\w+\]), (\w+\[\w+ \+ 1\]) = \2, \1", src):
        return "trier une liste (tri à bulles)"
    for n in nodes:
        if isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and len(n.body) == 1 and \
                isinstance(n.body[0], ast.Assign) and loops:
            t = ast.unparse(n.body[0].targets[0])
            op = n.test.ops[0]
            if t in ast.unparse(n.test):
                if isinstance(op, (ast.Gt, ast.GtE)):
                    return "rechercher la plus grande valeur d'une séquence"
                if isinstance(op, (ast.Lt, ast.LtE)):
                    return "rechercher la plus petite valeur d'une séquence"
    if loops and re.search(r"\w+ \+= 1", src) and any(isinstance(n, ast.If) for n in nodes):
        return "compter les éléments qui vérifient une condition"
    if loops and ".append(" in src and any(isinstance(n, ast.If) for n in nodes):
        return "filtrer les éléments qui vérifient une condition"
    if returns and all(isinstance(r.value, ast.Constant) and isinstance(r.value.value, bool)
                       or isinstance(r.value, (ast.Compare, ast.BoolOp)) for r in returns):
        return "vérifier une condition et renvoyer vrai ou faux"
    if "open(" in src:
        return "lire ou écrire un fichier"
    if "input(" in src:
        return "dialoguer avec l'utilisateur (saisie au clavier)"
    if has_accum and loops:
        return "accumuler des valeurs dans une boucle"
    return None


def infer_intention(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[str, str]:
    """Renvoie (intention, confiance)."""
    pattern = _pattern_intent(fn)
    doc = ast.get_docstring(fn)
    if doc:
        first = doc.strip().split("\n")[0].rstrip(".")
        return (first[0].lower() + first[1:] if first else first), "elevee"
    if pattern:
        return pattern, "elevee"
    name = fn.name.lower()
    for regex, intent in NAME_INTENTS:
        if re.search(regex, name):
            return f"{intent} (d'après le nom {fn.name})", "moyenne"
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", fn.name).replace("_", " ").strip()
    return f"réaliser l'action suggérée par le nom « {words} »", "faible"


# --------------------------------------------------------------------------- assemblage
def _signature(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    params = [a.arg for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs
              if a.arg not in ("self", "cls")]
    if not params:
        return "ne prend aucun paramètre"
    if len(params) == 1:
        return f"prend un paramètre, {c(params[0])}"
    return f"prend {len(params)} paramètres : " + ", ".join(map(c, params))


def _function_paragraph(fn: ast.FunctionDef | ast.AsyncFunctionDef, steps: list[dict],
                        intention: str, owner: str | None) -> str:
    kind = "La méthode" if owner else "La fonction"
    main = [s["texte"] for s in steps if s["profondeur"] == 0]
    gist = " Puis ".join(t[0].lower() + t[1:] if i else t for i, t in enumerate(main[:4]))
    if len(main) > 4:
        gist += " …"
    return (f"{kind} {c(fn.name)} {_signature(fn)}. Son intention probable : {intention}. "
            f"Déroulement : {gist}")


def explain(tree: ast.Module | None, structure: dict[str, Any], lines: list[str], level: str,
            syntax_error: dict | None = None) -> dict[str, Any]:
    level = level if level in NIVEAUX else "etudiant"
    if tree is None:
        e = syntax_error or {}
        return {
            "resume": "Le code ne peut pas être analysé en profondeur tant que l'erreur de "
                      f"syntaxe de la ligne {e.get('ligne', '?')} n'est pas corrigée.",
            "intention": None, "confiance_intention": "faible", "details": [], "traces": [],
            "concepts": [], "points_cles": [e.get("explication", "")],
        }
    narrator = Narrator(level)
    details: list[dict[str, Any]] = []
    traces: list[dict[str, Any]] = []
    intentions: list[tuple[str, str, str]] = []

    def handle_function(fn: ast.FunctionDef | ast.AsyncFunctionDef, owner: str | None = None):
        steps = narrator.block(fn.body)
        intention, conf = infer_intention(fn)
        intentions.append((fn.name, intention, conf))
        details.append({
            "type": "methode" if owner else "fonction",
            "titre": f"{owner + '.' if owner else ''}{fn.name}()",
            "lignes": [fn.lineno, fn.end_lineno or fn.lineno],
            "texte": _function_paragraph(fn, steps, intention, owner),
            "intention": intention,
            "confiance": conf,
            "etapes": steps if level != "confirme" else [],
        })
        if not owner and isinstance(fn, ast.FunctionDef) and level != "confirme" and \
                len(traces) < 3:
            tr = trace_function(tree, fn, lines)
            if tr:
                traces.append(tr)

    narrator.concepts.add("def") if any(isinstance(n, ast.FunctionDef) for n in tree.body) \
        else None
    main_stmts: list[ast.stmt] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            handle_function(node)
        elif isinstance(node, ast.ClassDef):
            narrator.concepts.add("class")
            methods = [m for m in node.body if isinstance(m, (ast.FunctionDef,
                                                               ast.AsyncFunctionDef))]
            doc = ast.get_docstring(node)
            details.append({
                "type": "classe", "titre": f"Classe {node.name}",
                "lignes": [node.lineno, node.end_lineno or node.lineno],
                "texte": (f"La classe {c(node.name)}"
                          + (f" hérite de {', '.join(c(b) for b in node.bases)}" if node.bases
                             else "")
                          + f" regroupe {len(methods)} méthode(s) : "
                          + ", ".join(c(m.name) for m in methods) + "."
                          + (f" Sa documentation indique : « {doc.splitlines()[0]} »." if doc
                             else "")),
                "intention": None, "confiance": "moyenne", "etapes": [],
            })
            for m in methods:
                handle_function(m, node.name)
        elif not isinstance(node, (ast.Import, ast.ImportFrom)) and not (
                isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
            main_stmts.append(node)

    if main_stmts:
        steps = narrator.block(main_stmts)
        guard = [n for n in main_stmts if isinstance(n, ast.If) and "__name__" in
                 ast.unparse(n.test)]
        details.append({
            "type": "programme", "titre": "Programme principal",
            "lignes": [main_stmts[0].lineno, main_stmts[-1].end_lineno or main_stmts[-1].lineno],
            "texte": ("Le bloc « if __name__ == '__main__' » s'exécute uniquement quand le "
                      "fichier est lancé directement. " if guard else
                      "Ces instructions s'exécutent dès le chargement du fichier. ")
                     + f"Il comporte {len(steps)} étape(s).",
            "intention": None, "confiance": "moyenne",
            "etapes": steps if level != "confirme" else [],
        })

    funcs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    if len(intentions) == 1 and not classes:
        name, intention, conf = intentions[0]
        resume = f"Le code définit la fonction {c(name)}, dont l'intention probable est de " \
                 f"{intention}."
        global_intention, global_conf = intention, conf
    else:
        parts = []
        if funcs:
            parts.append(f"{len(funcs)} fonction(s) ({', '.join(c(f.name) for f in funcs[:5])}"
                         f"{'…' if len(funcs) > 5 else ''})")
        if classes:
            parts.append(f"{len(classes)} classe(s) ({', '.join(c(k.name) for k in classes)})")
        if main_stmts:
            parts.append("un programme principal")
        resume = "Le code comporte " + (", ".join(parts) or "des instructions simples") + "."
        if intentions:
            resume += " Rôles probables : " + " ; ".join(
                f"{c(n)} → {i}" for n, i, _ in intentions[:4]) + "."
        global_intention = intentions[0][1] if intentions else "exécuter une suite d'instructions"
        global_conf = "moyenne"

    key_points = []
    s = structure
    key_points.append(f"{len(s.get('fonctions', []))} fonction(s), {len(s.get('classes', []))} "
                      f"classe(s), {s.get('boucles', 0)} boucle(s), {s.get('conditions', 0)} "
                      "condition(s).")
    if s.get("imports"):
        key_points.append("Dépendances : " + ", ".join(sorted({i['module'] for i in
                                                               s['imports']})) + ".")
    for f in s.get("fonctions", []):
        if f["recursive"]:
            key_points.append(f"{f['nom']}() est récursive : elle s'appelle elle-même.")
        if f["complexite"] > 10:
            key_points.append(f"{f['nom']}() est complexe (complexité {f['complexite']}).")

    concepts = [{"mot": k, "definition": GLOSSAIRE[k]} for k in sorted(narrator.concepts)
                if k in GLOSSAIRE] if level in ("debutant", "etudiant", "enseignant") else []

    return {
        "resume": resume,
        "intention": global_intention,
        "confiance_intention": global_conf,
        "details": details,
        "traces": traces,
        "concepts": concepts,
        "points_cles": key_points,
    }
