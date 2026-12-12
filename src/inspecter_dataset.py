"""
Inspecte un dataset au format YOLO (export Roboflow).

Usage :
    python src/inspecter_dataset.py data/NOM_DU_DATASET

Structure attendue (export Roboflow "YOLOv8" / "YOLOv11") :
    data/NOM_DU_DATASET/
        data.yaml
        train/images, train/labels
        valid/images, valid/labels
        test/images,  test/labels     (parfois absent)

Affiche : classes, nombre d'images par split, nombre de boîtes,
proportion de numéros verticaux, et enregistre une planche
d'exemples avec les boîtes dessinées dans rapport/figures/.
"""

import random
import sys
from collections import Counter
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
COULEURS = ["red", "lime", "cyan", "yellow", "magenta", "orange"]
                                                                                                                                                     

def lire_classes(dossier: Path) -> list[str]:
    with open(dossier / "data.yaml", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    noms = config.get("names", [])
    if isinstance(noms, dict):  # format {0: 'a', 1: 'b'}
        noms = [noms[k] for k in sorted(noms)]
    return list(noms)


def lire_boites(fichier_label: Path) -> list[tuple]:
    """Renvoie [(classe, xc, yc, w, h), ...] en coordonnées normalisées."""
    if not fichier_label.exists():
        return []
    boites = []
    for ligne in fichier_label.read_text().splitlines():
        parties = ligne.split()
        if len(parties) == 5:  # boîte classique
            c, xc, yc, w, h = parties
            boites.append((int(c), float(xc), float(yc), float(w), float(h)))
        elif len(parties) > 5:  # polygone (segmentation) -> boîte englobante
            c = int(parties[0])
            pts = list(map(float, parties[1:]))
            xs, ys = pts[0::2], pts[1::2]
            boites.append((c, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
                           max(xs) - min(xs), max(ys) - min(ys)))
    return boites


def inspecter(dossier: Path) -> None:
    classes = lire_classes(dossier)
    print(f"\n=== Dataset : {dossier.name} ===")
    print(f"Classes ({len(classes)}) : {classes}\n")

    tous_exemples = []
    total_compteur = Counter()
    total_vertical = total_horizontal = 0

    for split in ["train", "valid", "test"]:
        dossier_images = dossier / split / "images"
        if not dossier_images.exists():
            print(f"[{split}] absent")
            continue
        images = [p for p in dossier_images.iterdir() if p.suffix.lower() in EXTENSIONS]
        compteur = Counter()
        sans_boite = 0
        vertical = horizontal = 0

        for img_path in images:
            label = dossier / split / "labels" / (img_path.stem + ".txt")
            boites = lire_boites(label)
            if not boites:
                sans_boite += 1
            with Image.open(img_path) as im:
                largeur, hauteur = im.size
            for (c, xc, yc, w, h) in boites:
                compteur[c] += 1
                if h * hauteur > w * largeur:
                    vertical += 1
                else:
                    horizontal += 1
            tous_exemples.append((img_path, boites))

        total_compteur.update(compteur)
        total_vertical += vertical
        total_horizontal += horizontal
        print(f"[{split}] {len(images)} images | {sum(compteur.values())} boîtes "
              f"| {sans_boite} images sans boîte")

    print("\nBoîtes par classe :")
    for c, n in sorted(total_compteur.items()):
        nom = classes[c] if c < len(classes) else f"classe {c}"
        print(f"  {nom:<25} {n}")

    total = total_vertical + total_horizontal
    if total:
        print(f"\nOrientation des boîtes : {total_horizontal} horizontales "
              f"({100 * total_horizontal / total:.0f} %), {total_vertical} verticales "
              f"({100 * total_vertical / total:.0f} %)")

    # Planche de 16 exemples avec les boîtes dessinées
    random.seed(0)
    echantillon = random.sample(tous_exemples, min(16, len(tous_exemples)))
    vignettes = []
    for img_path, boites in echantillon:
        im = Image.open(img_path).convert("RGB")
        W, H = im.size
        dessin = ImageDraw.Draw(im)
        for (c, xc, yc, w, h) in boites:
            x1, y1 = (xc - w / 2) * W, (yc - h / 2) * H
            x2, y2 = (xc + w / 2) * W, (yc + h / 2) * H
            couleur = COULEURS[c % len(COULEURS)]
            dessin.rectangle([x1, y1, x2, y2], outline=couleur, width=max(2, W // 200))
            nom = classes[c] if c < len(classes) else str(c)
            dessin.text((x1, max(0, y1 - 12)), nom, fill=couleur)
        im.thumbnail((400, 400))
        vignettes.append(im)

    if vignettes:
        planche = Image.new("RGB", (4 * 400, ((len(vignettes) + 3) // 4) * 400), "black")
        for i, v in enumerate(vignettes):
            planche.paste(v, ((i % 4) * 400, (i // 4) * 400))
        sortie = Path("rapport/figures") / f"exemples_{dossier.name}.jpg"
        sortie.parent.mkdir(parents=True, exist_ok=True)
        planche.save(sortie, quality=90)
        print(f"\nPlanche d'exemples enregistrée : {sortie}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage : python src/inspecter_dataset.py data/NOM_DU_DATASET")
        sys.exit(1)
    inspecter(Path(sys.argv[1]))
