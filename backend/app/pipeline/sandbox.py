"""⑥ Exécution isolée (optionnelle) des tests fournis par l'utilisateur.

Les tests sont exécutés sur la version originale ET sur la version améliorée afin de vérifier
que le comportement est préservé. Deux modes :
* « docker » : conteneur sans réseau, mémoire et CPU limités (recommandé) ;
* « subprocess » : interpréteur Python isolé (-I), répertoire temporaire, délai maximal.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from ..config import settings

RUNNER = r'''
import json, sys, time, traceback, io, contextlib
results = []
ns = {"__name__": "soumission"}
src = open("code.py", encoding="utf-8").read()
tests = open("tests.py", encoding="utf-8").read()
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        exec(compile(src, "code.py", "exec"), ns)
        exec(compile(tests, "tests.py", "exec"), ns)
except BaseException as e:
    print("@@RESULT@@" + json.dumps({"erreur_chargement": f"{type(e).__name__}: {e}",
                                     "tests": []}))
    sys.exit(0)
names = [n for n in ns if n.startswith("test") and callable(ns[n])]
for n in names:
    t0 = time.perf_counter()
    try:
        with contextlib.redirect_stdout(buf):
            ns[n]()
        results.append({"nom": n, "statut": "reussi", "message": None})
    except AssertionError as e:
        results.append({"nom": n, "statut": "echec", "message": str(e) or "assertion fausse"})
    except BaseException as e:
        results.append({"nom": n, "statut": "erreur", "message": f"{type(e).__name__}: {e}"})
    results[-1]["duree_ms"] = round((time.perf_counter() - t0) * 1000, 2)
print("@@RESULT@@" + json.dumps({"erreur_chargement": None, "tests": results,
                                 "sortie": buf.getvalue()[-2000:]}))
'''


def _run(code: str, tests: str) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="revue_sandbox_") as tmp:
        d = Path(tmp)
        (d / "code.py").write_text(code, encoding="utf-8")
        (d / "tests.py").write_text(tests, encoding="utf-8")
        (d / "runner.py").write_text(RUNNER, encoding="utf-8")
        use_docker = settings.sandbox_mode == "docker" and shutil.which("docker")
        if use_docker:
            cmd = ["docker", "run", "--rm", "--network", "none", "--memory", "128m",
                   "--cpus", "0.5", "--pids-limit", "64", "--read-only",
                   "-v", f"{d}:/w:ro", "-w", "/w", "python:3.11-slim", "python", "-I",
                   "runner.py"]
            env = None
        else:
            cmd = [sys.executable, "-I", "runner.py"]
            env = {k: v for k, v in os.environ.items() if k.upper() in
                   ("PATH", "SYSTEMROOT", "TEMP", "TMP", "COMSPEC")}
            env["PYTHONIOENCODING"] = "utf-8"
        try:
            proc = subprocess.run(cmd, cwd=d, capture_output=True, text=True, encoding="utf-8",
                                  timeout=settings.sandbox_timeout + (20 if use_docker else 0),
                                  env=env)
        except subprocess.TimeoutExpired:
            return {"erreur_chargement": f"Délai dépassé ({settings.sandbox_timeout:.0f} s) : "
                                         "boucle infinie ?", "tests": []}
        except OSError as exc:
            return {"erreur_chargement": f"Exécution impossible : {exc}", "tests": []}
        out = proc.stdout or ""
        if "@@RESULT@@" not in out:
            return {"erreur_chargement": (proc.stderr or "Aucun résultat")[-600:], "tests": []}
        res = json.loads(out.split("@@RESULT@@", 1)[1].strip().splitlines()[0])
        res["mode"] = "docker" if use_docker else "subprocess"
        return res


def _summary(res: dict[str, Any]) -> dict[str, Any]:
    tests = res.get("tests", [])
    res["reussis"] = sum(t["statut"] == "reussi" for t in tests)
    res["total"] = len(tests)
    return res


def run_tests(original: str, improved: str | None, tests: str) -> dict[str, Any]:
    if not settings.sandbox_enabled:
        return {"active": False, "raison": "Exécution isolée désactivée (SANDBOX_ENABLED=0)."}
    orig = _summary(_run(original, tests))
    impr = _summary(_run(improved, tests)) if improved else None
    preserved = None
    if impr is not None and not orig.get("erreur_chargement"):
        by_name = {t["nom"]: t["statut"] for t in orig["tests"]}
        regressions = [t["nom"] for t in impr["tests"]
                       if by_name.get(t["nom"]) == "reussi" and t["statut"] != "reussi"]
        fixed = [t["nom"] for t in impr["tests"]
                 if by_name.get(t["nom"]) != "reussi" and t["statut"] == "reussi"]
        preserved = {"regressions": regressions, "corriges": fixed,
                     "comportement_preserve": not regressions}
    return {"active": True, "original": orig, "ameliore": impr, "comparaison": preserved}
