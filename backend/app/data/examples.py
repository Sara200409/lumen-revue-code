"""Exemples prêts à l'emploi, dont l'exemple fil rouge du document de conception."""

EXAMPLES = [
    {
        "id": "fil-rouge",
        "titre": "Fil rouge : moyenne()",
        "description": "L'exemple du document de conception : fonctionne pour une liste non vide "
                       "mais présente plusieurs points perfectibles.",
        "niveau": "debutant",
        "code": """def moyenne(l):
    s = 0
    for i in range(len(l)):
        s = s + l[i]
    return s / len(l)
""",
        "tests": """def test_liste_simple():
    assert moyenne([10, 20, 30]) == 20.0

def test_un_element():
    assert moyenne([4]) == 4
""",
    },
    {
        "id": "syntaxe",
        "titre": "Erreur de syntaxe",
        "description": "Un deux-points oublié : erreur objectivement détectable.",
        "niveau": "debutant",
        "code": """def moyenne(l)
    s = 0
    for i in range(len(l)):
        s = s + l[i]
    return s / len(l)
""",
        "tests": "",
    },
    {
        "id": "tp-notes",
        "titre": "TP étudiant : gestion de notes",
        "description": "Un script de TP qui fonctionne… mais cumule les pièges classiques.",
        "niveau": "etudiant",
        "code": """import os
import math

notes = []

def ajouterNote(n, liste=[]):
    liste.append(n)
    return liste

def meilleure_note(notes):
    max = notes[0]
    for i in range(len(notes)):
        if notes[i] > max:
            max = notes[i]
    return max

def est_admis(moyenne):
    if moyenne >= 10 == True:
        return True
    else:
        return False

def lire_notes(chemin):
    try:
        f = open(chemin)
        lignes = f.readlines()
        return [float(x) for x in lignes]
    except:
        pass

def compter_reussites(notes):
    compteur = 0
    for note in notes:
        if note >= 10:
            compteur += 1
    resultat = compteur
    return compteur

total = 0
for x in [12, 8, 15]:
    total = total + x
print("Total : " + str(total))
""",
        "tests": """def test_meilleure():
    assert meilleure_note([12, 8, 15]) == 15

def test_admis():
    assert est_admis(12) in (True, False)

def test_reussites():
    assert compter_reussites([12, 8, 15]) == 2
""",
    },
    {
        "id": "banque",
        "titre": "Classe : compte bancaire",
        "description": "Programmation objet : exceptions silencieuses, comparaisons, nommage.",
        "niveau": "confirme",
        "code": """class compte_bancaire:
    def __init__(self, titulaire, solde=0):
        self.titulaire = titulaire
        self.solde = solde
        self.historique = []

    def deposer(self, montant):
        if montant <= 0:
            raise ValueError("Montant invalide")
        self.solde += montant
        self.historique.append(("depot", montant))

    def retirer(self, montant):
        try:
            if montant > self.solde:
                raise ValueError("Solde insuffisant")
            self.solde -= montant
            self.historique.append(("retrait", montant))
        except Exception:
            print("Erreur : " + str(montant))

    def dernier_mouvement(self):
        if self.historique == None:
            return
        return self.historique[-1]

    def calculerInterets(self, taux):
        return self.solde * taux / 100
""",
        "tests": "",
    },
    {
        "id": "recursif",
        "titre": "Algorithmes récursifs",
        "description": "Factorielle et Fibonacci : déroulé pas à pas et cas limites.",
        "niveau": "etudiant",
        "code": """def factorielle(n):
    if n == 0:
        return 1
    return n * factorielle(n - 1)


def fibonacci(n):
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)


def est_premier(n):
    if n < 2:
        return False
    for d in range(2, n):
        if n % d == 0:
            return False
    return True
""",
        "tests": """def test_fact():
    assert factorielle(5) == 120

def test_fib():
    assert fibonacci(10) == 55

def test_premier():
    assert est_premier(7) and not est_premier(8)
""",
    },
    {
        "id": "securite",
        "titre": "Calculatrice dangereuse",
        "description": "eval() sur une saisie, boucle infinie, conversion non protégée.",
        "niveau": "debutant",
        "code": """def calculatrice():
    while True:
        expression = input("Calcul : ")
        resultat = eval(expression)
        print("= " + str(resultat))


def demander_age():
    age = int(input("Votre âge : "))
    if type(age) == int:
        return age


def premier_mot(phrase):
    mots = phrase.split()
    return mots[0]
""",
        "tests": "",
    },
    {
        "id": "propre",
        "titre": "Code déjà soigné",
        "description": "Pour vérifier que l'assistant sait aussi dire quand tout va bien.",
        "niveau": "confirme",
        "code": '''"""Outils statistiques simples."""
from statistics import median


def moyenne(valeurs: list[float]) -> float:
    """Retourne la moyenne arithmétique d'une liste de nombres.

    Lève ValueError si la liste est vide.
    """
    if not valeurs:
        raise ValueError("La liste ne doit pas être vide.")
    return sum(valeurs) / len(valeurs)


def resume(valeurs: list[float]) -> dict[str, float]:
    """Retourne la moyenne et la médiane des valeurs."""
    return {"moyenne": moyenne(valeurs), "mediane": median(valeurs)}
''',
        "tests": """def test_resume():
    assert resume([1, 2, 3]) == {"moyenne": 2.0, "mediane": 2}
""",
    },
]
