"""
Notre propre modèle de lecture (OCR) : un CRNN (CNN + LSTM + CTC).

- CNN  : extrait les formes des caractères ;
- LSTM : lit la séquence de gauche à droite ;
- CTC  : permet d'apprendre sans savoir où est chaque caractère dans l'image.

Avant d'entrer dans le modèle, chaque découpe est NORMALISÉE en une seule ligne :
  - numéro vertical  -> tourné de 90° (le haut devient la gauche) ;
  - deux colonnes / deux lignes -> coupées en deux puis mises bout à bout.
La même normalisation est utilisée à l'entraînement et à la lecture.
"""

import numpy as np
import cv2
import torch
import torch.nn as nn

CARACTERES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
VERS_INDICE = {c: i + 1 for i, c in enumerate(CARACTERES)}   # 0 = "blanc" du CTC
HAUTEUR, LARGEUR = 32, 256


# ---------------------------------------------------------------------
# Normalisation : n'importe quelle découpe -> une ligne de texte
# ---------------------------------------------------------------------
def _encre(gris):
    """Masque binaire du texte (texte = 1), quel que soit le contraste."""
    _, b = cv2.threshold(gris, 0, 1, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return b if b.mean() < 0.5 else 1 - b


def _couper_en_deux(gris, axe):
    """
    Cherche une bande vide au milieu (axe=0 : coupe horizontale entre deux lignes ;
    axe=1 : coupe verticale entre deux colonnes). Renvoie (partie1, partie2) ou None.
    """
    profil = _encre(gris).sum(axis=1 - axe).astype(np.float32)
    n = len(profil)
    if n < 10 or profil.max() == 0:
        return None
    milieu = profil[int(n * 0.3):int(n * 0.7)]
    k = int(np.argmin(milieu)) + int(n * 0.3)
    if profil[k] > 0.08 * profil.max():   # pas de vraie bande vide
        return None
    return (gris[:k], gris[k:]) if axe == 0 else (gris[:, :k], gris[:, k:])


def _bout_a_bout(a, b):
    h = max(a.shape[0], b.shape[0])
    a = cv2.resize(a, (max(1, int(a.shape[1] * h / a.shape[0])), h))
    b = cv2.resize(b, (max(1, int(b.shape[1] * h / b.shape[0])), h))
    espace = np.full((h, max(4, h // 3)), int(np.median(a)), np.uint8)
    return np.hstack([a, espace, b])


def normaliser(decoupe_bgr):
    """Découpe (BGR) -> image en niveaux de gris HAUTEUR x LARGEUR, valeurs 0..1."""
    gris = cv2.cvtColor(decoupe_bgr, cv2.COLOR_BGR2GRAY) if decoupe_bgr.ndim == 3 else decoupe_bgr
    h, w = gris.shape
    if h > w:   # vertical
        deux = _couper_en_deux(gris, axe=1) if h / w < 6 else None
        if deux:
            a, b = (cv2.rotate(x, cv2.ROTATE_90_COUNTERCLOCKWISE) for x in deux)
            gris = _bout_a_bout(a, b)
        else:
            gris = cv2.rotate(gris, cv2.ROTATE_90_COUNTERCLOCKWISE)
    elif w / h < 3.2:   # probablement deux lignes
        deux = _couper_en_deux(gris, axe=0)
        if deux:
            gris = _bout_a_bout(*deux)
    # mise à la taille fixe en gardant les proportions (fond complété à droite)
    h, w = gris.shape
    nw = min(LARGEUR, max(1, int(w * HAUTEUR / h)))
    gris = cv2.resize(gris, (nw, HAUTEUR), interpolation=cv2.INTER_AREA)
    sortie = np.full((HAUTEUR, LARGEUR), int(np.median(gris)), np.uint8)
    sortie[:, :nw] = gris
    sortie = sortie.astype(np.float32) / 255.0
    return (sortie - sortie.mean()) / (sortie.std() + 1e-6)


# ---------------------------------------------------------------------
# Le modèle
# ---------------------------------------------------------------------
def bloc(cin, cout):
    return nn.Sequential(nn.Conv2d(cin, cout, 3, padding=1), nn.BatchNorm2d(cout), nn.ReLU(inplace=True))


class CRNN(nn.Module):
    def __init__(self, n_classes=len(CARACTERES) + 1):
        super().__init__()
        self.cnn = nn.Sequential(
            bloc(1, 64), nn.MaxPool2d(2, 2),            # 16 x 128
            bloc(64, 128), nn.MaxPool2d(2, 2),          # 8 x 64
            bloc(128, 256), bloc(256, 256), nn.MaxPool2d((2, 1), (2, 1)),   # 4 x 64
            bloc(256, 256), nn.MaxPool2d((4, 1), (4, 1)),                   # 1 x 64
            nn.Dropout(0.2),
        )
        self.rnn = nn.LSTM(256, 128, num_layers=2, bidirectional=True, batch_first=True, dropout=0.2)
        self.fc = nn.Linear(256, n_classes)

    def forward(self, x):                 # x : (B, 1, 32, 256)
        f = self.cnn(x).squeeze(2)        # (B, 256, 64)
        f, _ = self.rnn(f.permute(0, 2, 1))
        return self.fc(f)                 # (B, 64, n_classes)


def decoder(logits):
    """Décodage CTC glouton : on retire les répétitions et les blancs."""
    sorties = []
    for seq in logits.argmax(-1).cpu().numpy():
        texte, prec = [], 0
        for k in seq:
            if k != prec and k != 0:
                texte.append(CARACTERES[k - 1])
            prec = k
        sorties.append("".join(texte))
    return sorties


class LecteurCRNN:
    """Utilisation du modèle entraîné : lecteur.lire(decoupe_bgr) -> texte."""

    def __init__(self, chemin="models/ocr_crnn.pt", device=None):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model = CRNN().to(self.device)
        self.model.load_state_dict(torch.load(chemin, map_location=self.device))
        self.model.eval()

    @torch.no_grad()
    def lire(self, decoupe_bgr):
        x = torch.from_numpy(normaliser(decoupe_bgr))[None, None].to(self.device)
        return decoder(self.model(x))[0]
