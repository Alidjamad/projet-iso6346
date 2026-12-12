"""
Lecture (OCR) d'un numéro de conteneur à partir d'une découpe.

Idée : on essaie plusieurs façons de lire la découpe (telle quelle,
tournée, caractères verticaux remis en ligne...) et on laisse la
CLÉ ISO 6346 choisir : la première lecture dont la clé est valide gagne.

Utilisation :
    from ocr_lecture import LecteurOCR
    lecteur = LecteurOCR()
    resultat = lecteur.lire_numero(decoupe_bgr)
    print(resultat["numero"], resultat["valide"])
"""

import itertools
import re
from pathlib import Path

import cv2
import numpy as np

from iso6346 import calculer_cle, corriger_par_position, est_valide, FORMAT

FORMAT_10 = re.compile(r"^[A-Z]{3}[UJZ]\d{6}$")   # les 10 premiers caractères, sans la clé

CARACTERES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
FORMAT_ISO_TYPE = re.compile(r"^[0-9L][0-9][A-Z][0-9]$")


# ---------------------------------------------------------------------
# Préparation des images
# ---------------------------------------------------------------------
def agrandir(img, petit_cote_min=96):
    """Agrandit les petites découpes : l'OCR lit mal les caractères minuscules."""
    h, w = img.shape[:2]
    facteur = petit_cote_min / min(h, w)
    if facteur > 1:
        img = cv2.resize(img, None, fx=facteur, fy=facteur, interpolation=cv2.INTER_CUBIC)
    return img


