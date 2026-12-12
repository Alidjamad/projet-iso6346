"""
Génère des découpes SYNTHÉTIQUES de numéros de conteneurs, avec leur texte exact.

Chaque image imite une découpe réelle :
  - numéro ISO 6346 VALIDE (clé calculée par notre module) ;
  - clé dans un petit cadre (comme sur les vrais conteneurs) ;
  - 4 dispositions : 1 ligne, 2 lignes, vertical 1 colonne, vertical 2 colonnes ;
  - fond de tôle ondulée colorée, rouille, saleté, flou, bruit, compression JPEG, petite rotation.

Usage (depuis la racine du projet) :
    python src/generer_synthetique.py --n 200        # petit essai
    python src/generer_synthetique.py --n 20000      # le vrai jeu (quelques minutes)

Résultat :
    data/ocr_synth/images/*.jpg
    data/ocr_synth/labels.csv          (fichier, texte, disposition)
    rapport/figures/exemples_synthetiques.jpg   (planche d'exemples pour le rapport)
"""

import argparse
import csv
import random
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iso6346 import calculer_cle  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent

# Polices "industrielles" présentes sous Windows (Bahnschrift ressemble à la police DIN
# des conteneurs), puis des solutions de secours Linux / Mac.
POLICES_CANDIDATES = [
    "C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/ARIALNB.TTF", "C:/Windows/Fonts/impact.ttf",
    "C:/Windows/Fonts/calibrib.ttf", "C:/Windows/Fonts/verdanab.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
    "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
]
POLICES = [p for p in POLICES_CANDIDATES if Path(p).exists()]

# Codes propriétaires réalistes (vus dans nos données) + des codes aléatoires
PROPRIETAIRES = ["MSC", "MSK", "MAE", "CMA", "TGH", "TCK", "TCN", "DFS", "EIT", "KKT", "BSI",
                 "TEM", "CAI", "TRH", "OOL", "HLX", "MRK", "SEG", "TLL", "FCI", "GES", "TCL",
                 "BMO", "DRY", "WHL", "YML", "EGH", "TWC", "SLS", "HMC", "FSC", "CXD", "UES"]

# Couleurs de conteneurs (BGR) et couleur du texte associée
COULEURS = [((40, 45, 160), (235, 235, 235)), ((120, 70, 30), (240, 240, 240)),
            ((60, 120, 50), (235, 235, 235)), ((130, 130, 125), (245, 245, 245)),
            ((30, 90, 200), (245, 245, 245)), ((40, 60, 110), (230, 230, 230)),
            ((200, 200, 195), (40, 40, 40)), ((150, 110, 60), (245, 245, 245)),
            ((25, 30, 35), (230, 230, 230)), ((160, 150, 40), (240, 240, 240))]


def numero_aleatoire():
    if random.random() < 0.6:
        prop = random.choice(PROPRIETAIRES)
    else:
        prop = "".join(random.choice("ABCDEFGHIJKLMNOPRSTUVWXYZ") for _ in range(3))
    cat = random.choices("UJZ", weights=[0.96, 0.02, 0.02])[0]
    serie = "".join(random.choice("0123456789") for _ in range(6))
    debut = prop + cat + serie
    return debut + str(calculer_cle(debut))


def fond_tole(h, w, couleur, vertical_ondulation):
    """Tôle ondulée : bandes claires/sombres régulières + variations."""
    img = np.zeros((h, w, 3), np.float32)
    img[:] = couleur
    periode = random.uniform(10, 28)
    axe = np.arange(w if vertical_ondulation else h, dtype=np.float32)
    onde = 1 + random.uniform(0.08, 0.25) * np.sin(2 * np.pi * axe / periode + random.uniform(0, 6))
    onde = onde[None, :, None] if vertical_ondulation else onde[:, None, None]
    img *= onde
    img *= random.uniform(0.7, 1.25)  # éclairage global
    return img


