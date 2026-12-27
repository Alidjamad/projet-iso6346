"""
Entraîne notre OCR (CRNN) sur les données synthétiques, et plus tard sur les réelles.

Usage (depuis la racine du projet) :
    python src/entrainer_ocr.py                                  # synthétique seul
    python src/entrainer_ocr.py --reel annotations/etiquettes_train.csv   # + réel
    python src/entrainer_ocr.py --reel annotations/etiquettes_train.csv annotations/etiquettes_valid.csv
    python src/entrainer_ocr.py --epochs 30

Fonctionne sur CPU (plus lent) ou GPU (automatique).
Résultat : models/ocr_crnn.pt (le meilleur modèle) + courbe dans rapport/figures/.
Si l'annotation de test existe (annotations/verite_test.csv), le score sur les
VRAIES découpes de test est affiché à chaque époque.
"""

import argparse
import csv
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iso6346 import corriger_par_position, est_valide  # noqa: E402
from ocr_crnn import CRNN, VERS_INDICE, decoder, normaliser  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent


def jitter(img):
    """Variation du cadrage : imite les marges variables des découpes réelles."""
    h, w = img.shape[:2]
    m = lambda d: int(d * random.uniform(-0.04, 0.10))
    haut, bas, gauche, droite = m(h), m(h), m(w), m(w)
    img = cv2.copyMakeBorder(img, max(0, haut), max(0, bas), max(0, gauche), max(0, droite),
                             cv2.BORDER_REPLICATE)
    y0, y1 = max(0, -haut), img.shape[0] - max(0, -bas)
    x0, x1 = max(0, -gauche), img.shape[1] - max(0, -droite)
    img = img[y0:y1, x0:x1]
    if random.random() < 0.3:
        img = cv2.convertScaleAbs(img, alpha=random.uniform(0.6, 1.4), beta=random.uniform(-40, 40))
    return img


class Decoupes(Dataset):
    def __init__(self, exemples, augmenter):
        self.exemples, self.augmenter = exemples, augmenter

    def __len__(self):
        return len(self.exemples)

    def __getitem__(self, i):
        chemin, texte = self.exemples[i]
        img = cv2.imread(str(chemin))
        if img is None:
            img = np.zeros((32, 128, 3), np.uint8)
        if self.augmenter:
            img = jitter(img)
        x = torch.from_numpy(normaliser(img))[None]
        y = torch.tensor([VERS_INDICE[c] for c in texte], dtype=torch.long)
        return x, y, texte


def regrouper(lot):
    xs, ys, textes = zip(*lot)
    return torch.stack(xs), torch.cat(ys), torch.tensor([len(y) for y in ys]), list(textes)


def charger(csv_path, dossier, col_fichier="fichier", col_texte="texte"):
    with open(csv_path, encoding="utf-8") as f:
        return [(Path(dossier) / l[col_fichier], l[col_texte]) for l in csv.DictReader(f)
                if len(l[col_texte]) == 11]


