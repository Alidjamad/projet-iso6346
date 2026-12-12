"""
Étape 4.4 : mesurer la LECTURE (OCR) sur les découpes de test annotées à la main.

Usage (depuis la racine du projet) :
    python src/evaluer_ocr.py                    # EasyOCR (notre lecteur actuel)
    python src/evaluer_ocr.py --limite 30        # petit essai d'abord

Pour chaque découpe lisible, on compare la lecture du système au vrai texte :
  - LU ET VALIDÉ      : bon numéro, clé valide -> enregistré automatiquement  (objectif)
  - ENVOYÉ À L'AGENT  : le système n'a pas validé -> un humain vérifie        (sans danger)
  - FAUX ACCEPTÉ      : mauvais numéro mais validé -> erreur enregistrée      (DANGEREUX)

Résultats : affichés à l'écran + rapport/resultats/ocr_test_easyocr.csv (détail par découpe)
"""

import argparse
import csv
import sys
import time
from collections import Counter
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ocr_lecture import LecteurOCR  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--verite", default=str(RACINE / "annotations" / "verite_test.csv"))
    p.add_argument("--crops", default=str(RACINE / "data" / "ocr_crops"))
    p.add_argument("--limite", type=int, default=0)
    p.add_argument("--nom", default="easyocr")
    p.add_argument("--crnn", default="", help="ex : models/ocr_crnn.pt (ajoute notre CRNN au lecteur)")
    p.add_argument("--sans-rotation", action="store_true", help="ne pas essayer les découpes tournées")
    p.add_argument("--codes", default="", help="ex : annotations/etiquettes_train.csv (codes propriétaires connus)")
    args = p.parse_args()

    with open(args.verite, encoding="utf-8-sig") as f:
        toutes = list(csv.DictReader(f))
    lignes = [l for l in toutes if l.get("statut") != "illisible" and len(l.get("texte", "")) == 11]
    print(f"Fichier de vérité : {args.verite}")
    print(f"   {len(toutes)} lignes, dont {len(lignes)} découpes lisibles à évaluer")
    if not lignes:
        raise SystemExit("❌ Aucune découpe lisible trouvée : vérifiez le fichier annotations/verite_test.csv")
    if args.limite:
        lignes = lignes[:args.limite]

    with open(Path(args.crops) / "index.csv", encoding="utf-8") as f:
        orientation = {l["fichier"]: l["orientation"] for l in csv.DictReader(f)}

    manquantes = [l["fichier"] for l in lignes if not (Path(args.crops) / l["fichier"]).exists()]
    if manquantes:
        print(f"⚠️ {len(manquantes)} images introuvables, par exemple : {Path(args.crops) / manquantes[0]}")
        lignes = [l for l in lignes if l["fichier"] not in manquantes]
        if not lignes:
            raise SystemExit("❌ Aucune image trouvée : vérifiez le dossier data/ocr_crops/test")

    lecteur = LecteurOCR(gpu=False, crnn=args.crnn or None, rotations=not args.sans_rotation,
                         codes=args.codes or None)
    print(f"Lecteur : EasyOCR{' + CRNN' if lecteur.crnn else ''}{'' if lecteur.rotations else ', sans rotation'}"
          f"{f', {len(lecteur.codes)} codes propriétaires connus' if lecteur.codes else ''}")
    resultats = []
    t0 = time.time()
    for i, l in enumerate(lignes, 1):
        img = cv2.imread(str(Path(args.crops) / l["fichier"]))
        if img is None:
            continue
        r = lecteur.lire_numero(img)
        vrai, lu = l["texte"], r["numero"]
        if r["valide"] and lu == vrai:
            issue = "lu_et_valide"
        elif r["valide"]:
            issue = "FAUX_ACCEPTE"
        else:
            issue = "envoye_agent"
        resultats.append({
            "fichier": l["fichier"], "orientation": orientation.get(l["fichier"], "?"),
            "vrai": vrai, "lu": lu, "valide": r["valide"], "issue": issue,
            "caracteres_justes": sum(a == b for a, b in zip(lu, vrai)) if len(lu) == 11 else 0,
            "methode": r["methode"],
        })
        if i % 20 == 0 or i == len(lignes):
            print(f"   {i}/{len(lignes)} · {(time.time() - t0) / i:.1f} s/découpe", flush=True)

    sortie = RACINE / "rapport" / "resultats" / f"ocr_test_{args.nom}.csv"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(resultats[0].keys()))
        w.writeheader()
        w.writerows(resultats)

    n = len(resultats)
    def ligne(titre, sous):
        c = Counter(r["issue"] for r in sous)
        m = max(1, len(sous))
        print(f"{titre:<14} {len(sous):>4} | lu et validé {100 * c['lu_et_valide'] / m:5.1f} % | "
              f"envoyé à l'agent {100 * c['envoye_agent'] / m:5.1f} % | "
              f"FAUX ACCEPTÉS {c['FAUX_ACCEPTE']}")

    print(f"\n============ LECTURE SUR LE TEST ({args.nom}) ============")
    ligne("Toutes", resultats)
    ligne("Horizontales", [r for r in resultats if r["orientation"] == "horizontale"])
    ligne("Verticales", [r for r in resultats if r["orientation"] == "verticale"])
    exact = sum(r["lu"] == r["vrai"] for r in resultats)
    car = sum(r["caracteres_justes"] for r in resultats) / max(1, 11 * n)
    print(f"\nLecture exacte (validée ou non) : {100 * exact / max(1, n):.1f} %")
    print(f"Caractères justes               : {100 * car:.1f} %")
    print(f"Temps moyen                     : {(time.time() - t0) / max(1, n):.1f} s par découpe")
    print(f"Détail : {sortie}")


if __name__ == "__main__":
    main()