def salir(img):
    """Rouille, taches, rayures."""
    h, w = img.shape[:2]
    for _ in range(random.randint(0, 8)):
        cx, cy = random.randint(0, w), random.randint(0, h)
        r = random.randint(2, max(3, min(h, w) // 4))
        couleur = random.choice([(30, 60, 120), (20, 40, 80), (90, 90, 90), (200, 200, 200)])
        calque = img.copy()
        cv2.circle(calque, (cx, cy), r, couleur, -1)
        a = random.uniform(0.15, 0.5)
        img = cv2.addWeighted(calque, a, img, 1 - a, 0)
    for _ in range(random.randint(0, 3)):
        p1 = (random.randint(0, w), random.randint(0, h))
        p2 = (random.randint(0, w), random.randint(0, h))
        cv2.line(img, p1, p2, (random.randint(60, 200),) * 3, 1)
    return img


def dessiner_texte(lignes, police, couleur_texte, taille, cadre_cle, espacement):
    """
    Dessine des lignes de texte (liste de chaînes). Le DERNIER caractère de la dernière
    ligne est la clé : on peut l'entourer d'un cadre. Renvoie un masque (0-255).
    """
    f = ImageFont.truetype(police, taille)
    hauteur_ligne = int(taille * espacement)
    largeurs = [sum(f.getlength(c) for c in l) + taille * 0.25 * len(l) for l in lignes]
    W = int(max(largeurs) + taille * 1.5)
    H = int(hauteur_ligne * len(lignes) + taille * 0.8)
    masque = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(masque)
    y = int(taille * 0.3)
    for k, ligne in enumerate(lignes):
        x = int(taille * 0.4)
        for j, c in enumerate(ligne):
            if c == " ":
                x += int(taille * 0.5)
                continue
            d.text((x, y), c, font=f, fill=255)
            est_cle = cadre_cle and k == len(lignes) - 1 and j == len(ligne) - 1
            if est_cle:
                bb = d.textbbox((x, y), c, font=f)
                m = max(2, taille // 8)
                d.rectangle([bb[0] - m, bb[1] - m, bb[2] + m, bb[3] + m],
                            outline=255, width=max(1, taille // 14))
            x += int(f.getlength(c) + taille * 0.25)
        y += hauteur_ligne
    return np.array(masque)


def dessiner_vertical(numero, police, taille, cadre_cle, deux_colonnes):
    """Caractères empilés les uns sous les autres (une ou deux colonnes)."""
    f = ImageFont.truetype(police, taille)
    pas = int(taille * random.uniform(1.0, 1.25))
    colonnes = [numero[:4], numero[4:]] if deux_colonnes else [numero]
    hmax = max(len(c) for c in colonnes)
    W = int(taille * (1.6 * len(colonnes) + 0.6))
    H = int(pas * hmax + taille * 0.8)
    masque = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(masque)
    for ci, col in enumerate(colonnes):
        for j, c in enumerate(col):
            x = int(taille * (0.4 + 1.6 * ci) + (taille - f.getlength(c)) / 2)
            y = int(taille * 0.3 + j * pas)
            d.text((x, y), c, font=f, fill=255)
            if cadre_cle and ci == len(colonnes) - 1 and j == len(col) - 1:
                bb = d.textbbox((x, y), c, font=f)
                m = max(2, taille // 8)
                d.rectangle([bb[0] - m, bb[1] - m, bb[2] + m, bb[3] + m],
                            outline=255, width=max(1, taille // 14))
    return np.array(masque)


def degrader(img):
    """Flou, bruit, contraste, compression : comme une vraie caméra de gate."""
    h, w = img.shape[:2]
    # petite rotation / perspective
    angle = random.uniform(-3, 3)
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    img = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REPLICATE)
    if random.random() < 0.5:
        k = random.choice([3, 5])
        img = cv2.GaussianBlur(img, (k, k), 0)
    if random.random() < 0.3:  # flou de mouvement
        k = random.randint(3, 7)
        noyau = np.zeros((k, k), np.float32)
        noyau[k // 2, :] = 1 / k
        img = cv2.filter2D(img, -1, noyau)
    bruit = np.random.normal(0, random.uniform(2, 12), img.shape).astype(np.float32)
    img = np.clip(img.astype(np.float32) + bruit, 0, 255).astype(np.uint8)
    if random.random() < 0.5:  # basse résolution puis agrandissement (numéro lointain)
        f = random.uniform(0.35, 0.8)
        petit = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        img = cv2.resize(petit, (w, h), interpolation=cv2.INTER_LINEAR)
    q = random.randint(35, 90)
    _, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def generer_une():
    numero = numero_aleatoire()
    disposition = random.choices(["1ligne", "2lignes", "vertical", "vertical2col"],
                                 weights=[0.35, 0.10, 0.45, 0.10])[0]
    police = random.choice(POLICES)
    taille = random.randint(28, 56)
    cadre = random.random() < 0.85
    fond, couleur_texte = random.choice(COULEURS)

    if disposition == "1ligne":
        masque = dessiner_texte([f"{numero[:4]} {numero[4:10]} {numero[10]}"], police, couleur_texte,
                                taille, cadre, 1.3)
    elif disposition == "2lignes":
        masque = dessiner_texte([numero[:4], f"{numero[4:10]} {numero[10]}"], police, couleur_texte,
                                taille, cadre, random.uniform(1.15, 1.4))
    else:
        masque = dessiner_vertical(numero, police, taille, cadre, disposition == "vertical2col")

    h, w = masque.shape
    img = fond_tole(h, w, fond, vertical_ondulation=(disposition in ("1ligne", "2lignes")))
    img = salir(img)
    alpha = (masque.astype(np.float32) / 255)[:, :, None] * random.uniform(0.75, 1.0)
    img = img * (1 - alpha) + np.array(couleur_texte, np.float32) * alpha
    img = np.clip(img, 0, 255).astype(np.uint8)
    return degrader(img), numero, disposition


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--sortie", default=str(RACINE / "data" / "ocr_synth"))
    p.add_argument("--graine", type=int, default=0)
    args = p.parse_args()
    if not POLICES:
        raise SystemExit("Aucune police trouvée : ajoutez un chemin de police .ttf dans POLICES_CANDIDATES.")
    random.seed(args.graine)
    np.random.seed(args.graine)

    sortie = Path(args.sortie)
    (sortie / "images").mkdir(parents=True, exist_ok=True)
    print(f"Polices utilisées : {[Path(p).name for p in POLICES]}")
    exemples = []
    with open(sortie / "labels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["fichier", "texte", "disposition"])
        for i in range(args.n):
            img, numero, disp = generer_une()
            nom = f"synth_{i:06d}.jpg"
            cv2.imwrite(str(sortie / "images" / nom), img)
            w.writerow([f"images/{nom}", numero, disp])
            if len(exemples) < 24:
                exemples.append(img)
            if (i + 1) % 1000 == 0:
                print(f"   {i + 1}/{args.n}", flush=True)

    # planche d'exemples pour le rapport
    cases = []
    for im in exemples:
        h, w = im.shape[:2]
        f = 180 / max(h, w)
        im = cv2.resize(im, (max(1, int(w * f)), max(1, int(h * f))))
        case = np.full((190, 190, 3), 255, np.uint8)
        case[5:5 + im.shape[0], 5:5 + im.shape[1]] = im
        cases.append(case)
    while len(cases) % 8:
        cases.append(np.full((190, 190, 3), 255, np.uint8))
    planche = np.vstack([np.hstack(cases[i:i + 8]) for i in range(0, len(cases), 8)])
    fig = RACINE / "rapport" / "figures" / "exemples_synthetiques.jpg"
    fig.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(fig), planche)
    print(f"\n✅ {args.n} images dans {sortie / 'images'}")
    print(f"   Étiquettes : {sortie / 'labels.csv'}")
    print(f"   Planche d'exemples : {fig}")


if __name__ == "__main__":
    main()
