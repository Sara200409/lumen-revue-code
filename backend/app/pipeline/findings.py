"""Modèle commun des constats (F4) et catalogue de recommandations (F6/F7)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

# Nature du constat — reprend le Tableau 6 du document de conception.
ERREUR = "erreur"                    # erreur avérée, objectivement détectable
MAUVAISE_PRATIQUE = "mauvaise_pratique"
PROBLEME_POTENTIEL = "probleme_potentiel"  # dépend de l'intention : à confirmer
HORS_PORTEE = "hors_portee"          # dépend d'éléments absents du code fourni

CERTITUDE_ORDER = {"elevee": 3, "moyenne": 2, "faible": 1}
SEVERITE_ORDER = {"critique": 4, "majeure": 3, "mineure": 2, "info": 1}


@dataclass
class Finding:
    code: str
    type: str
    titre: str
    description: str
    ligne: int
    certitude: str = "elevee"
    severite: str = "mineure"
    source: str = "analyse_statique"
    fin_ligne: int | None = None
    colonne: int | None = None
    critere: str = "conventions"  # critère d'évaluation impacté
    symbole: str | None = None    # nom concerné (variable, import…)
    id: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if d["fin_ligne"] is None:
            d["fin_ligne"] = d["ligne"]
        return d


# --------------------------------------------------------------------------- catalogue
# Pour chaque code : action proposée, raison, bénéfice, priorité, référence (id de règle RAG).
CATALOGUE: dict[str, dict[str, Any]] = {
    "E999": dict(priorite="elevee", action="Corriger l'erreur de syntaxe",
                 raison="Tant que le code n'est pas syntaxiquement valide, Python refuse de "
                        "l'exécuter : aucune autre analyse n'est fiable.",
                 benefice="Un programme qui peut enfin être exécuté et testé.",
                 regle=None),
    "E741": dict(priorite="moyenne", action="Renommer la variable ambiguë « {symbole} »",
                 raison="La lettre « {symbole} » se confond aisément avec les chiffres 1 ou 0 "
                        "dans de nombreuses polices ; le guide PEP 8 déconseille ce nom.",
                 benefice="Lecture plus rapide et rôle de la variable explicite.",
                 regle="pep8-noms-ambigus"),
    "NOM-COURT": dict(priorite="faible", action="Donner un nom descriptif à « {symbole} »",
                      raison="Un nom d'une seule lettre n'indique pas le rôle de la donnée.",
                      benefice="Le code se lit sans devoir reconstituer le sens des variables.",
                      regle="pep8-noms-descriptifs"),
    "N802": dict(priorite="faible", action="Renommer « {symbole} » en snake_case",
                 raison="PEP 8 réserve le snake_case aux fonctions et variables.",
                 benefice="Un style homogène avec l'écosystème Python.",
                 regle="pep8-nommage-fonctions"),
    "N801": dict(priorite="faible", action="Renommer la classe « {symbole} » en CapWords",
                 raison="PEP 8 recommande la convention CapWords pour les classes.",
                 benefice="On distingue d'un coup d'œil classes et fonctions.",
                 regle="pep8-nommage-classes"),
    "F401": dict(priorite="faible", action="Supprimer l'importation inutilisée « {symbole} »",
                 raison="Ce module est importé mais jamais utilisé.",
                 benefice="Moins de dépendances apparentes, chargement plus léger.",
                 regle="bp-import-inutilise"),
    "F403": dict(priorite="moyenne", action="Remplacer « import * » par des imports explicites",
                 raison="L'importation joker rend l'origine des noms impossible à suivre et "
                        "peut écraser des noms existants.",
                 benefice="Des dépendances explicites et aucun conflit de noms caché.",
                 regle="pep8-imports"),
    "F841": dict(priorite="faible", action="Utiliser ou supprimer la variable « {symbole} »",
                 raison="La variable est affectée mais jamais lue.",
                 benefice="Moins de code mort, intention plus claire.",
                 regle="bp-variable-inutilisee"),
    "F821": dict(priorite="elevee", action="Définir ou importer le nom « {symbole} »",
                 raison="Ce nom n'est ni défini ni importé : la ligne lèvera NameError.",
                 benefice="Supprime une erreur certaine à l'exécution.",
                 regle="bp-nom-indefini"),
    "B006": dict(priorite="elevee", action="Remplacer la valeur par défaut mutable de "
                                           "« {symbole} » par None",
                 raison="La valeur par défaut est créée une seule fois et partagée entre "
                        "tous les appels : ses modifications persistent d'un appel à l'autre.",
                 benefice="Chaque appel repart d'un objet neuf ; fin d'un bogue difficile à "
                          "diagnostiquer.",
                 regle="bp-defaut-mutable"),
    "E722": dict(priorite="elevee", action="Préciser l'exception interceptée",
                 raison="« except: » intercepte tout, y compris KeyboardInterrupt et "
                        "SystemExit, et masque les vraies erreurs.",
                 benefice="Seules les erreurs prévues sont traitées ; les autres restent "
                          "visibles.",
                 regle="pep8-except-nu"),
    "S110": dict(priorite="elevee", action="Ne pas ignorer l'exception silencieusement",
                 raison="Un bloc except qui ne contient que pass fait disparaître l'erreur "
                        "sans trace.",
                 benefice="Les défauts restent diagnosticables (journalisation, message, "
                          "relance).",
                 regle="bp-exceptions-silencieuses"),
    "BLE001": dict(priorite="moyenne", action="Intercepter une exception plus précise que "
                                              "Exception",
                   raison="Intercepter Exception regroupe des erreurs de natures très "
                          "différentes dans un même traitement.",
                   benefice="Un traitement adapté à chaque erreur réellement attendue.",
                   regle="bp-exceptions-silencieuses"),
    "E711": dict(priorite="faible", action="Comparer à None avec « is » / « is not »",
                 raison="L'égalité == peut être redéfinie par une classe ; is teste "
                        "l'identité, ce qui est le sens voulu pour None.",
                 benefice="Comparaison exacte et idiomatique.",
                 regle="pep8-comparaison-none"),
    "E712": dict(priorite="faible", action="Supprimer la comparaison à True/False",
                 raison="Une condition est déjà booléenne : la comparer à True est redondant.",
                 benefice="Conditions plus courtes et plus lisibles.",
                 regle="pep8-comparaison-bool"),
    "E721": dict(priorite="faible", action="Utiliser isinstance() pour tester le type",
                 raison="type(x) == T ignore l'héritage.",
                 benefice="Le test accepte aussi les sous-classes, comme attendu en général.",
                 regle="pep8-isinstance"),
    "LEN-COMPARE": dict(priorite="faible", action="Tester la séquence par sa valeur de vérité",
                        raison="PEP 8 recommande « if not seq: » plutôt que "
                               "« if len(seq) == 0: ».",
                        benefice="Une condition plus courte et idiomatique.",
                        regle="pep8-sequences-vides"),
    "SIM-RANGE-LEN": dict(priorite="moyenne",
                          action="Parcourir directement les éléments de « {symbole} »",
                          raison="La boucle sur range(len(...)) n'utilise l'indice que pour "
                                 "accéder aux éléments : c'est une construction peu idiomatique.",
                          benefice="Boucle plus lisible, sans risque d'erreur de borne.",
                          regle="bp-enumerate"),
    "ACCUMULATEUR": dict(priorite="moyenne", action="Remplacer la boucle d'accumulation par "
                                                    "sum()",
                         raison="La boucle ne fait qu'additionner les éléments : la fonction "
                                "intégrée sum() exprime exactement cette intention.",
                         benefice="Code plus court, plus clair et généralement plus rapide.",
                         regle="bp-builtins-sum"),
    "A001": dict(priorite="moyenne", action="Renommer « {symbole} » qui masque une fonction "
                                            "intégrée",
                 raison="« {symbole} » est le nom d'une fonction intégrée de Python ; elle "
                        "devient inaccessible dans cette portée.",
                 benefice="Évite des erreurs déroutantes du type « object is not callable ».",
                 regle="bp-masquer-builtin"),
    "D103": dict(priorite="faible", action="Ajouter une docstring à « {symbole} »",
                 raison="Sans documentation, il faut lire tout le corps pour comprendre le rôle, "
                        "les paramètres et le résultat.",
                 benefice="Compréhension immédiate, aide affichée par les éditeurs et help().",
                 regle="pep257-docstrings"),
    "D101": dict(priorite="faible", action="Ajouter une docstring à la classe « {symbole} »",
                 raison="Le rôle de la classe et de ses attributs n'est pas documenté.",
                 benefice="Une classe utilisable sans lire son implémentation.",
                 regle="pep257-docstrings"),
    "ANN": dict(priorite="faible", action="Ajouter des annotations de types à « {symbole} »",
                raison="La signature ne dit pas quels types sont attendus ni renvoyés.",
                benefice="Documentation vivante et détection d'incohérences par mypy/l'éditeur.",
                regle="pep484-annotations"),
    "C901": dict(priorite="moyenne", action="Réduire la complexité de « {symbole} »",
                 raison="La fonction comporte de nombreux chemins d'exécution : elle est "
                        "difficile à comprendre et à tester exhaustivement.",
                 benefice="Des fonctions plus petites, testables séparément.",
                 regle="pep20-simple"),
    "IMBRICATION": dict(priorite="moyenne", action="Réduire l'imbrication dans « {symbole} »",
                        raison="Des blocs imbriqués sur de nombreux niveaux obligent à garder "
                               "beaucoup de contexte en tête.",
                        benefice="Un flux plus plat grâce aux retours anticipés "
                                 "(clauses de garde) ou à l'extraction de fonctions.",
                        regle="pep20-simple"),
    "FONCTION-LONGUE": dict(priorite="moyenne", action="Découper la fonction « {symbole} »",
                            raison="La fonction est longue et assume probablement plusieurs "
                                   "responsabilités.",
                            benefice="Des fonctions courtes, nommées et réutilisables.",
                            regle="bp-responsabilite-unique"),
    "PLR0913": dict(priorite="faible", action="Réduire le nombre de paramètres de "
                                              "« {symbole} »",
                    raison="Beaucoup de paramètres rendent les appels fragiles.",
                    benefice="Des appels plus simples, moins d'erreurs d'ordre d'arguments.",
                    regle="bp-trop-arguments"),
    "PLW0603": dict(priorite="moyenne", action="Éviter « global {symbole} »",
                    raison="Une fonction qui modifie une variable globale crée une dépendance "
                           "cachée.",
                    benefice="Des fonctions prévisibles, dont le résultat ne dépend que de "
                             "leurs paramètres.",
                    regle="bp-global"),
    "S307": dict(priorite="elevee", action="Remplacer {symbole}() par une alternative sûre",
                 raison="{symbole}() exécute du code arbitraire : appliqué à une donnée externe, "
                        "c'est une faille d'injection.",
                 benefice="Suppression d'un risque de sécurité majeur.",
                 regle="sec-eval"),
    "SIM115": dict(priorite="moyenne", action="Ouvrir le fichier avec « with open(...) »",
                   raison="Sans gestionnaire de contexte, le fichier peut rester ouvert si une "
                          "exception survient.",
                   benefice="Fermeture garantie de la ressource.",
                   regle="bp-with-open"),
    "E501": dict(priorite="faible", action="Raccourcir les lignes trop longues",
                 raison="PEP 8 recommande au plus 79 caractères par ligne.",
                 benefice="Relecture confortable, y compris en affichage côte à côte.",
                 regle="pep8-longueur-ligne"),
    "W291": dict(priorite="faible", action="Supprimer les espaces en fin de ligne",
                 raison="Ces espaces invisibles polluent les différences entre versions.",
                 benefice="Historique de modifications plus propre.",
                 regle="pep8-espaces"),
    "E702": dict(priorite="faible", action="Placer une seule instruction par ligne",
                 raison="Plusieurs instructions sur une ligne compliquent la lecture du flux.",
                 benefice="Un flux d'exécution facile à suivre.",
                 regle="pep8-plusieurs-instructions"),
    "DIV-LEN": dict(priorite="elevee", action="Traiter explicitement le cas où « {symbole} » "
                                              "est vide",
                    raison="Sans garde, un appel avec une séquence vide provoque une "
                           "ZeroDivisionError peu explicite.",
                    benefice="Un comportement défini et un message d'erreur clair.",
                    regle="bp-division-zero"),
    "INDEX-VIDE": dict(priorite="moyenne", action="Vérifier que « {symbole} » n'est pas vide "
                                                  "avant d'accéder à ses éléments",
                       raison="L'accès par indice échoue avec IndexError sur une séquence vide.",
                       benefice="Un cas limite traité explicitement.",
                       regle="bp-division-zero"),
    "MODIF-ITERATION": dict(priorite="elevee", action="Ne pas modifier « {symbole} » pendant "
                                                      "son parcours",
                            raison="Modifier une liste pendant qu'on la parcourt décale les "
                                   "indices : des éléments sont sautés.",
                            benefice="Un parcours fiable (copie ou compréhension de liste).",
                            regle="bp-modif-iteration"),
    "BOUCLE-INFINIE": dict(priorite="elevee", action="Ajouter une condition de sortie à la "
                                                     "boucle",
                           raison="La boucle while True ne contient ni break, ni return, "
                                  "ni raise.",
                           benefice="Le programme se termine.",
                           regle="bp-boucle-infinie"),
    "INPUT-CONVERSION": dict(priorite="moyenne", action="Valider la saisie avant de la "
                                                        "convertir",
                             raison="int(input()) lève ValueError si l'utilisateur saisit "
                                    "autre chose qu'un nombre.",
                             benefice="Un programme qui résiste aux saisies inattendues.",
                             regle="bp-input-conversion"),
    "RET-INCOHERENT": dict(priorite="moyenne", action="Rendre les retours de « {symbole} » "
                                                      "cohérents",
                           raison="Certains chemins renvoient une valeur, d'autres None "
                                  "implicitement.",
                           benefice="Un résultat toujours défini pour l'appelant.",
                           regle="pep8-return-coherent"),
    "CODE-INACCESSIBLE": dict(priorite="moyenne", action="Supprimer ou déplacer le code "
                                                         "inaccessible",
                              raison="Ces instructions suivent un return/raise/break et ne "
                                     "seront jamais exécutées.",
                              benefice="Une logique conforme à l'intention.",
                              regle="bp-code-inaccessible"),
    "F632": dict(priorite="elevee", action="Remplacer « is » par « == » pour comparer des "
                                           "valeurs",
                 raison="is compare l'identité des objets, pas leur valeur.",
                 benefice="Une comparaison au résultat fiable.",
                 regle="bp-is-litteral"),
    "F631": dict(priorite="elevee", action="Retirer les parenthèses de l'assert",
                 raison="assert (condition, message) teste un tuple non vide : toujours vrai.",
                 benefice="L'assertion vérifie réellement la condition.",
                 regle="bp-assert-tuple"),
    "SIM103": dict(priorite="faible", action="Renvoyer directement la condition",
                   raison="if cond: return True else: return False équivaut à return cond.",
                   benefice="Code plus court et intention plus claire.",
                   regle="bp-return-bool"),
    "CONCAT-STR": dict(priorite="faible", action="Utiliser une f-string",
                       raison="La concaténation avec + et str() est verbeuse.",
                       benefice="Formatage plus lisible.",
                       regle="bp-fstring"),
    "HORS-PORTEE": dict(priorite="faible", action="Vérifier le comportement des dépendances "
                                                  "externes",
                        raison="Le comportement dépend de modules ou de données absents du "
                               "code soumis.",
                        benefice="Une revue consciente de sa portée.",
                        regle=None),
}

GENERIC = dict(priorite="faible", action="Corriger : {titre}",
               raison="{description}", benefice="Un code plus conforme aux bonnes pratiques.",
               regle=None)


def catalogue_for(code: str) -> dict[str, Any]:
    if code in CATALOGUE:
        return CATALOGUE[code]
    if code.startswith("ANN"):
        return CATALOGUE["ANN"]
    if code.startswith("A00"):
        return CATALOGUE["A001"]
    return GENERIC
