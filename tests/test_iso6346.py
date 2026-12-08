import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from iso6346 import VALEURS, calculer_cle, est_valide, corriger_par_position


def test_tableau_des_lettres():
    assert VALEURS["A"] == 10
    assert VALEURS["B"] == 12   # 11 sauté
    assert VALEURS["L"] == 23   # 22 sauté
    assert VALEURS["V"] == 34   # 33 sauté
    assert VALEURS["Z"] == 38


def test_cle_exemple_du_cours():
    assert calculer_cle("CSQU305438") == 3


def test_numero_valide():
    assert est_valide("CSQU3054383")
    assert est_valide("csqu 305438 3")   # minuscules et espaces acceptés


def test_erreur_un_caractere_detectee():
    assert not est_valide("CSQU3054883")  # 4 lu comme 8


def test_inversion_detectee():
    assert not est_valide("CSQU3504383")  # 0 et 5 inversés


def test_mauvais_format():
    assert not est_valide("CSQX3054383")  # catégorie X interdite
    assert not est_valide("CSQU305438")   # trop court
    assert not est_valide("CS1U3054383")  # chiffre dans le code propriétaire


def test_correction_par_position():
    assert corriger_par_position("C5QU3O5438B") == "CSQU3054388"
    assert corriger_par_position("C5QU3O54383") == "CSQU3054383"
    assert est_valide(corriger_par_position("C5QU3O54383"))
