"""
Étape 4.5 : annoter AUTOMATIQUEMENT les découpes d'entraînement grâce à la clé.

Principe : EasyOCR lit chaque découpe. On garde comme "étiquette" seulement
les lectures FIABLES : exactement 11 caractères ET clé ISO 6346 valide
(et pas de conflit entre deux façons de lire). Les autres sont mises de côté.

Usage (depuis la racine du projet) :
    python src/auto_annoter.py --limite 50      # petit essai d'abord
    python src/auto_annoter.py                  # tout train + valid (plusieurs heures)

- Sauvegarde toutes les 25 découpes : on peut arrêter (Ctrl + C) et relancer,
  il reprend là où il s'était arrêté.
- Résultat : annotations/auto_<split>.csv
"""

import argparse
import csv
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ocr_lecture import LecteurOCR  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
CHAMPS = ["fichier", "texte", "statut", "methode", "texte_brut"]


def traiter(split, crops, limite, lecteur):
    sortie = RACINE / "annotations" / f"auto_{split}.csv"
    sortie.parent.mkdir(exist_ok=True)
    with open(crops / "index.csv", encoding="utf-8") as f:
        a_faire = [l["fichier"] for l in csv.DictReader(f) if l["split"] == split]

    deja = {}
    if sortie.exists():
        with open(sortie, encoding="utf-8") as f:
            deja = {l["fichier"]: l for l in csv.DictReader(f)}
    restant = [x for x in a_faire if x not in deja]
    if limite:
        restant = restant[:limite]
    print(f"\n[{split}] {len(a_faire)} découpes, {len(deja)} déjà faites, {len(restant)} à traiter")

    def sauver():
        with open(sortie, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=CHAMPS)
            w.writeheader()
            for x in a_faire:
                if x in deja:
                    w.writerow(deja[x])

    t0 = time.time()
    for n, fichier in enumerate(restant, 1):
        img = cv2.imread(str(crops / fichier))
        if img is None:
            continue
        r = lecteur.lire_numero(img)
        brut = " | ".join(e["texte_brut"] for e in r["essais"])
        deja[fichier] = {
            "fichier": fichier,
            "texte": r["numero"] if r["valide"] else "",
            "statut": "auto_valide" if r["valide"] else "rejete",
            "methode": r["methode"],
            "texte_brut": brut,
        }
        if n % 25 == 0 or n == len(restant):
            sauver()
            ecoule = time.time() - t0
            reste = ecoule / n * (len(restant) - n)
            ok = sum(1 for v in deja.values() if v["statut"] == "auto_valide")
            print(f"   {n}/{len(restant)} · {ecoule / n:.1f} s/découpe · reste ~{reste / 60:.0f} min "
                  f"· fiables : {ok}/{len(deja)} ({100 * ok / len(deja):.0f} %)", flush=True)
    sauver()
    ok = sum(1 for v in deja.values() if v["statut"] == "auto_valide")
    print(f"[{split}] terminé : {ok}/{len(deja)} lectures fiables ({100 * ok / max(1, len(deja)):.0f} %) "
          f"-> {sortie}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--splits", nargs="+", default=["train", "valid"])
    p.add_argument("--crops", default=str(RACINE / "data" / "ocr_crops"))
    p.add_argument("--limite", type=int, default=0, help="ne traiter que N découpes (essai)")
    p.add_argument("--gpu", action="store_true", help="utiliser la carte graphique (CUDA)")
    args = p.parse_args()
    if args.gpu:
        import torch
        if torch.cuda.is_available():
            print("GPU utilisé :", torch.cuda.get_device_name(0))
        else:
            print("ATTENTION : --gpu demandé mais aucun GPU CUDA trouvé, on passe sur le processeur")
    lecteur = LecteurOCR(gpu=args.gpu)
    for split in args.splits:
        traiter(split, Path(args.crops), args.limite, lecteur)


if __name__ == "__main__":
    main()
