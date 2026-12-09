"""
Fusionne plusieurs datasets YOLO (exports Roboflow) en un seul.

- garde uniquement les classes choisies (par leur NOM) et les renumérote ;
- supprime les doublons exacts (même fichier image) ;
- traite test, puis valid, puis train : une image déjà vue dans test
  ne peut pas réapparaître dans train (pas de fuite de données).

Usage :
    python src/fusionner_datasets.py data/ocr data/ocr_shipping --sortie data/detection
    python src/fusionner_datasets.py data/ocr data/ocr_shipping --sortie data/detection --classes container-number
"""

import argparse
import hashlib
import shutil
from collections import Counter
from pathlib import Path

import yaml

EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
ORDRE_SPLITS = ["test", "valid", "train"]  # test d'abord pour éviter les fuites


def lire_classes(dossier: Path) -> list[str]:
    with open(dossier / "data.yaml", encoding="utf-8") as f:
        noms = yaml.safe_load(f).get("names", [])
    if isinstance(noms, dict):
        noms = [noms[k] for k in sorted(noms)]
    return list(noms)


def empreinte(fichier: Path) -> str:
    return hashlib.md5(fichier.read_bytes()).hexdigest()


def fusionner(sources: list[Path], sortie: Path, classes_gardees: list[str]) -> None:
    nouvel_id = {nom: i for i, nom in enumerate(classes_gardees)}
    deja_vues = set()
    stats = {s: Counter() for s in ORDRE_SPLITS}

    for split in ORDRE_SPLITS:
        (sortie / split / "images").mkdir(parents=True, exist_ok=True)
        (sortie / split / "labels").mkdir(parents=True, exist_ok=True)

    for source in sources:
        noms_source = lire_classes(source)
        print(f"Source {source.name} : classes {noms_source}")

        for split in ORDRE_SPLITS:
            dossier_images = source / split / "images"
            if not dossier_images.exists():
                continue
            for img in sorted(dossier_images.iterdir()):
                if img.suffix.lower() not in EXTENSIONS:
                    continue

                h = empreinte(img)
                if h in deja_vues:
                    stats[split]["doublons ignorés"] += 1
                    continue
                deja_vues.add(h)

                # Lire et convertir les annotations
                label = source / split / "labels" / (img.stem + ".txt")
                lignes = []
                if label.exists():
                    for ligne in label.read_text().splitlines():
                        parties = ligne.split()
                        if len(parties) < 5:
                            continue
                        nom = noms_source[int(parties[0])]
                        if nom not in nouvel_id:
                            continue  # classe non gardée (ex : seal)
                        coords = list(map(float, parties[1:]))
                        if len(coords) > 4:  # polygone -> boîte englobante
                            xs, ys = coords[0::2], coords[1::2]
                            coords = [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
                                      max(xs) - min(xs), max(ys) - min(ys)]
                        lignes.append(f"{nouvel_id[nom]} " + " ".join(f"{v:.6f}" for v in coords))
                        stats[split][nom] += 1

                # Copier l'image et écrire le label (préfixe = nom du dataset source)
                nouveau_nom = f"{source.name}_{img.stem}"
                shutil.copy2(img, sortie / split / "images" / (nouveau_nom + img.suffix.lower()))
                (sortie / split / "labels" / (nouveau_nom + ".txt")).write_text("\n".join(lignes))
                stats[split]["images"] += 1
                if not lignes:
                    stats[split]["images sans boîte"] += 1

    # data.yaml pour Ultralytics
    config = {
        "path": str(sortie.resolve()),
        "train": "train/images",
        "val": "valid/images",
        "test": "test/images",
        "names": {i: nom for i, nom in enumerate(classes_gardees)},
    }
    with open(sortie / "data.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(config, f, allow_unicode=True, sort_keys=False)

    print(f"\n=== Dataset fusionné : {sortie} ===")
    for split in ["train", "valid", "test"]:
        print(f"[{split}] " + " | ".join(f"{k} : {v}" for k, v in stats[split].items()))
    print(f"\nFichier de configuration : {sortie / 'data.yaml'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fusionne des datasets YOLO.")
    parser.add_argument("sources", nargs="+", type=Path, help="dossiers des datasets à fusionner")
    parser.add_argument("--sortie", type=Path, required=True, help="dossier du dataset fusionné")
    parser.add_argument("--classes", nargs="+", default=["container-number", "iso-type"],
                        help="classes à garder (par défaut : container-number iso-type)")
    args = parser.parse_args()

    if args.sortie.exists():
        print(f"Le dossier {args.sortie} existe déjà : supprimez-le ou choisissez un autre nom.")
        raise SystemExit(1)
    fusionner(args.sources, args.sortie, args.classes)
