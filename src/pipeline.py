"""
Le système complet : photo -> TROUVER (YOLO) -> LIRE (OCR) -> VÉRIFIER (clé ISO 6346).

Utilisation en ligne de commande :
    python src/pipeline.py chemin/vers/photo.jpg
Le résultat s'affiche, et l'image annotée est enregistrée à côté (suffixe _resultat).
"""

import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iso6346 import formater  # noqa: E402
from ocr_lecture import LecteurOCR, decrire_iso_type  # noqa: E402

VERT, ORANGE, BLEU = (60, 180, 75), (0, 140, 255), (230, 120, 30)


def decouper(img, box, marge=0.08):
    """Découpe le rectangle (x1, y1, x2, y2) avec une petite marge autour."""
    H, W = img.shape[:2]
    x1, y1, x2, y2 = box
    mw, mh = (x2 - x1) * marge, (y2 - y1) * marge
    x1, y1 = max(0, int(x1 - mw)), max(0, int(y1 - mh))
    x2, y2 = min(W, int(x2 + mw)), min(H, int(y2 + mh))
    return img[y1:y2, x1:x2]


class SystemeISO6346:
    def __init__(self, modele="models/best.pt", conf=0.25, crnn=None, rotations=True, codes=None):
        import torch
        from ultralytics import YOLO
        self.gpu = torch.cuda.is_available()
        self.detecteur = YOLO(modele)
        self.conf = conf
        self.lecteur = LecteurOCR(gpu=self.gpu, crnn=crnn, rotations=rotations, codes=codes)

    def _detecter(self, img):
        """Étape TROUVER : YOLO renvoie coordonnées, classe et score de confiance."""
        res = self.detecteur.predict(img, conf=self.conf, verbose=False,
                                     device=0 if self.gpu else "cpu")[0]
        return [{"classe": res.names[int(b.cls)], "conf": float(b.conf),
                 "box": tuple(map(float, b.xyxy[0]))} for b in res.boxes]

    def analyser(self, img):
        """Analyse une photo (image BGR d'OpenCV). Renvoie un dictionnaire de résultats."""
        t0 = time.time()
        detections = self._detecter(img)

        # Étapes LIRE + VÉRIFIER pour chaque numéro détecté (le plus sûr d'abord)
        numeros = sorted([d for d in detections if d["classe"] == "container-number"],
                         key=lambda d: -d["conf"])
        for d in numeros:
            d["lecture"] = self.lecteur.lire_numero(decouper(img, d["box"]))

        valides = [d for d in numeros if d["lecture"]["valide"]]
        if valides:
            choisi, statut = valides[0], "VALIDE"
        elif numeros:
            choisi, statut = numeros[0], "A VERIFIER"
        else:
            choisi, statut = None, "AUCUN NUMERO DETECTE"

        # Bonus : le code taille/type
        iso = sorted([d for d in detections if d["classe"] == "iso-type"], key=lambda d: -d["conf"])
        iso_type = self.lecteur.lire_iso_type(decouper(img, iso[0]["box"])) if iso else ""

        # Image annotée pour l'affichage
        annotee = img.copy()
        epaisseur = max(2, img.shape[1] // 400)
        for d in detections:
            x1, y1, x2, y2 = map(int, d["box"])
            if d["classe"] == "container-number":
                couleur = VERT if d.get("lecture", {}).get("valide") else ORANGE
                texte = d["lecture"]["numero"] or "?"
            else:
                couleur, texte = BLEU, iso_type or d["classe"]
            cv2.rectangle(annotee, (x1, y1), (x2, y2), couleur, epaisseur)
            echelle = max(0.6, img.shape[1] / 1500)
            cv2.putText(annotee, texte, (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX,
                        echelle, couleur, epaisseur)

        return {
            "statut": statut,
            "numero": choisi["lecture"]["numero"] if choisi else "",
            "valide": statut == "VALIDE",
            "confiance_detection": choisi["conf"] if choisi else None,
            "methode_lecture": choisi["lecture"]["methode"] if choisi else "",
            "iso_type": iso_type,
            "iso_type_description": decrire_iso_type(iso_type),
            "nb_detections": len(detections),
            "detections": detections,
            "image_annotee": annotee,
            "temps_ms": round(1000 * (time.time() - t0)),
        }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage : python src/pipeline.py chemin/vers/photo.jpg")
        sys.exit(1)
    chemin = Path(sys.argv[1])
    systeme = SystemeISO6346()
    r = systeme.analyser(cv2.imread(str(chemin)))
    print(f"\nStatut   : {r['statut']}")
    if r["numero"]:
        print(f"Numéro   : {formater(r['numero'])}  (lu par : {r['methode_lecture']})")
    if r["iso_type"]:
        print(f"Code type: {r['iso_type']} -> {r['iso_type_description']}")
    print(f"Temps    : {r['temps_ms']} ms")
    dossier = Path("rapport/resultats/pipeline")   # jamais dans data/ : on ne pollue pas le dataset
    dossier.mkdir(parents=True, exist_ok=True)
    sortie = dossier / (chemin.stem + "_resultat.jpg")
    cv2.imwrite(str(sortie), r["image_annotee"])
    print(f"Image annotée : {sortie}")