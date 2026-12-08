"""
Module ISO 6346 : calcul et vérification de la clé de contrôle
des numéros de conteneurs.

Format d'un numéro : AAAU 123456 7
  - 3 lettres : code propriétaire
  - 1 lettre  : catégorie (U, J ou Z)
  - 6 chiffres : numéro de série
  - 1 chiffre : clé de contrôle
"""

import re

# ---------------------------------------------------------------
# Étape 1 : tableau des valeurs (lettres à partir de 10,
#           en sautant les multiples de 11 : 11, 22, 33)
# ---------------------------------------------------------------
VALEURS = {str(chiffre): chiffre for chiffre in range(10)}
_v = 10
for _lettre in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    if _v % 11 == 0:
        _v += 1
    VALEURS[_lettre] = _v
    _v += 1

# Format attendu : 3 lettres + U/J/Z + 6 chiffres + 1 chiffre
FORMAT = re.compile(r"^[A-Z]{3}[UJZ]\d{6}\d$")


def nettoyer(texte: str) -> str:
    """Met en majuscules et enlève espaces, tirets et points."""
    return re.sub(r"[\s\-\.]", "", texte.upper())


def calculer_cle(code10: str) -> int:
    """
    Calcule la clé de contrôle à partir des 10 premiers caractères.
    Exemple : calculer_cle("CSQU305438") -> 3
    """
    code10 = nettoyer(code10)
    if len(code10) != 10:
        raise ValueError(f"Il faut 10 caractères, reçu {len(code10)} : {code10!r}")

    somme = 0
    for position, caractere in enumerate(code10):
        if caractere not in VALEURS:
            raise ValueError(f"Caractère invalide : {caractere!r}")
        valeur = VALEURS[caractere]          # Étape 1 : caractère -> nombre
        poids = 2 ** position                # Étape 2 : poids 1, 2, 4, ..., 512
        somme += valeur * poids              # Étape 3 : somme
    return (somme % 11) % 10                 # Étape 4 : reste mod 11 (10 -> 0)


def est_valide(code11: str) -> bool:
    """
    Vérifie le format ET la clé d'un numéro complet de 11 caractères.
    Exemple : est_valide("CSQU 305438 3") -> True
    """
    code11 = nettoyer(code11)
    if not FORMAT.match(code11):
        return False
    return calculer_cle(code11[:10]) == int(code11[10])


# ---------------------------------------------------------------
# Correction des confusions fréquentes de l'OCR selon la position
# ---------------------------------------------------------------
# Positions 1-4 : doivent être des LETTRES
CHIFFRE_VERS_LETTRE = {"0": "O", "1": "I", "2": "Z", "4": "A",
                       "5": "S", "6": "G", "8": "B"}
# Positions 5-11 : doivent être des CHIFFRES
LETTRE_VERS_CHIFFRE = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1",
                       "Z": "2", "A": "4", "S": "5", "G": "6", "B": "8"}


def corriger_par_position(texte: str) -> str:
    """
    Remplace les confusions lettre/chiffre selon la position.
    Exemple : "CSQU3O5438" + "3" -> "CSQU3054383"
    """
    texte = nettoyer(texte)
    resultat = []
    for i, c in enumerate(texte):
        if i < 4:
            resultat.append(CHIFFRE_VERS_LETTRE.get(c, c))
        else:
            resultat.append(LETTRE_VERS_CHIFFRE.get(c, c))
    return "".join(resultat)


def formater(code11: str) -> str:
    """Affichage lisible : 'CSQU3054383' -> 'CSQU 305438 3'."""
    c = nettoyer(code11)
    return f"{c[:4]} {c[4:10]} {c[10:]}"


def detail_calcul(code10: str) -> list[dict]:
    """Renvoie le détail du calcul (utile pour la démo et le rapport)."""
    code10 = nettoyer(code10)
    return [
        {"position": i + 1, "caractere": c, "valeur": VALEURS[c],
         "poids": 2 ** i, "produit": VALEURS[c] * 2 ** i}
        for i, c in enumerate(code10)
    ]


if __name__ == "__main__":
    numero = "CSQU305438"
    print(f"Clé de {numero} :", calculer_cle(numero))
    for ligne in detail_calcul(numero):
        print(ligne)
    print("CSQU 305438 3 valide ?", est_valide("CSQU 305438 3"))
    print("CSQU 305488 3 valide ?", est_valide("CSQU 305488 3"))
    print("Correction de C5QU3O54383 :", corriger_par_position("C5QU3O54383"))
