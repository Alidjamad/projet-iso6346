"""
Étape 4.5 (suite) : fabriquer les étiquettes finales à partir de annotations/auto_<split>.csv

Deux sources d'étiquettes, toujours appuyées sur la clé ISO 6346 :
  A. "directe"  : une lecture de la découpe a une clé valide (règles de ocr_lecture.py,
                  dont le retrait des "1" parasites autour de la clé).
  B. "propagée" : le même conteneur est photographié par plusieurs caméras (même numéro
                  de passage dans le nom du fichier, ex : ocr_1-122720001-...). Si une autre
                  découpe du même passage a une étiquette directe, et que la lecture brute
                  de celle-ci en est très proche (au plus 2 caractères différents sur les
                  10 premiers), on lui donne la même étiquette.

Usage :
    python src/propager_annotations.py               # train et valid
Résultat : annotations/etiquettes_<split>.csv  (fichier, texte, source)
"""

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iso6346 import corriger_par_position  # noqa: E402
from ocr_lecture import chercher_numero  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent


def nettoyer(s):
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def distance(a, b):
    """Distance de Levenshtein : nombre minimal de caractères à changer/ajouter/retirer."""
    d = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prec, d[0] = d[:], i
        for j, cb in enumerate(b, 1):
            d[j] = min(prec[j] + 1, d[j - 1] + 1, prec[j - 1] + (ca != cb))
    return d[-1]


def passage(fichier):
    m = re.search(r"ocr_\d+-(\d+)-", fichier)
    return m.group(1) if m else None


def traiter(split):
    entree = RACINE / "annotations" / f"auto_{split}.csv"
    if not entree.exists():
        print(f"[{split}] {entree} introuvable, ignoré")
        return
    with open(entree, encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))

    etiquettes = {}
    # A. étiquettes directes
    for l in lignes:
        valides = {n for n, ok in (chercher_numero(p) for p in l["texte_brut"].split(" | ")) if ok}
        if len(valides) == 1:
            etiquettes[l["fichier"]] = (valides.pop(), "directe")
    n_directes = len(etiquettes)

    # B. propagation entre caméras d'un même passage
    par_passage = defaultdict(set)
    for f, (n, _) in etiquettes.items():
        par_passage[passage(f)].add(n)
    for l in lignes:
        f = l["fichier"]
        if f in etiquettes or passage(f) is None:
            continue
        candidats = Counter()
        for p in l["texte_brut"].split(" | "):
            s = corriger_par_position(nettoyer(p))
            for n in par_passage.get(passage(f), ()):
                dmin = min((distance(n[:10], s[i:i + 10]) for i in range(max(1, len(s) - 9))), default=99)
                if dmin <= 2:
                    candidats[n] += 1
        if len(candidats) == 1:
            etiquettes[f] = (next(iter(candidats)), "propagee")

    sortie = RACINE / "annotations" / f"etiquettes_{split}.csv"
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["fichier", "texte", "source"])
        for l in lignes:
            if l["fichier"] in etiquettes:
                w.writerow([l["fichier"], *etiquettes[l["fichier"]]])
    n = len(lignes)
    print(f"[{split}] {n} découpes : {n_directes} étiquettes directes + "
          f"{len(etiquettes) - n_directes} propagées = {len(etiquettes)} ({100 * len(etiquettes) / max(1, n):.0f} %)")
    print(f"        -> {sortie}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--splits", nargs="+", default=["train", "valid"])
    for split in p.parse_args().splits:
        traiter(split)
