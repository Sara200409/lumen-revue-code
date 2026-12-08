"""Tests du pipeline (moteur expert : déterministe, sans LLM)."""
import pytest
from fastapi.testclient import TestClient

from app.data.examples import EXAMPLES
from app.main import app
from app.pipeline import postprocess, preprocess
from app.pipeline.orchestrator import review

FIL_ROUGE = """def moyenne(l):
    s = 0
    for i in range(len(l)):
        s = s + l[i]
    return s / len(l)
"""

@pytest.fixture(scope="module")
def rapport():
    return review(FIL_ROUGE, "etudiant", "expert")


def test_constats_fil_rouge(rapport):
    codes = {c["code"] for c in rapport["constats"]}
    assert {"E741", "SIM-RANGE-LEN", "ACCUMULATEUR", "DIV-LEN", "D103", "ANN001"} <= codes
    div = next(c for c in rapport["constats"] if c["code"] == "DIV-LEN")
    assert div["type"] == "probleme_potentiel" and div["ligne"] == 5


def test_version_amelioree_identique_au_cahier_des_charges(rapport):
    code = rapport["code_ameliore"]
    assert code.startswith("def moyenne(valeurs: list[float]) -> float:")
    assert "if not valeurs:" in code and "raise ValueError" in code
    assert code.rstrip().endswith("return sum(valeurs) / len(valeurs)")
    assert rapport["syntaxe_valide"]
    assert rapport["changements_de_comportement"], "le passage à ValueError doit être signalé"


def test_score_progresse(rapport):
    assert rapport["apres"]["score_global"] > rapport["evaluation"]["score_global"]
    assert set(rapport["evaluation"]["criteres"]) == {
        "lisibilite", "organisation", "simplicite", "maintenabilite", "fiabilite", "conventions"}


def test_recommandations_justifiees(rapport):
    recos = rapport["recommandations"]
    assert recos and recos[0]["priorite"] == "elevee"
    for r in recos:
        j = r["justification"]
        assert j["constat"] and j["raison"] and j["confiance"] in {"elevee", "moyenne", "faible"}


def test_explication_et_trace(rapport):
    ex = rapport["explication"]
    assert "moyenne" in ex["intention"]
    assert ex["traces"] and ex["traces"][0]["etapes"]


def test_niveau_confirme_plus_court():
    deb = review(FIL_ROUGE, "debutant", "expert")["explication"]
    conf = review(FIL_ROUGE, "confirme", "expert")["explication"]
    assert sum(len(d["etapes"]) for d in deb["details"]) > sum(len(d["etapes"]) for d in conf["details"])


def test_erreur_de_syntaxe():
    r = review("def f(:\n    return 1\n", "debutant", "expert")
    assert not r["syntaxe_valide"]
    assert any(c["type"] == "erreur" and c["certitude"] == "elevee" for c in r["constats"])


def test_entree_vide_refusee():
    with pytest.raises(preprocess.InputError):
        review("   ", "etudiant", "expert")


@pytest.mark.parametrize("ex", EXAMPLES, ids=[e["id"] for e in EXAMPLES])
def test_exemples(ex):
    r = review(ex["code"], ex["niveau"], "expert", ex.get("tests") or None)
    assert 0 <= r["evaluation"]["score_global"] <= 100
    if r["code_ameliore"]:
        assert postprocess.is_valid_python(r["code_ameliore"])[0]
    if r["tests"] and r["tests"].get("comparaison"):
        assert not r["tests"]["comparaison"]["regressions"]


def test_extract_json():
    assert postprocess.extract_json('Voici :\n```json\n{"a": 1}\n```') == {"a": 1}
    assert postprocess.extract_json("pas de json") is None


def test_api():
    client = TestClient(app)
    assert client.get("/api/sante").json()["statut"] == "ok"
    assert client.get("/api/exemples").json()
    r = client.post("/api/revue", json={"code": FIL_ROUGE, "niveau": "etudiant", "moteur": "expert"})
    assert r.status_code == 200 and r.json()["evaluation"]["grade"]
    assert client.post("/api/revue", json={"code": "", "niveau": "etudiant"}).status_code in (400, 422)
