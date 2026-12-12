"""
Évaluation FINALE de bout en bout, sur les PHOTOS de test (comme au gate) :
    photo -> YOLO trouve le numéro -> lecture -> clé ISO 6346 -> validé / agent

La vérité vient de annotations/verite_test.csv (texte des découpes de chaque photo).

Usage (depuis la racine du projet) :
    python src/evaluer_systeme.py --limite 20                       # petit essai
    python src/evaluer_systeme.py                                   # EasyOCR seul
    python src/evaluer_systeme.py --crnn --sans-rotation --codes --nom final

Pour chaque photo :
  - LU ET VALIDÉ     : le numéro enregistré est un vrai numéro de la photo
  - ENVOYÉ À L'AGENT : le système n'a rien validé (sans danger)
  - NON DÉTECTÉ      : YOLO n'a trouvé aucun numéro (l'agent doit intervenir)
  - FAUX ACCEPTÉ     : un numéro validé qui n'est PAS sur la photo (dangereux)
Résultats : écran + rapport/resultats/systeme_<nom>.csv
"""

import argparse
import csv
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeline import SystemeISO6346  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--modele", default=str(RACINE / "models" / "best.pt"))
    p.add_argument("--images", default=str(RACINE / "data" / "detection" / "test" / "images"))
    p.add_argument("--verite", default=str(RACINE / "annotations" / "verite_test.csv"))
    p.add_argument("--crnn", action="store_true", help="ajouter notre CRNN (models/ocr_crnn.pt)")
    p.add_argument("--sans-rotation", action="store_true")
    p.add_argument("--codes", action="store_true", help="codes propriétaires connus (annotations/etiquettes_train.csv)")
    p.add_argument("--limite", type=int, default=0)
    p.add_argument("--nom", default="easyocr")
    args = p.parse_args()

    # Vérité par photo : les numéros lisibles de ses découpes (nom découpe = <photo>_<k>.jpg)
    vrais = defaultdict(set)
    avec_illisible = set()
    with open(args.verite, encoding="utf-8-sig") as f:
        for l in csv.DictReader(f):
            photo = Path(l["fichier"]).stem.rsplit("_", 1)[0]
            if l["statut"] == "illisible" or len(l["texte"]) != 11:
                avec_illisible.add(photo)
            else:
                vrais[photo].add(l["texte"])

    photos = sorted(p for p in Path(args.images).iterdir() if p.suffix.lower() in EXTENSIONS)
    if args.limite:
        photos = photos[:args.limite]
    print(f"{len(photos)} photos de test · {sum(1 for p in photos if vrais.get(p.stem))} avec un numéro lisible")

    crnn = RACINE / "models" / "ocr_crnn.pt"
    systeme = SystemeISO6346(modele=args.modele, crnn=str(crnn) if args.crnn and crnn.exists() else None,
                             rotations=not args.sans_rotation,
                             codes=str(RACINE / "annotations" / "etiquettes_train.csv") if args.codes else None)

    resultats = []
    t0 = time.time()
    for i, photo in enumerate(photos, 1):
        img = cv2.imread(str(photo))
        if img is None:
            continue
        r = systeme.analyser(img)
        attendus = vrais.get(photo.stem, set())
        if not attendus:
            issue = "FAUX_ACCEPTE" if r["valide"] else "sans_numero_lisible"
        elif r["valide"] and r["numero"] in attendus:
            issue = "lu_et_valide"
        elif r["valide"]:
            issue = "FAUX_ACCEPTE"
        elif r["statut"] == "AUCUN NUMERO DETECTE":
            issue = "non_detecte"
        else:
            issue = "envoye_agent"
        resultats.append({"photo": photo.name, "vrais": " ".join(sorted(attendus)), "lu": r["numero"],
                          "statut": r["statut"], "issue": issue, "methode": r["methode_lecture"],
                          "temps_ms": r["temps_ms"]})
        if i % 20 == 0 or i == len(photos):
            print(f"   {i}/{len(photos)} · {(time.time() - t0) / i:.1f} s/photo", flush=True)

    sortie = RACINE / "rapport" / "resultats" / f"systeme_{args.nom}.csv"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(resultats[0].keys()))
        w.writeheader()
        w.writerows(resultats)

    avec = [r for r in resultats if r["vrais"]]
    c = Counter(r["issue"] for r in avec)
    n = max(1, len(avec))
    sans = [r for r in resultats if not r["vrais"]]
    print(f"\n========== SYSTÈME COMPLET SUR LES PHOTOS DE TEST ({args.nom}) ==========")
    print(f"Photos avec un numéro lisible : {len(avec)}")
    print(f"   Lu et validé automatiquement : {c['lu_et_valide']:4d}  ({100 * c['lu_et_valide'] / n:.1f} %)")
    print(f"   Envoyé à l'agent             : {c['envoye_agent']:4d}  ({100 * c['envoye_agent'] / n:.1f} %)")
    print(f"   Aucun numéro détecté         : {c['non_detecte']:4d}  ({100 * c['non_detecte'] / n:.1f} %)")
    print(f"   FAUX ACCEPTÉS                : {c['FAUX_ACCEPTE']:4d}  ({100 * c['FAUX_ACCEPTE'] / n:.1f} %)")
    fa_sans = sum(1 for r in sans if r["issue"] == "FAUX_ACCEPTE")
    print(f"Photos sans numéro lisible : {len(sans)} (dont {fa_sans} avec un numéro validé à tort)")
    valides = c["lu_et_valide"] + c["FAUX_ACCEPTE"] + fa_sans
    if valides:
        print(f"Fiabilité des numéros validés : {100 * c['lu_et_valide'] / valides:.1f} %")
    print(f"Temps moyen : {sum(r['temps_ms'] for r in resultats) / max(1, len(resultats)) / 1000:.1f} s par photo")
    print(f"Détail : {sortie}")


if __name__ == "__main__":
    main()