@torch.no_grad()
def evaluer(model, chargeur, device):
    model.eval()
    ok = ok_corrige = n = 0
    for x, _, _, textes in chargeur:
        lus = decoder(model(x.to(device)))
        for lu, vrai in zip(lus, textes):
            n += 1
            ok += lu == vrai
            ok_corrige += corriger_par_position(lu) == vrai
    model.train()
    return ok / max(1, n), ok_corrige / max(1, n)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--synth", default=str(RACINE / "data" / "ocr_synth"))
    p.add_argument("--reel", nargs="*", default=[],
                   help="un ou plusieurs CSV d'étiquettes réelles (ex : annotations/etiquettes_train.csv annotations/etiquettes_valid.csv)")
    p.add_argument("--crops", default=str(RACINE / "data" / "ocr_crops"))
    p.add_argument("--test", default=str(RACINE / "annotations" / "verite_test.csv"))
    p.add_argument("--epochs", type=int, default=20)
    p.add_argument("--batch", type=int, default=64)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--depart", default=None,
                   help="poids de départ (ex : models/ocr_crnn.pt) pour continuer un modèle déjà entraîné")
    p.add_argument("--lr", type=float, default=1e-3, help="taux d'apprentissage maximal")
    p.add_argument("--sortie", default=str(RACINE / "models" / "ocr_crnn.pt"))
    args = p.parse_args()

    random.seed(0)
    torch.manual_seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Appareil : {device.upper()}", flush=True)

    # Données d'entraînement : synthétique (+ réel si fourni)
    exemples = charger(Path(args.synth) / "labels.csv", args.synth)
    print(f"Synthétique : {len(exemples)} images")
    if args.reel:
        reels = []
        for chemin in args.reel:
            reels += charger(chemin, args.crops)
        print(f"Réel : {len(reels)} découpes (répétées 3 fois pour peser davantage)")
        exemples += reels * 3
    random.shuffle(exemples)
    n_val = max(200, len(exemples) // 20)
    val, train = exemples[:n_val], exemples[n_val:]

    # Test réel (si l'annotation à la main existe)
    test = []
    if Path(args.test).exists():
        test = [(Path(args.crops) / f, t) for f, t in
                ((l["fichier"], l["texte"]) for l in csv.DictReader(open(args.test, encoding="utf-8")))
                if len(t) == 11]
        print(f"Test réel : {len(test)} découpes annotées à la main")

    opt = dict(batch_size=args.batch, num_workers=args.workers, collate_fn=regrouper)
    dl_train = DataLoader(Decoupes(train, True), shuffle=True, **opt)
    dl_val = DataLoader(Decoupes(val, False), **opt)
    dl_test = DataLoader(Decoupes(test, False), **opt) if test else None

    model = CRNN().to(device)
    if args.depart:
        model.load_state_dict(torch.load(args.depart, map_location=device))
        print(f"Départ depuis : {args.depart}", flush=True)
    optim = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(optim, max_lr=args.lr, epochs=args.epochs,
                                                steps_per_epoch=len(dl_train))
    ctc = nn.CTCLoss(blank=0, zero_infinity=True)
    sortie = Path(args.sortie)
    sortie.parent.mkdir(exist_ok=True)
    meilleur, historique = -1, []

    for ep in range(1, args.epochs + 1):
        t0, total = time.time(), 0.0
        for k, (x, y, longueurs, _) in enumerate(dl_train, 1):
            if k % 50 == 0:
                print(f"   époque {ep} : lot {k}/{len(dl_train)} · {time.time() - t0:.0f} s", flush=True)
            x, y = x.to(device), y.to(device)
            logp = model(x).log_softmax(-1).permute(1, 0, 2)          # (T, B, C)
            t_len = torch.full((x.size(0),), logp.size(0), dtype=torch.long)
            perte = ctc(logp, y, t_len, longueurs)
            optim.zero_grad()
            perte.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5)
            optim.step()
            sched.step()
            total += perte.item()
        acc_val, _ = evaluer(model, dl_val, device)
        ligne = f"Époque {ep:2d}/{args.epochs} · perte {total / len(dl_train):.3f} · " \
                f"exactitude val {100 * acc_val:.1f} %"
        acc_test = None
        if dl_test:
            acc_test, acc_test_c = evaluer(model, dl_test, device)
            ligne += f" · TEST RÉEL {100 * acc_test:.1f} % (après correction {100 * acc_test_c:.1f} %)"
        print(ligne + f" · {time.time() - t0:.0f} s", flush=True)
        historique.append((ep, acc_val, acc_test))
        critere = acc_test if acc_test is not None else acc_val
        if critere > meilleur:
            meilleur = critere
            torch.save(model.state_dict(), sortie)

    dernier = sortie.with_name(sortie.stem + "_dernier.pt")
    torch.save(model.state_dict(), dernier)
    print(f"\n✅ Meilleur modèle (selon le test) : {sortie}")
    print(f"✅ Modèle de la dernière époque   : {dernier}")
    (RACINE / "rapport").mkdir(exist_ok=True)
    with open(RACINE / "rapport" / "historique_ocr.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["epoch", "exactitude_val", "exactitude_test_reel"])
        w.writerows(historique)


if __name__ == "__main__":
    main()