def effacer_cadre(zone):
    """
    Efface les traits longs (bords du cadre autour de la clé) pour ne garder que le chiffre.
    Renvoie une image texte noir sur fond blanc, avec une marge blanche.
    """
    gris = cv2.cvtColor(zone, cv2.COLOR_BGR2GRAY)
    _, b = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if np.mean(b) > 127:          # on veut le texte en blanc pour les opérations
        b = 255 - b
    H, W = b.shape
    horiz = cv2.morphologyEx(b, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(5, int(W * 0.6)), 1)))
    vert = cv2.morphologyEx(b, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(5, int(H * 0.6)))))
    propre = cv2.subtract(b, cv2.bitwise_or(horiz, vert))
    propre = 255 - propre         # texte noir sur blanc
    propre = cv2.copyMakeBorder(propre, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
    return cv2.cvtColor(propre, cv2.COLOR_GRAY2BGR)


def remettre_en_ligne(img):
    """
    Pour un numéro VERTICAL (lettres empilées les unes sous les autres) :
    on repère chaque caractère grâce aux bandes horizontales vides entre eux,
    puis on les recolle côte à côte pour former une ligne horizontale.
    """
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, binaire = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # le texte doit être "blanc sur noir" : on inverse si le fond est majoritairement blanc
    if np.mean(binaire) > 127:
        binaire = 255 - binaire
    profil = binaire.sum(axis=1) / 255          # quantité d'encre par ligne de pixels
    seuil = max(1, 0.05 * binaire.shape[1])
    lignes_encre = profil > seuil

    morceaux, debut = [], None
    for y, encre in enumerate(lignes_encre):
        if encre and debut is None:
            debut = y
        elif not encre and debut is not None:
            if y - debut >= 0.25 * binaire.shape[1]:   # ignore les petites taches
                morceaux.append((debut, y))
            debut = None
    if debut is not None:
        morceaux.append((debut, len(lignes_encre)))
    if len(morceaux) < 4:
        return None

    hauteur = max(b - a for a, b in morceaux)
    fond = np.median(img.reshape(-1, 3), axis=0).astype(np.uint8).tolist()
    caracteres = []
    for a, b in morceaux:
        c = img[a:b]
        c = cv2.copyMakeBorder(c, 0, hauteur - (b - a), 0, 0, cv2.BORDER_REPLICATE)
        caracteres.append(c)
        caracteres.append(np.full((hauteur, max(4, hauteur // 6), 3), fond, dtype=np.uint8))
    ligne = np.hstack(caracteres)
    marge = max(8, hauteur // 3)   # un peu de fond autour : l'OCR lit mal le texte collé au bord
    return cv2.copyMakeBorder(ligne, marge, marge, marge, marge, cv2.BORDER_CONSTANT, value=fond)


# ---------------------------------------------------------------------
# Extraction d'un numéro valide dans un texte lu
# ---------------------------------------------------------------------
PARASITES = set("1ILJ")   # caractères que les bords du cadre de la clé font apparaître


def chercher_numero(texte):
    """
    Transforme un texte lu en numéro de 11 caractères.
    Renvoie (numero, valide).

    RÈGLES DE PRUDENCE :
    1. "valide" seulement si l'on obtient EXACTEMENT 11 caractères avec une clé correcte.
       (Chercher un numéro valide n'importe où dans un texte plus long finirait par en
       "trouver" un par hasard : environ 1 chance sur 10 à chaque essai.)
    2. Exception contrôlée : le petit cadre autour de la clé est souvent lu comme un
       "1" ou un "I" en trop. Si le texte fait 12 ou 13 caractères, on essaie de retirer
       ces caractères parasites UNIQUEMENT après le 10e caractère (autour de la clé).
       On n'accepte que si une seule version obtient une clé valide.
    """
    s = re.sub(r"[^A-Z0-9]", "", texte.upper())
    if len(s) == 11:
        numero = corriger_par_position(s)
        return numero, est_valide(numero)
    if 12 <= len(s) <= 13:
        positions = [i for i, c in enumerate(s) if c in PARASITES and i >= 10]
        valides = set()
        for comb in itertools.combinations(positions, len(s) - 11):
            t = corriger_par_position("".join(c for i, c in enumerate(s) if i not in comb))
            if est_valide(t):
                valides.add(t)
        if len(valides) == 1:
            return valides.pop(), True
    # sinon : une proposition pour l'agent, jamais "valide"
    for i in range(0, max(0, len(s) - 10)):
        fenetre = corriger_par_position(s[i:i + 11])
        if FORMAT.match(fenetre):
            return fenetre, False
    return (corriger_par_position(s[:11]) if s else ""), False


# ---------------------------------------------------------------------
# Le lecteur
# ---------------------------------------------------------------------
class LecteurOCR:
    def __init__(self, gpu=False, crnn=None, rotations=True, codes=None, relecture_cle=False):
        """
        crnn          : chemin d'un modèle CRNN entraîné (ex : models/ocr_crnn.pt) -> une lecture en plus
        rotations     : essayer aussi la découpe tournée de 90° (utile pour les photos couchées,
                        mais source de faux numéros sur les verticaux)
        codes         : fichier CSV d'étiquettes (colonne "texte") -> liste des codes propriétaires
                        CONNUS ; un numéro dont le code est inconnu n'est jamais validé
        relecture_cle : relire la clé encadrée à part (désactivé : mesuré, il crée autant de faux
                        acceptés que de bonnes lectures)
        """
        import easyocr
        self.reader = easyocr.Reader(["en"], gpu=gpu, verbose=False)
        self.rotations = rotations
        self.relecture_cle = relecture_cle
        self.codes = None
        if codes and Path(codes).exists():
            import csv
            with open(codes, encoding="utf-8-sig") as f:
                self.codes = {l["texte"][:4] for l in csv.DictReader(f) if len(l.get("texte", "")) == 11}
        self.crnn = None
        if crnn and Path(crnn).exists():
            from ocr_crnn import LecteurCRNN
            self.crnn = LecteurCRNN(crnn)

    def _lire_texte(self, img, vertical=False):
        """Lit le texte d'une image et remet les morceaux dans l'ordre de lecture."""
        res = self.reader.readtext(img, allowlist=CARACTERES, detail=1, paragraph=False)
        if not res:
            return ""
        morceaux = []
        for boite, texte, conf in res:
            xs = [p[0] for p in boite]
            ys = [p[1] for p in boite]
            morceaux.append((np.mean(xs), np.mean(ys), max(ys) - min(ys), max(xs) - min(xs), texte))
        if vertical:
            # colonnes de gauche à droite, puis de haut en bas dans chaque colonne
            larg = np.median([m[3] for m in morceaux]) or 1
            morceaux.sort(key=lambda m: (round(m[0] / (larg * 1.5)), m[1]))
        else:
            # lignes de haut en bas, puis de gauche à droite dans chaque ligne
            haut = np.median([m[2] for m in morceaux]) or 1
            morceaux.sort(key=lambda m: (round(m[1] / (haut * 0.8)), m[0]))
        return "".join(m[4] for m in morceaux)

    def lire_numero(self, decoupe):
        """
        Lit un numéro de conteneur. Renvoie un dictionnaire :
          numero    : les 11 caractères retenus ('' si rien)
          valide    : True si la clé ISO 6346 est correcte
          methode   : quelle façon de lire a donné le résultat
          essais    : tout ce qui a été essayé (pour comprendre les erreurs)
        """
        img = agrandir(decoupe)
        h, w = img.shape[:2]
        vertical = h > w

        essais = []  # (methode, image, lecture verticale ?)
        essais.append(("telle quelle", img, vertical))
        if vertical:
            ligne = remettre_en_ligne(img)
            if ligne is not None:
                essais.append(("caracteres remis en ligne", ligne, False))
        if self.rotations:
            essais.append(("tournee 90 droite", cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE), False))
            essais.append(("tournee 90 gauche", cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE), False))

        journal = []
        for methode, im, vert in essais:
            texte = self._lire_texte(im, vertical=vert)
            numero, valide = chercher_numero(texte)
            journal.append({"methode": methode, "texte_brut": texte, "numero": numero, "valide": valide})
        # Le CRNN passe EN DERNIER : il peut faire valider un numéro (si sa clé est bonne),
        # mais quand rien n'est validé, c'est la lecture d'EasyOCR qui est proposée à l'agent.
        if self.crnn is not None:   # notre modèle lit la découpe d'origine (il fait sa propre mise en ligne)
            texte = self.crnn.lire(decoupe)
            numero, valide = chercher_numero(texte)
            journal.append({"methode": "crnn", "texte_brut": texte, "numero": numero, "valide": valide})

        # DEUXIÈME RÈGLE DE PRUDENCE : si deux façons de lire donnent deux numéros
        # valides DIFFÉRENTS, on ne sait pas lequel est le bon -> l'agent vérifie.
        valides = {e["numero"] for e in journal if e["valide"]}
        if len(valides) == 1:
            numero = valides.pop()
            methode = next(e["methode"] for e in journal if e["valide"])
            # QUATRIÈME RÈGLE : le code propriétaire doit exister (liste des codes connus)
            if self.codes is not None and numero[:4] not in self.codes:
                return {"numero": numero, "valide": False,
                        "methode": f"code proprietaire inconnu ({numero[:4]})", "essais": journal}
            return {"numero": numero, "valide": True, "methode": methode, "essais": journal}
        if len(valides) > 1:
            premier = next(e for e in journal if e["valide"])
            return {"numero": premier["numero"], "valide": False,
                    "methode": "conflit entre lectures", "essais": journal}

        # TROISIÈME CHANCE : la clé encadrée. Souvent l'OCR lit bien les 10 premiers
        # caractères mais perd ou déforme le chiffre dans son cadre. On relit ALORS ce
        # chiffre seul, à part, cadre effacé. Il doit être lu sans ambiguïté ET être égal
        # à la clé calculée sur les 10 premiers : c'est le contrôle ISO 6346 habituel,
        # avec simplement un lecteur dédié pour le dernier chiffre.
        prefixes = set()
        for e in journal:
            s = re.sub(r"[^A-Z0-9]", "", e["texte_brut"].upper())
            if 10 <= len(s) <= 12:
                p = corriger_par_position(s[:10])
                if FORMAT_10.match(p):
                    prefixes.add(p)
        if self.relecture_cle and len(prefixes) == 1:
            p = prefixes.pop()
            cle = str(calculer_cle(p))
            chiffres = self.lire_cle(decoupe, vertical)
            journal.append({"methode": "cle encadree relue", "texte_brut": "".join(sorted(chiffres)),
                            "numero": p + (cle if chiffres == {cle} else "?"),
                            "valide": chiffres == {cle}})
            if chiffres == {cle}:
                return {"numero": p + cle, "valide": True, "methode": "cle encadree relue", "essais": journal}

        # aucune lecture valide : on propose la meilleure pour l'agent
        for e in journal:
            if FORMAT.match(e["numero"] or ""):
                return {"numero": e["numero"], "valide": False, "methode": e["methode"], "essais": journal}
        premier = journal[0]
        return {"numero": premier["numero"], "valide": False, "methode": premier["methode"], "essais": journal}

    def lire_cle(self, decoupe, vertical):
        """
        Lit uniquement le dernier chiffre (la clé), qui est dans un petit cadre :
        à droite pour un numéro horizontal, en bas pour un numéro vertical.
        On essaie plusieurs largeurs de zone, avec et sans le cadre.
        Renvoie l'ensemble des chiffres lus (on n'accepte que s'il n'y en a qu'un).
        """
        h, w = decoupe.shape[:2]
        chiffres = set()
        for f in (0.12, 0.18, 0.25):
            zone = decoupe[int(h * (1 - f)):, :] if vertical else decoupe[:, int(w * (1 - f)):]
            if min(zone.shape[:2]) < 4:
                continue
            for im in (zone, effacer_cadre(zone)):
                res = self.reader.readtext(agrandir(im, 64), allowlist="0123456789", detail=0)
                s = "".join(res)
                if s:
                    chiffres.add(s[-1])
        return chiffres

    def lire_iso_type(self, decoupe):
        """Lit le code taille/type (ex : 22G1). Bonus : pas de clé, on vérifie juste le format."""
        img = agrandir(decoupe)
        for im in [img, cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)]:
            s = re.sub(r"[^A-Z0-9]", "", self._lire_texte(im).upper())
            for i in range(0, max(0, len(s) - 3)):
                code = s[i:i + 4]
                # confusions fréquentes : O->0 aux positions de chiffres
                code = (code[0].replace("O", "0") + code[1].replace("O", "0")
                        + code[2].replace("0", "G").replace("6", "G") + code[3].replace("O", "0").replace("I", "1"))
                if FORMAT_ISO_TYPE.match(code):
                    return code
        return ""


# ---------------------------------------------------------------------
# Signification d'un code taille/type (bonus pour l'affichage)
# ---------------------------------------------------------------------
LONGUEURS = {"2": "20 pieds", "4": "40 pieds", "L": "45 pieds"}
HAUTEURS = {"0": "8 pieds", "2": "8'6\" (standard)", "5": "9'6\" (high cube)"}
TYPES = {"G": "standard (marchandises générales)", "R": "frigorifique", "U": "toit ouvert",
         "P": "plateau / flat rack", "T": "citerne", "B": "vrac"}


def decrire_iso_type(code):
    if len(code) != 4:
        return ""
    return ", ".join(filter(None, [LONGUEURS.get(code[0]), HAUTEURS.get(code[1]), TYPES.get(code[2])]))