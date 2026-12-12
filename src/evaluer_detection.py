"""
Étape 3.4 : évaluer le détecteur YOLO sur le jeu de test.

Usage (depuis la racine du projet) :
    python src/evaluer_detection.py --modele models/best.pt --data data/detection/data.yaml

Produit dans rapport/resultats/detection_test/ :
  - les métriques officielles YOLO (P, R, mAP50, mAP50-95) + courbes + matrice de confusion
  - metriques.json : les chiffres pour le rapport
  - exemples/ : des images de test avec les prédictions dessinées
  - erreurs/ : les images où un numéro a été RATÉ (rouge = vérité, vert = prédiction)
"""

import argparse
import json
import random
from pathlib import Path

import cv2
import torch
import yaml
from ultralytics import YOLO

EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def iou(a, b):
    """IoU entre deux boîtes (x1, y1, x2, y2)."""
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def lire_verite(label_path, largeur, hauteur):
    """Boîtes réelles du fichier label YOLO -> [(classe, x1, y1, x2, y2)] en pixels."""
    boites = []
    if label_path.exists():
        for ligne in label_path.read_text().splitlines():
            p = ligne.split()
            if len(p) != 5:
                continue
            c, xc, yc, w, h = int(p[0]), *map(float, p[1:])
            boites.append((c, (xc - w / 2) * largeur, (yc - h / 2) * hauteur,
                           (xc + w / 2) * largeur, (yc + h / 2) * hauteur))
    return boites


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--modele", default="models/best.pt")
    parser.add_argument("--data", default="data/detection/data.yaml")
    parser.add_argument("--split", default="test")
    parser.add_argument("--conf", type=float, default=0.25, help="seuil de confiance pour l'analyse d'erreurs")
    parser.add_argument("--sortie", default="rapport/resultats")
    args = parser.parse_args()

    device = 0 if torch.cuda.is_available() else "cpu"
    print(f"Appareil utilisé : {'GPU' if device == 0 else 'CPU'}")
    model = YOLO(args.modele)
    noms = model.names
    sortie = (Path(args.sortie) / f"detection_{args.split}").resolve()

    # ------------------------------------------------------------------
    # 1) Métriques officielles YOLO sur le jeu de test
    # ------------------------------------------------------------------
    m = model.val(data=args.data, split=args.split, device=device, plots=True,
                  project=str(sortie.parent), name=sortie.name, exist_ok=True)

    resultats = {
        "global": {"precision": m.box.mp, "rappel": m.box.mr,
                   "mAP50": m.box.map50, "mAP50-95": m.box.map},
        "par_classe": {},
        "vitesse_ms_par_image": m.speed,
    }
    for i, c in enumerate(m.box.ap_class_index):
        p, r, ap50, ap = m.box.class_result(i)
        resultats["par_classe"][noms[int(c)]] = {"precision": p, "rappel": r, "mAP50": ap50, "mAP50-95": ap}

    # ------------------------------------------------------------------
    # 2) Analyse d'erreurs : numéros ratés et fausses détections
    # ------------------------------------------------------------------
    with open(args.data, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    racine = Path(cfg.get("path", Path(args.data).parent))
    dossier_images = racine / cfg[args.split if args.split != "valid" else "val"]
    dossier_labels = dossier_images.parent / "labels"
    images = sorted(p for p in dossier_images.iterdir() if p.suffix.lower() in EXTENSIONS)

    dossier_erreurs = sortie / "erreurs"
    dossier_exemples = sortie / "exemples"
    dossier_erreurs.mkdir(parents=True, exist_ok=True)
    dossier_exemples.mkdir(parents=True, exist_ok=True)

    id_numero = [k for k, v in noms.items() if v == "container-number"]
    id_numero = id_numero[0] if id_numero else 0

    total_vrais = rates = fausses = 0
    liste_rates = []
    random.seed(0)
    a_montrer = set(random.sample(range(len(images)), min(12, len(images))))

    for idx, img_path in enumerate(images):
        img = cv2.imread(str(img_path))
        H, W = img.shape[:2]
        verite = [b for b in lire_verite(dossier_labels / (img_path.stem + ".txt"), W, H) if b[0] == id_numero]
        pred = model.predict(img, conf=args.conf, device=device, verbose=False)[0]
        pred_boites = [tuple(map(float, b.xyxy[0])) for b in pred.boxes if int(b.cls) == id_numero]

        # Appariement vérité <-> prédiction (IoU >= 0.5)
        utilisees = set()
        rate_ici = 0
        for (_, *g) in verite:
            meilleur = max(range(len(pred_boites)), key=lambda j: iou(g, pred_boites[j]), default=None)
            if meilleur is not None and meilleur not in utilisees and iou(g, pred_boites[meilleur]) >= 0.5:
                utilisees.add(meilleur)
            else:
                rate_ici += 1
        total_vrais += len(verite)
        rates += rate_ici
        fausses += len(pred_boites) - len(utilisees)

        if rate_ici:
            liste_rates.append(img_path.name)
            dessin = img.copy()
            for (_, x1, y1, x2, y2) in verite:
                cv2.rectangle(dessin, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), 3)
            for (x1, y1, x2, y2) in pred_boites:
                cv2.rectangle(dessin, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
            cv2.imwrite(str(dossier_erreurs / img_path.name), dessin)

        if idx in a_montrer:
            cv2.imwrite(str(dossier_exemples / img_path.name), pred.plot())

    resultats["analyse_erreurs"] = {
        "seuil_confiance": args.conf,
        "numeros_reels": total_vrais,
        "numeros_trouves": total_vrais - rates,
        "numeros_rates": rates,
        "fausses_detections": fausses,
        "taux_detection": (total_vrais - rates) / total_vrais if total_vrais else None,
        "images_avec_numero_rate": liste_rates,
    }
    with open(sortie / "metriques.json", "w", encoding="utf-8") as f:
        json.dump(resultats, f, indent=2, ensure_ascii=False, default=float)

    # ------------------------------------------------------------------
    # 3) Résumé à l'écran
    # ------------------------------------------------------------------
    g = resultats["global"]
    print("\n================ RÉSULTATS SUR LE JEU DE TEST ================")
    print(f"{'Global':<18}P={g['precision']:.3f}  R={g['rappel']:.3f}  "
          f"mAP50={g['mAP50']:.3f}  mAP50-95={g['mAP50-95']:.3f}")
    for nom, r in resultats["par_classe"].items():
        print(f"{nom:<18}P={r['precision']:.3f}  R={r['rappel']:.3f}  "
              f"mAP50={r['mAP50']:.3f}  mAP50-95={r['mAP50-95']:.3f}")
    v = m.speed
    print(f"{'Vitesse':<18}{v['preprocess'] + v['inference'] + v['postprocess']:.1f} ms par image")
    e = resultats["analyse_erreurs"]
    print(f"\nNuméros de conteneur (seuil {args.conf}) : {e['numeros_trouves']}/{e['numeros_reels']} trouvés "
          f"({100 * e['taux_detection']:.1f} %), {e['numeros_rates']} ratés, "
          f"{e['fausses_detections']} fausses détections")
    print(f"\nTout est enregistré dans : {sortie}")
    print(f"  - images des numéros ratés : {dossier_erreurs}")
    print(f"  - exemples de prédictions  : {dossier_exemples}")


if __name__ == "__main__":
    main()
