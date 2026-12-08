"""Contenu du guide : une entrée par page.

Repères : (numéro, x %, y %, titre, explication), positions en % de la capture (2400 × 1500).
"""

PAGES = [
    {
        "kind": "cover",
        "img": "07-apercu",
        "intro": "Ce document présente chaque écran de Lumen, l'assistant de revue de code Python : "
                 "ce que vous voyez, à quoi sert chaque élément et ce qui se passe en coulisse "
                 "quand vous lancez une analyse.",
        "meta": "Captures réalisées sur l'exemple « fil rouge » du cahier des charges : "
                "`def moyenne(l)` · moteur hybride (analyse statique + Qwen2.5-Coder 3B via Ollama).",
    },
    {
        "kind": "text", "sec": "00", "title": "Lumen en une page", "cols": 3,
        "intro": "Lumen relit un programme Python comme le ferait un enseignant attentif : il "
                 "l'explique, repère ce qui ne va pas, note sa qualité, propose des améliorations "
                 "justifiées et fournit une version corrigée. L'écran est partagé en deux.",
        "blocks": [
            ("À gauche : votre code", "L'éditeur où vous collez ou importez votre programme, "
             "l'onglet des tests optionnels et le bouton **Analyser**. Pendant l'analyse, le "
             "**pipeline** s'affiche dessous et montre chaque étape en direct."),
            ("À droite : le rapport", "Six onglets : **Vue d'ensemble**, **Explication**, "
             "**Constats**, **Recommandations**, **Code amélioré** et **Transparence**. Tout est "
             "relié à l'éditeur : cliquer sur un constat surligne les lignes concernées."),
            ("En haut : vos réglages", "Le **niveau** de l'explication (débutant à enseignant), "
             "le **moteur** d'analyse (automatique, expert local, Qwen via Ollama ou vLLM) et "
             "l'**historique** de vos analyses."),
            ("Certain ou hypothèse ?", "Chaque constat indique sa **certitude**. Ce que détectent "
             "les outils (analyseur Python, règles, Ruff) est fiable ; ce que propose le modèle "
             "de langage est présenté comme une hypothèse, plafonnée à « moyenne »."),
            ("Rapide puis enrichi", "Un premier rapport arrive en **1 seconde** grâce à "
             "l'analyse experte. Le modèle Qwen l'enrichit ensuite (explication rédigée, "
             "remarques supplémentaires) : un bandeau violet le signale pendant ce temps."),
            ("Votre code reste chez vous", "Tout tourne sur votre machine. Le code soumis n'est "
             "jamais exécuté, sauf les tests que vous fournissez, dans un processus isolé et "
             "limité dans le temps."),
        ],
    },
    {
        "kind": "pipeline", "sec": "00", "title": "Ce qui se passe quand vous cliquez sur « Analyser »",
        "intro": "L'analyse suit l'architecture hybride en 7 étapes du cahier des charges. Chaque "
                 "étape apparaît dans le panneau **Pipeline d'analyse hybride** avec sa durée.",
        "steps": [
            ("Prétraitement", "Le code est lu par l'analyseur Python (`ast`) : fonctions, "
             "boucles, paramètres, complexité, métriques de maintenabilité."),
            ("Analyse statique", "Plus de 45 règles maison et l'outil Ruff cherchent erreurs et "
             "mauvaises pratiques. Résultats **certains**."),
            ("Prompt & RAG", "Les règles de référence utiles (PEP 8, PEP 257…) sont "
             "retrouvées dans la base et ajoutées à la consigne du modèle."),
            ("Modèle", "Qwen2.5-Coder rédige une explication et des remarques. Ses jetons "
             "s'affichent en direct."),
            ("Vérification", "La réponse du modèle est validée, les doublons écartés, la "
             "version améliorée revérifiée par `ast` et réévaluée."),
            ("Tests isolés", "Si vous avez fourni des tests, ils sont lancés sur l'original et "
             "sur la version améliorée pour comparer."),
            ("Rapport", "Tout est assemblé : explication, constats, notes, recommandations "
             "justifiées, code amélioré et limites."),
        ],
        "note": "Si aucun modèle de langage n'est disponible, Lumen fonctionne quand même avec "
                "son **moteur expert local** : l'étape « Modèle » est simplement ignorée.",
    },
    {
        "sec": "01", "title": "L'écran d'accueil", "img": "01-accueil",
        "intro": "Au démarrage, l'éditeur contient déjà l'exemple « fil rouge » du cahier des "
                 "charges. La partie droite présente l'outil en attendant le premier rapport.",
        "marks": [
            (1, 13.6, 2.9, "Logo Lumen", "Nom de l'application. Tout se passe sur cette page unique."),
            (2, 58.4, 2.9, "Niveau de l'utilisateur", "Débutant, Étudiant, Confirmé ou Enseignant. "
             "Il change le ton et la profondeur de l'explication (F3) : pas à pas détaillé pour un "
             "débutant, synthèse pour un confirmé, version structurée pour un enseignant."),
            (3, 78.2, 2.9, "Moteur d'analyse", "Indique le moteur utilisé et le modèle détecté "
             "(ici `qwen2.5-coder:3b`). Le point vert signale qu'un modèle de langage est prêt."),
            (4, 95.6, 2.9, "Historique", "Rouvre les analyses précédentes, gardées uniquement "
             "dans votre navigateur."),
            (5, 9.2, 7.0, "Onglets de l'éditeur", "`programme.py` contient le code à relire ; "
             "`tests` accueille des tests facultatifs (voir page suivante)."),
            (6, 35.6, 13.2, "Exemples", "Charge un des 7 programmes prêts à analyser."),
            (7, 41.6, 9.8, "Importer un fichier", "Ouvre un fichier `.py` de votre ordinateur. "
             "Vous pouvez aussi le glisser-déposer sur l'éditeur."),
            (8, 24.0, 30.0, "Éditeur de code", "Le même éditeur que VS Code (Monaco) : coloration "
             "Python, numéros de ligne. Après l'analyse, les lignes à problème y sont marquées."),
            (10, 29.6, 95.5, "Bouton Analyser", "Lance la revue (raccourci `Ctrl + Entrée` dans "
             "l'éditeur). Il devient « Arrêter » pendant l'analyse. À gauche : le nombre de lignes."),
            (11, 43.3, 46.1, "Démarrage en un clic", "Analyse directement l'exemple fil rouge."),
            (12, 43.6, 57.5, "Les 8 fonctions de l'outil", "Rappel des fonctionnalités F2 à F8 du "
             "cahier des charges et de l'IA hybride."),
            (13, 43.3, 82.0, "Exemples rapides", "Même liste que le menu Exemples, en accès direct."),
        ],
    },
    {
        "kind": "duo", "sec": "02", "title": "Choisir un exemple et un moteur",
        "intro": "Deux menus déroulants permettent de préparer l'analyse sans rien taper.",
        "imgs": [
            ("02-exemples", [
                (1, 19.6, 13.7, "Exemples prêts à l'emploi", "Chaque exemple cible un cas du "
                 "cahier des charges : le fil rouge, une erreur de syntaxe, un TP plein de pièges, "
                 "une classe, des fonctions récursives, du code dangereux (`eval`) et un code déjà "
                 "propre, pour vérifier que l'outil sait aussi dire quand tout va bien."),
            ], "Menu « Exemples » de l'éditeur", (0, 0, 42, 64)),
            ("03-moteurs", [
                (2, 74.6, 8.0, "Automatique (recommandé)", "Analyse statique + meilleur modèle "
                 "disponible. Le rapport expert arrive tout de suite, le modèle l'enrichit ensuite."),
                (3, 74.6, 15.4, "Moteur expert local", "Règles et réécriture déterministes, sans "
                 "modèle de langage : instantané, hors ligne, toujours le même résultat."),
                (4, 74.6, 22.6, "Qwen2.5-Coder (Ollama)", "Le modèle spécialisé code, exécuté sur "
                 "votre machine. Les modèles de moins de 7 milliards de paramètres passent en mode "
                 "« compact », plus rapide sur processeur."),
                (5, 74.6, 30.2, "Serveur vLLM", "Pour un Qwen hébergé sur un serveur GPU. Grisé tant "
                 "que `OPENAI_BASE_URL` n'est pas configurée."),
            ], "Sélecteur de moteur dans la barre du haut", (52, 0, 100, 40)),
        ],
    },
    {
        "sec": "03", "title": "Ajouter des tests (facultatif)", "img": "04-tests", "crop": (0, 0, 42, 34),
        "intro": "L'onglet `tests` permet de vérifier que la version améliorée se comporte comme "
                 "l'original.",
        "marks": [
            (1, 23.0, 9.8, "Onglet tests", "Écrivez des fonctions `test_...` avec `assert`, "
             "comme avec pytest. La fonction à tester est disponible directement."),
            (2, 29.0, 16.8, "Exemple fourni", "Pour le fil rouge : la moyenne de `[10, 20, 30]` "
             "doit valoir `20.0`, et celle de `[4]` doit valoir `4`."),
        ],
        "note": "Les tests s'exécutent dans un « bac à sable » : un processus Python isolé, avec un "
                "délai maximal (ou un conteneur Docker sans réseau). Le résultat apparaît dans l'onglet "
                "**Code amélioré** : tests réussis sur l'original et sur la version améliorée, et "
                "régressions éventuelles. Sans tests, l'étape « Tests isolés » est simplement ignorée.",
    },
    {
        "sec": "04", "title": "Pendant l'analyse", "img": "05-provisoire",
        "intro": "Dès le clic sur **Analyser**, le panneau du pipeline apparaît sous l'éditeur et "
                 "chaque étape s'allume à son tour.",
        "marks": [
            (1, 17.6, 85.3, "Pipeline d'analyse hybride", "Les 7 étapes de l'architecture, avec un "
             "compteur « 4/7 étapes » en haut à droite."),
            (2, 2.2, 89.4, "Étape terminée", "Coche verte et durée en millisecondes : le "
             "prétraitement et l'analyse statique prennent moins d'une demi-seconde."),
            (3, 19.4, 87.4, "Étape en cours", "L'icône s'illumine. Ici, le modèle Qwen commence à "
             "travailler."),
            (4, 30.6, 87.4, "Tests isolés", "Lancés en parallèle sur l'original et sur la version "
             "améliorée."),
            (5, 33.4, 78.2, "Arrêter", "Interrompt l'analyse à tout moment."),
            (6, 66.0, 47.5, "Chargement", "Affiché moins d'une seconde : le rapport expert "
             "arrive presque immédiatement."),
        ],
    },
    {
        "sec": "04", "title": "Le modèle écrit en direct", "img": "06b-pipeline-zoom", "max_w": 150,
        "intro": "Quand le rapport expert est affiché, Qwen2.5-Coder l'enrichit. Sa réponse "
                 "s'affiche mot à mot dans le panneau du pipeline.",
        "marks": [
            (1, 49.8, 23.2, "Étape Modèle", "Reste allumée tant que le modèle écrit."),
            (2, 40.0, 70.0, "Flux de jetons", "Le texte brut produit par le modèle, au format JSON "
             "imposé : résumé, intention, remarques, conseil."),
            (3, 86.0, 51.3, "Compteur", "Nombre de fragments reçus, temps écoulé et vitesse. Sur un "
             "processeur sans carte graphique, compter environ une minute avec le modèle 3B."),
        ],
        "note": "Pendant ce temps, le rapport reste consultable : un bandeau violet indique qu'il est "
                "**provisoire**. Il est remplacé automatiquement par la version enrichie.",
    },
    {
        "sec": "05", "title": "Onglet « Vue d'ensemble »", "img": "07-apercu", "crop": (42.3, 6.6, 99.6, 99.4),
        "intro": "Le tableau de bord du rapport : la qualité du code en un coup d'œil (F5).",
        "marks": [
            (1, 43.6, 9.8, "Les six onglets", "Vue d'ensemble, Explication, Constats, "
             "Recommandations, Code amélioré, Transparence. Les pastilles comptent les éléments."),
            (2, 96.8, 12.6, "Export", "Télécharge le rapport en **Markdown** (lisible, à rendre "
             "ou partager) ou en **JSON** (données complètes)."),
            (3, 45.0, 15.6, "Score qualité", "Note globale sur 100 et lettre (A à E), moyenne "
             "pondérée des six critères. Ici 71/100, note B."),
            (4, 44.6, 38.2, "Après amélioration", "Le score que la version améliorée obtient "
             "quand Lumen la réanalyse : 71 → 99."),
            (5, 65.6, 16.0, "Radar des critères", "Trait plein : le code actuel. Pointillés : la "
             "version améliorée. Plus la surface est grande, meilleur est le code."),
            (6, 81.8, 17.0, "Compteurs de constats", "Erreurs avérées, mauvaises pratiques et "
             "problèmes potentiels."),
            (7, 81.8, 29.0, "Métriques", "Lignes de code, fonctions, complexité cyclomatique et "
             "indice de maintenabilité (0 à 100)."),
            (8, 43.6, 48.5, "Synthèse", "Une phrase : point fort, axe de progrès prioritaire et "
             "points à revoir."),
            (9, 44.2, 58.6, "Intention probable", "Ce que le programme semble vouloir faire, avec "
             "un niveau de certitude (F2)."),
            (10, 43.6, 67.2, "Évaluation par critère", "Détaillée page suivante."),
        ],
    },
    {
        "sec": "05", "title": "Évaluation par critère et structure", "img": "09-apercu-bas", "crop": (42.3, 6.6, 99.6, 99.4),
        "intro": "Chaque critère du cahier des charges reçoit une note sur 10, une appréciation et "
                 "un commentaire qui renvoie aux constats concernés.",
        "marks": [
            (1, 43.6, 34.3, "Lisibilité", "Noms clairs, longueur des lignes. Ici : le nom « l » "
             "est ambigu."),
            (2, 43.6, 40.8, "Organisation", "Découpage en fonctions aux responsabilités claires."),
            (3, 43.6, 47.4, "Simplicité", "Absence de détours inutiles : boucle sur les indices, "
             "accumulation manuelle…"),
            (4, 43.6, 53.9, "Maintenabilité", "Documentation (docstrings), annotations de types, "
             "complexité."),
            (5, 43.6, 60.4, "Fiabilité", "Risques d'erreur à l'exécution : ici, la division par "
             "zéro si la liste est vide. C'est le critère le plus lourd (25 %)."),
            (6, 43.6, 67.0, "Conventions", "Respect de PEP 8 (nommage, espaces, indentation)."),
            (7, 95.0, 31.5, "Note et appréciation", "Barre colorée, note sur 10 et mot-clé "
             "(Excellente, Correcte, À améliorer…)."),
            (8, 43.6, 77.0, "Structure reconnue", "Les fonctions trouvées avec leur complexité "
             "(CC) et leur ligne, et le nombre de boucles, conditions, try…"),
            (9, 71.0, 77.0, "À garder en tête", "Les limites de l'outil, rappelées dès la "
             "première page du rapport."),
        ],
        "note": "Les notes sont indicatives : elles servent à comparer et à prioriser, pas à "
                "sanctionner. La mention « Appréciation indicative, non normalisée » le rappelle.",
    },
    {
        "sec": "06", "title": "Onglet « Explication »", "img": "10-explication", "crop": (42.3, 6.6, 99.6, 99.4),
        "intro": "Le programme est expliqué selon le niveau choisi (ici **Débutant**), en "
                 "combinant l'analyse du code et le texte rédigé par le modèle (F3).",
        "marks": [
            (1, 43.6, 17.3, "En une phrase", "Le rôle du programme, résumé simplement."),
            (2, 44.2, 26.7, "Intention et certitude", "L'intention déduite des noms et de la "
             "structure, avec trois barres de certitude."),
            (3, 43.6, 34.5, "Explication rédigée par le modèle", "Le texte de Qwen, signalé par "
             "son nom. Il complète l'analyse sans la remplacer."),
            (4, 43.6, 48.5, "Déroulé pas à pas", "Lumen « exécute » la fonction sur un exemple "
             "choisi automatiquement (`l=[10, 20, 30]`), sans jamais lancer votre code."),
            (5, 44.6, 57.8, "Étape courante", "L'instruction de la ligne en cours et son effet "
             "(→ s = 0)."),
            (6, 50.6, 70.4, "Lecteur", "Recommencer, précédent, lecture automatique, suivant."),
            (7, 70.0, 57.8, "Variables", "La valeur de chaque variable à cette étape, et le "
             "résultat final."),
            (8, 44.2, 77.0, "Cas limite testé", "Lumen essaie aussi une liste vide : le programme "
             "plante avec `ZeroDivisionError`, ce qui confirme le constat de division par zéro."),
            (9, 43.6, 87.3, "Explication détaillée", "Pour chaque fonction : paramètres, "
             "intention et déroulement (page suivante)."),
        ],
    },
    {
        "sec": "06", "title": "Le déroulé pas à pas, relié à l'éditeur", "img": "11-explication-trace",
        "intro": "Au fil des étapes, la ligne exécutée est surlignée dans l'éditeur de gauche : on "
                 "voit le code « tourner ».",
        "marks": [
            (1, 26.0, 19.1, "Ligne en cours", "Surlignée en vert dans l'éditeur (ligne 3, la "
             "boucle `for`)."),
            (2, 44.6, 23.4, "Étape 4 sur 8", "Numéro de l'étape et ligne correspondante."),
            (3, 44.6, 30.3, "Effet de l'instruction", "Ici, début d'un tour de boucle : `i = 1`."),
            (4, 69.8, 33.4, "Variable modifiée", "Mise en évidence en vert : `i` vient de changer, "
             "`s` vaut 10 après le premier tour."),
            (5, 69.8, 38.0, "Résultat attendu", "La valeur que renverra la fonction : `20.0`."),
            (6, 43.6, 70.0, "Étapes structurées", "Le déroulement ligne par ligne (L2 à L5), "
             "indenté comme le code : l'instruction de la ligne 4 est dans la boucle."),
        ],
    },
    {
        "sec": "06", "title": "Notions et points clés", "img": "13-explication-notions", "crop": (42.3, 27.5, 99.6, 99.4),
        "intro": "La fin de l'explication sert de mini-cours : le vocabulaire Python utilisé dans "
                 "le programme est défini.",
        "marks": [
            (1, 43.6, 32.7, "Fiche de la fonction", "Lignes concernées (L1-5), paramètres et "
             "intention."),
            (2, 44.4, 49.9, "Étapes du code", "Chaque ligne décrite en français, avec les noms "
             "de variables mis en évidence."),
            (3, 43.6, 64.6, "Notions utilisées", "Définition de chaque mot-clé rencontré (`def`, "
             "`for`, `range`, `return`…). Affiché pour les niveaux débutant et étudiant."),
            (4, 43.6, 90.3, "Points clés", "Résumé chiffré du programme."),
        ],
        "note": "Au niveau **Confirmé**, l'explication est plus courte (pas de pas à pas ni de "
                "trace). Au niveau **Enseignant**, elle est structurée pour être réutilisée en cours.",
    },
    {
        "sec": "07", "title": "Onglet « Constats »", "img": "14-constats", "crop": (42.3, 6.6, 99.6, 99.4),
        "intro": "Tout ce qui a été détecté (F4), du plus important au moins important. Chaque "
                 "constat indique sa nature et sa certitude.",
        "marks": [
            (1, 44.0, 15.5, "Filtres par type", "Tous, Erreurs, Pratiques (mauvaises pratiques), "
             "Potentiels (problèmes logiques possibles), Hors portée."),
            (2, 84.2, 15.5, "Seulement les constats certains", "Masque les hypothèses pour ne "
             "garder que ce qui est sûr."),
            (3, 44.0, 21.4, "Ligne concernée", "Cliquer sur la carte surligne ces lignes dans "
             "l'éditeur."),
            (4, 48.5, 18.6, "Type", "Erreur (rouge), Pratique (orange), Potentiel (violet), Hors "
             "portée (gris)."),
            (5, 89.4, 21.4, "Certitude", "Élevée, moyenne ou faible. Les constats proposés par le "
             "modèle ne dépassent jamais « moyenne »."),
            (6, 44.0, 27.0, "Code, source et critère", "Identifiant de la règle (`ANN001`), outil "
             "qui l'a trouvée (Analyse AST, Ruff, Qwen), gravité et critère touché."),
            (7, 44.0, 81.5, "Problème potentiel", "La division par zéro dépend de votre intention "
             "(une liste vide est-elle possible ?) : certitude « moyenne »."),
            (8, 44.0, 96.3, "Rappel", "Une absence de remarque n'est pas une preuve de correction."),
        ],
    },
    {
        "sec": "07", "title": "Un constat, ses lignes dans l'éditeur", "img": "15-constats-focus",
        "intro": "Constats et éditeur sont reliés dans les deux sens : des repères colorés "
                 "signalent les lignes à problème, et un clic sur un constat les met en évidence.",
        "marks": [
            (1, 43.6, 20.8, "Constat sélectionné", "La carte est encadrée ; les autres constats "
             "de la même ligne le sont aussi."),
            (2, 26.0, 14.6, "Ligne mise en évidence", "La ligne 1 est surlignée dans l'éditeur."),
            (3, 3.4, 26.0, "Points dans la marge", "Un point par ligne concernée, de la couleur "
             "du type : orange pour une mauvaise pratique, violet pour un problème potentiel, "
             "rouge pour une erreur."),
            (4, 39.4, 26.0, "Barre de défilement", "Les mêmes couleurs, pour repérer les "
             "problèmes dans un long fichier."),
        ],
    },
    {
        "sec": "08", "title": "Onglet « Recommandations »", "img": "16-recommandations", "crop": (42.3, 6.6, 99.6, 99.4),
        "intro": "Les améliorations proposées (F6), classées par priorité. Chacune est justifiée "
                 "(F7) : on sait pourquoi la faire et ce qu'elle apporte.",
        "marks": [
            (1, 43.6, 16.4, "Résumé", "Nombre de recommandations et combien sont déjà intégrées "
             "à la version améliorée."),
            (2, 44.4, 20.1, "Voir la version améliorée", "Raccourci vers l'onglet Code amélioré."),
            (3, 43.6, 26.0, "Groupes de priorité", "Élevée (fiabilité), moyenne, faible : on "
             "commence par le haut."),
            (4, 44.4, 31.4, "Recommandation R1", "Action à mener, ligne visée, type du constat "
             "lié, niveau de confiance et mention « appliquée »."),
            (5, 44.4, 38.7, "Constat", "Le problème observé, avec la ligne."),
            (6, 71.0, 38.7, "Pourquoi", "La raison de la recommandation."),
        ],
    },
    {
        "sec": "08", "title": "Justification complète d'une recommandation", "img": "17-recommandations-suite", "crop": (42.3, 6.6, 99.6, 99.4),
        "intro": "La suite de la carte R1 et la liste des autres recommandations, repliées.",
        "marks": [
            (1, 44.4, 21.1, "Bénéfice attendu", "Ce que l'on gagne à appliquer la recommandation."),
            (2, 71.0, 21.1, "Référence", "La règle d'où vient le conseil (PEP 8, PEP 257, "
             "bonnes pratiques…), retrouvée dans la base de règles, avec un lien vers la source."),
            (3, 44.4, 35.0, "Code concerné", "L'extrait du programme visé."),
            (4, 43.6, 45.5, "Priorité moyenne", "Renommage et simplification des boucles."),
            (5, 63.4, 50.3, "Appliquée", "La recommandation est déjà intégrée à la version "
             "améliorée."),
            (6, 96.2, 53.2, "Déplier", "Chaque carte s'ouvre pour afficher sa justification."),
            (7, 43.6, 77.3, "Priorité faible", "Documentation et annotations de types."),
        ],
    },
    {
        "sec": "09", "title": "Onglet « Code amélioré »", "img": "18-ameliore", "crop": (42.3, 6.6, 99.6, 99.4),
        "intro": "La version améliorée du programme (F8), comparée ligne à ligne à l'original et "
                 "vérifiée automatiquement.",
        "marks": [
            (1, 44.2, 16.1, "Score avant → après", "La version améliorée est réanalysée : 71 → 99, "
             "plus aucun constat restant."),
            (2, 77.0, 16.1, "Copier et télécharger", "Copie le code ou le télécharge en `.py`."),
            (3, 87.6, 19.6, "Utiliser cette version", "Remplace le code de l'éditeur par la "
             "version améliorée, pour la relancer ou continuer à la modifier."),
            (4, 44.2, 22.0, "Original / Proposé", "Comparaison côte à côte : lignes supprimées en "
             "rouge, ajoutées en vert. « Vérifié par AST » : le code proposé est du Python valide."),
            (5, 44.2, 51.2, "Changements de comportement", "Ce qui change pour les utilisateurs de "
             "la fonction, à valider par vous : nom du paramètre, `ValueError` au lieu de "
             "`ZeroDivisionError`."),
            (6, 43.6, 68.3, "Changements appliqués", "La liste des transformations (page suivante)."),
        ],
    },
    {
        "sec": "09", "title": "Changements appliqués et tests", "img": "20-ameliore-tests", "crop": (42.3, 26.0, 99.6, 99.4),
        "intro": "Chaque transformation est listée avec ses lignes, puis les tests fournis sont "
                 "rejoués sur les deux versions.",
        "marks": [
            (1, 43.6, 49.0, "Changements appliqués", "Renommage, parcours direct, `sum()`, garde "
             "contre la liste vide, docstring, annotations de types."),
            (2, 75.5, 52.3, "Lignes concernées", "Les numéros de ligne de chaque changement."),
            (3, 43.6, 78.3, "Tests exécutés dans un bac à sable", "Les tests de l'onglet `tests`, "
             "lancés dans un processus isolé (mode `subprocess`)."),
            (4, 44.4, 82.3, "Verdict", "« Comportement préservé » : aucun test qui réussissait "
             "n'échoue avec la version améliorée. Sinon, les régressions sont listées."),
            (5, 44.6, 87.4, "Original", "2 tests réussis sur 2."),
            (6, 71.0, 87.4, "Amélioré", "2 tests réussis sur 2."),
        ],
    },
    {
        "sec": "10", "title": "Onglet « Transparence »", "img": "21-transparence", "crop": (42.3, 6.6, 99.6, 99.4),
        "intro": "Comment le rapport a été produit : moteur, vérifications, durée de chaque étape "
                 "et règles utilisées. Rien n'est caché.",
        "marks": [
            (1, 43.6, 16.6, "Moteur", "Moteur et modèle utilisés (Qwen2.5-Coder 3B), mode du "
             "prompt (compact pour un petit modèle), jetons lus et écrits, durées."),
            (2, 71.2, 16.6, "Vérifications", "Code soumis valide, version améliorée valide, "
             "réponse du modèle au bon format JSON."),
            (3, 72.2, 28.6, "Fusion du modèle", "Combien de constats et recommandations le modèle "
             "a ajoutés, avec une certitude plafonnée à « moyenne »."),
            (4, 43.6, 49.0, "Chronologie du pipeline", "Durée et résultat de chaque étape. La "
             "barre longue montre que le modèle prend presque tout le temps."),
            (5, 43.6, 80.5, "Règles de référence", "Les règles retrouvées dans la base (RAG) et "
             "envoyées au modèle, chacune reliée aux constats qui l'ont appelée."),
        ],
    },
    {
        "sec": "10", "title": "Prompt et limites", "img": "23-transparence-limites", "crop": (42.3, 6.6, 99.6, 99.4),
        "intro": "On peut lire exactement ce qui a été envoyé au modèle, et les limites de l'outil.",
        "marks": [
            (1, 44.4, 16.3, "Fiche de règle", "Source (PEP 8, bonnes pratiques…), titre, contenu "
             "paraphrasé et lien vers le texte original."),
            (2, 44.4, 27.7, "Lien avec les constats", "« liée aux constats C5 » : la règle a été "
             "choisie à cause de ce constat."),
            (3, 43.6, 36.6, "Prompt envoyé au modèle", "Le niveau du public, les constats déjà "
             "établis (pour que le modèle ne les répète pas) et le code numéroté."),
            (4, 43.6, 74.3, "Limites et précautions d'usage", "Une aide, pas une garantie ; les "
             "hypothèses dépendent de votre intention ; toute modification doit être relue et "
             "testée ; seule la portée du code soumis est évaluée."),
        ],
    },
    {
        "sec": "11", "title": "Historique et export", "img": "24-historique", "crop": (76.8, 0, 100, 18),
        "intro": "Le bouton en haut à droite ouvre l'historique des analyses.",
        "marks": [
            (1, 77.7, 3.0, "Historique", "Les 12 dernières analyses, enregistrées seulement dans "
             "ce navigateur : rien n'est envoyé ailleurs."),
            (2, 95.8, 5.2, "Effacer", "Vide l'historique."),
            (3, 77.7, 9.9, "Une analyse", "Nom de la fonction principale, date, heure et niveau. "
             "Un clic recharge le code et relance l'analyse."),
            (4, 97.2, 7.4, "Score", "Le score obtenu à l'époque, pour suivre ses progrès."),
        ],
        "note": "Pour garder une trace écrite, utilisez les boutons d'export de la barre des "
                "onglets : **Markdown** pour un rapport lisible (synthèse, explication, critères, "
                "constats, recommandations justifiées, version améliorée, limites) ou **JSON** "
                "pour l'ensemble des données.",
    },
    {
        "sec": "12", "title": "Cas d'un programme avec une erreur de syntaxe", "img": "26-syntaxe-constats",
        "intro": "Exemple « Erreur de syntaxe » (deux-points oubliés), analysé au niveau "
                 "**Confirmé** avec le **moteur expert local**.",
        "marks": [
            (1, 77.0, 2.9, "Moteur expert local", "Sans modèle de langage : réponse en quelques "
             "millisecondes."),
            (2, 1.7, 14.5, "Ligne en erreur", "Point et surlignage rouges sur la ligne 1."),
            (3, 44.9, 20.8, "Erreur certaine", "Badge « Erreur », certitude élevée : c'est "
             "l'analyseur de Python lui-même qui la détecte."),
            (4, 68.5, 19.6, "Explication en français", "Ce qui manque probablement (les "
             "deux-points en fin de ligne), puis le message original de Python."),
            (5, 44.0, 28.6, "Source", "`E999`, « Analyseur syntaxique », gravité critique."),
            (6, 32.2, 89.5, "Étapes adaptées", "Pas de tests ni de réécriture possible tant que "
             "le code ne s'analyse pas : « Tests isolés » est marqué comme ignoré."),
        ],
        "note": "Une version améliorée n'est proposée que pour un code valide : corrigez d'abord "
                "l'erreur, puis relancez l'analyse.",
    },
    {
        "kind": "text", "sec": "13", "title": "En résumé", "cols": 3,
        "blocks": [
            ("Lancer Lumen", "Double-cliquez sur `start.ps1` (ou `.\\start.ps1` dans "
             "PowerShell). L'interface s'ouvre sur `http://localhost:8000`. Pour le modèle de "
             "langage : `ollama pull qwen2.5-coder:3b` (ou `7b-instruct` avec une carte graphique)."),
            ("Parcours conseillé", "1. Collez ou importez votre code. 2. Choisissez votre niveau. "
             "3. Cliquez sur Analyser. 4. Lisez la **Vue d'ensemble**, puis les **Constats** par "
             "ordre de priorité. 5. Appliquez les **Recommandations** ou utilisez le **Code "
             "amélioré** après l'avoir relu."),
            ("Les couleurs", "**Rouge** : erreur avérée. **Orange** : mauvaise pratique. "
             "**Violet** : problème potentiel (hypothèse). **Gris** : hors portée. **Vert** : "
             "ce qui va bien ou ce qui a été ajouté."),
            ("Certitude", "**Élevée** : détecté par un outil, fiable. **Moyenne** : dépend de "
             "votre intention, ou proposé par le modèle. **Faible** : piste à vérifier. Un "
             "constat du modèle n'est jamais présenté comme certain."),
            ("Les 4 niveaux", "**Débutant** : pas à pas, vocabulaire défini. **Étudiant** : "
             "détaillé et relié aux principes. **Confirmé** : synthétique. **Enseignant** : "
             "structuré, réutilisable en cours."),
            ("Ce que Lumen ne fait pas", "Il ne garantit pas l'absence d'erreur, n'exécute pas "
             "votre programme (seulement vos tests, isolés) et n'évalue que le code soumis. "
             "Relisez et testez toujours une modification avant de l'adopter."),
        ],
    },
]
