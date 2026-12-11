"""
Étape 4.1 : découper chaque numéro de conteneur en petite image.

On utilise les rectangles des ANNOTATIONS (la vérité), pas ceux de YOLO :
pour préparer des données d'entraînement OCR, on veut des découpes justes.

Usage :
    python src/decouper_numeros.py --data data/detection --sortie data/ocr_crops

Résultat :
    data/ocr_crops/
        train/  valid/  test/      -> les petites images des numéros
        index.csv                  -> une ligne par découpe : fichier, split,
                                      image d'origine, orientation, taille
"""

import argparse
import csv
from pathlib import Path

import cv2
import yaml

EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data/detection"))
    parser.add_argument("--sortie", type=Path, default=Path("data/ocr_crops"))
    parser.add_argument("--classe", default="container-number")
    parser.add_argument("--marge", type=float, default=0.08,
                        help="marge ajoutée autour du rectangle (8 %% de sa taille)")
    parser.add_argument("--taille-min", type=int, default=12,
                        help="ignore les découpes dont le petit côté fait moins de N pixels")
    args = parser.parse_args()

    with open(args.data / "data.yaml", encoding="utf-8") as f:
        noms = yaml.safe_load(f)["names"]
    if isinstance(noms, list):
        noms = dict(enumerate(noms))
    id_classe = [k for k, v in noms.items() if v == args.classe][0]

    lignes_index = []
    for split in ["train", "valid", "test"]:
        dossier_images = args.data / split / "images"
        if not dossier_images.exists():
            continue
        (args.sortie / split).mkdir(parents=True, exist_ok=True)
        n_ok = n_petits = 0
        images = sorted(p for p in dossier_images.iterdir() if p.suffix.lower() in EXTENSIONS)
        print(f"[{split}] {len(images)} images à traiter...", flush=True)

        for i, img_path in enumerate(images, 1):
            if i % 250 == 0 or i == len(images):
                print(f"   {i}/{len(images)} images ({100 * i // len(images)} %)", flush=True)
            label = args.data / split / "labels" / (img_path.stem + ".txt")
            if not label.exists():
                continue
            boites = []
            for ligne in label.read_text().splitlines():
                p = ligne.split()
                if len(p) == 5 and int(p[0]) == id_classe:
                    boites.append(tuple(map(float, p[1:])))
            if not boites:
                continue

            img = cv2.imread(str(img_path))
            if img is None:
                continue
            H, W = img.shape[:2]

            for k, (xc, yc, w, h) in enumerate(boites):
                # rectangle en pixels + marge, sans sortir de l'image
                mw, mh = w * W * args.marge, h * H * args.marge
                x1 = max(0, int(xc * W - w * W / 2 - mw))
                y1 = max(0, int(yc * H - h * H / 2 - mh))
                x2 = min(W, int(xc * W + w * W / 2 + mw))
                y2 = min(H, int(yc * H + h * H / 2 + mh))
                largeur, hauteur = x2 - x1, y2 - y1
                if min(largeur, hauteur) < args.taille_min:
                    n_petits += 1
                    continue

                decoupe = img[y1:y2, x1:x2]
                nom = f"{img_path.stem}_{k}.jpg"
                cv2.imwrite(str(args.sortie / split / nom), decoupe)
                n_ok += 1

                lignes_index.append({
                    "fichier": f"{split}/{nom}",
                    "split": split,
                    "image_origine": img_path.name,
                    "orientation": "verticale" if hauteur > largeur else "horizontale",
                    "largeur": largeur,
                    "hauteur": hauteur,
                    "texte": "",  # sera rempli à l'étape 4.3
                })

        print(f"[{split}] {n_ok} découpes enregistrées, {n_petits} trop petites ignorées")

    with open(args.sortie / "index.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(lignes_index[0].keys()))
        writer.writeheader()
        writer.writerows(lignes_index)

    n_vert = sum(1 for l in lignes_index if l["orientation"] == "verticale")
    print(f"\nTotal : {len(lignes_index)} découpes "
          f"({len(lignes_index) - n_vert} horizontales, {n_vert} verticales)")
    print(f"Index : {args.sortie / 'index.csv'}")


if __name__ == "__main__":
    main()