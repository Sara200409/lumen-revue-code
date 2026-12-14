# Lumen — Assistant intelligent de revue de code Python

Lumen relit un programme Python, l'explique selon le niveau de l'utilisateur, détecte les erreurs et les mauvaises pratiques, évalue sa qualité, propose des améliorations justifiées et produit une version améliorée vérifiée.

Il combine une **analyse statique déterministe** (AST, Ruff, règles expertes) et un **modèle de langage spécialisé code** (Qwen2.5-Coder via Ollama ou vLLM), guidés par une base de règles (PEP 8, PEP 20, PEP 257, PEP 484, bonnes pratiques et sécurité).

## Démarrage rapide (Windows)

Prérequis : **Python 3.11 ou plus récent**. L'interface est déjà compilée (`frontend/dist`), Node.js n'est donc nécessaire que pour le mode développement.

```powershell
.\start.ps1
```

Le script crée l'environnement Python, installe les dépendances et ouvre `http://localhost:8000`. Si PowerShell bloque l'exécution du script, lancez :

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Pour activer le modèle de langage local (facultatif, sinon le moteur expert suffit) :

```powershell
ollama pull qwen2.5-coder:7b-instruct
```

Sur une machine sans GPU, `qwen2.5-coder:3b` est plus rapide. Il est reconnu automatiquement et passe en mode « compact ».

### Mode développement

```powershell
.\start.ps1 -Dev
```

L'API tourne sur le port 8000 avec rechargement automatique, l'interface Vite sur `http://localhost:5173`.

### Lancement manuel

```powershell
cd backend; python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; .\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

```powershell
cd frontend; npm install; npm run dev
```

## Fonctionnalités (cahier des charges)

| | Fonctionnalité | Réalisation |
|---|---|---|
| F1 | Soumission | Éditeur Monaco, import ou glisser-déposer d'un `.py`, exemples, tests optionnels |
| F2 | Analyse | Fonctions, classes, boucles, complexité, imbrication et intention probable (avec niveau de confiance) |
| F3 | Explication | 4 niveaux (débutant, étudiant, confirmé, enseignant), explication pas à pas, exécution tracée des variables, glossaire |
| F4 | Détection | Plus de 45 vérifications, chacune typée (erreur, mauvaise pratique, problème potentiel, hors portée) avec sa certitude |
| F5 | Évaluation | 6 critères notés sur 10, score global, radar avant/après |
| F6 | Recommandations | Hiérarchisées par priorité, reliées aux lignes concernées |
| F7 | Justification | Constat, raison, bénéfice, référence (PEP…) et confiance pour chaque recommandation |
| F8 | Version améliorée | Réécriture AST, diff, nouvelle évaluation, changements de comportement signalés, tests rejoués avant/après |

## Architecture

```
① Prétraitement   ast.parse, structure, métriques (Halstead, indice de maintenabilité)
② Analyse statique linter AST maison + Ruff, constats certains
③ Prompt & RAG    BM25 sur la base de règles, prompt structuré (complet ou compact)
④ Modèle          Qwen2.5-Coder en streaming (Ollama / vLLM), JSON imposé
⑤ Post-traitement validation JSON, fusion prudente (hypothèses du LLM plafonnées à « moyenne »)
⑥ Exécution       tests dans un processus isolé (python -I) ou Docker sans réseau
⑦ Rapport         flux SSE : rapport provisoire en ~1 s, puis enrichi par le modèle
```

- `backend/app/pipeline/` : une étape par module (`preprocess`, `static_analysis`, `rag`, `prompt`, `llm`, `postprocess`, `sandbox`, `explainer`, `tracer`, `refactor`, `assessment`, `orchestrator`).
- `backend/app/data/rules.json` : base de règles paraphrasées, avec leurs sources.
- `frontend/src/` : React 19, TypeScript, Tailwind v4, Motion, Monaco (embarqué, fonctionne hors ligne).

### API

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/sante` | État du serveur |
| GET | `/api/moteurs` | Moteurs disponibles (expert, Ollama, vLLM) |
| GET | `/api/exemples` | Programmes d'exemple |
| GET | `/api/regles?q=` | Recherche dans la base de règles |
| POST | `/api/revue` | Revue complète (JSON) |
| POST | `/api/revue/flux` | Revue en flux SSE (étapes, jetons du modèle, rapport) |

Corps : `{"code": "...", "niveau": "etudiant", "moteur": "auto", "tests": "def test_...(): ..."}`.

## Configuration

Copiez `.env.example` en `.env` (chargé par `start.ps1`). Variables principales : `ENGINE`, `OLLAMA_MODEL`, `OPENAI_BASE_URL` (vLLM), `LLM_MODE`, `SANDBOX_MODE`.

## Tests

```powershell
cd backend; .\.venv\Scripts\python -m pytest -q
```

## Limites

L'outil le rappelle dans chaque rapport (onglet Transparence) :

- l'analyse ne remplace pas une relecture humaine ni une vraie suite de tests ;
- l'intention d'un programme est déduite, donc incertaine ;
- les constats proposés par le modèle sont des hypothèses : ils ne sont jamais présentés comme certains ;
- la version améliorée peut changer le comportement (exceptions, cas limites) : ces changements sont listés ;
- le code soumis n'est jamais exécuté, sauf les tests fournis par l'utilisateur, dans un processus isolé et limité dans le temps.
