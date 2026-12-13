"""
Entraînement YOLO sur un PC avec carte graphique NVIDIA (ex : RTX 3060).

Usage (le plus simple : double-cliquer sur lancer_entrainement.bat) :
    python entrainer_yolo.py                          # YOLO11m, 50 époques
    python entrainer_yolo.py --modele yolo11x.pt      # le plus gros modèle
    python entrainer_yolo.py --epochs 80

Le script :
  1. vérifie que le GPU est bien utilisé ;
  2. prépare un data.yaml avec le bon chemin pour CE PC ;
  3. entraîne (et REPREND automatiquement si l'entraînement a été coupé) ;
  4. évalue le meilleur modèle sur le jeu de test ;
  5. copie le meilleur modèle dans models/best_<nom>.pt
"""

import argparse
import shutil
from pathlib import Path

import torch
import yaml
from ultralytics import YOLO

# Dossier de travail : celui du script (version autonome), ou le projet si le script est dans src/
ICI = Path(__file__).resolve().parent
RACINE = ICI if (ICI / "data").exists() or ICI.name != "src" else ICI.parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--modele", default="yolo11m.pt", help="yolo11n/s/m/l/x.pt")
    p.add_argument("--data", default=str(RACINE / "data" / "detection"))
    p.add_argument("--epochs", type=int, default=50)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=float, default=-1,
                   help="-1 = taille de lot choisie automatiquement selon la mémoire du GPU")
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()

    # 1) GPU ------------------------------------------------------------
    if not torch.cuda.is_available():
        raise SystemExit("❌ Aucun GPU NVIDIA visible par PyTorch. Réinstallez PyTorch avec CUDA "
                         "(relancez installer.bat) avant de lancer l'entraînement.")
    gpu = torch.cuda.get_device_properties(0)
    print(f"✅ GPU : {gpu.name} ({gpu.total_memory / 1024**3:.1f} Go)")

    # 2) data.yaml avec le chemin de CE PC ------------------------------
    dossier = Path(args.data).resolve()
    with open(dossier / "data.yaml", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    config["path"] = str(dossier)
    data_local = dossier / "data_local.yaml"
    with open(data_local, "w", encoding="utf-8") as f:
        yaml.safe_dump(config, f, sort_keys=False, allow_unicode=True)
    for split in ["train", "valid", "test"]:
        n = len(list((dossier / split / "images").glob("*")))
        print(f"   {split} : {n} images")

    # 3) Entraînement (avec reprise automatique) -----------------------
    nom = Path(args.modele).stem + "_v1"
    projet = RACINE / "runs"
    dernier = projet / nom / "weights" / "last.pt"
    if dernier.exists():
        print(f"↻ Entraînement interrompu trouvé : reprise depuis {dernier}")
        model = YOLO(str(dernier))
        model.train(resume=True)
    else:
        model = YOLO(args.modele)
        model.train(
            data=str(data_local),
            epochs=args.epochs,
            imgsz=args.imgsz,
            batch=int(args.batch) if (args.batch >= 1 or args.batch == -1) else args.batch,
            patience=15,
            workers=args.workers,
            device=0,
            project=str(projet),
            name=nom,
            exist_ok=True,
        )

    # 4) Évaluation sur le test ----------------------------------------
    meilleur = projet / nom / "weights" / "best.pt"
    print(f"\n=== Évaluation de {meilleur} sur le jeu de TEST ===")
    m = YOLO(str(meilleur)).val(data=str(data_local), split="test", device=0,
                                project=str(projet), name=nom + "_test", exist_ok=True)
    print(f"Global : P={m.box.mp:.3f}  R={m.box.mr:.3f}  mAP50={m.box.map50:.3f}  mAP50-95={m.box.map:.3f}")
    for i, c in enumerate(m.box.ap_class_index):
        pr, r, ap50, ap = m.box.class_result(i)
        print(f"{m.names[int(c)]:<18}P={pr:.3f}  R={r:.3f}  mAP50={ap50:.3f}  mAP50-95={ap:.3f}")

    # 5) Copie du meilleur modèle --------------------------------------
    (RACINE / "models").mkdir(exist_ok=True)
    cible = RACINE / "models" / f"best_{Path(args.modele).stem}.pt"
    shutil.copy2(meilleur, cible)
    print(f"\n✅ Meilleur modèle copié dans : {cible}")
    print(f"   Courbes et résultats : {projet / nom}")


if __name__ == "__main__":   # obligatoire sous Windows (chargement des images en parallèle)
    main()
