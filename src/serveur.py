"""
Serveur de l'application mobile.

Le téléphone envoie une photo, le serveur la fait passer dans le système complet
(YOLO -> lecture -> clé ISO 6346) et renvoie le résultat en JSON.

Lancement (depuis le dossier du projet) :
    pip install fastapi "uvicorn[standard]" python-multipart
    python src/serveur.py
    python src/serveur.py --modele models/best_yolo11m.pt --port 8000

Test depuis un navigateur (sur le PC ou le téléphone, même réseau) :
    http://ADRESSE_IP_DU_PC:8000/docs
"""

import argparse
import base64
import io
import socket
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from iso6346 import FORMAT, calculer_cle, detail_calcul, formater  # noqa: E402
from pipeline import SystemeISO6346  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent

from fastapi import FastAPI, File, HTTPException, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

app = FastAPI(title="Lecture des numéros de conteneurs ISO 6346")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
systeme = None  # chargé au démarrage (voir main)
infos = {}


NOMS_LECTEURS = {
    "crnn": "notre modèle CRNN",
    "telle quelle": "EasyOCR",
    "caracteres remis en ligne": "EasyOCR, caractères remis en ligne",
}


def expliquer(r, lecture):
    """Phrase simple qui dit POURQUOI le numéro est validé ou envoyé à l'agent."""
    if r["statut"] == "AUCUN NUMERO DETECTE":
        return "Aucun numéro de conteneur trouvé sur la photo."
    methode = lecture.get("methode", "")
    numero = r["numero"] or ""
    if r["valide"]:
        return f"Clé de contrôle correcte (lu par {NOMS_LECTEURS.get(methode, methode)})."
    if methode == "conflit entre lectures":
        lus = sorted({formater(e["numero"]) for e in lecture.get("essais", []) if e["valide"]})
        return "Les lecteurs ont trouvé deux numéros différents : " + " / ".join(lus) + "."
    if methode.startswith("code proprietaire inconnu"):
        return f"Clé correcte, mais le code propriétaire {numero[:4]} n'est pas dans la liste connue."
    if FORMAT.match(numero):
        return (f"La clé ne correspond pas : clé lue {numero[10]}, "
                f"clé calculée {calculer_cle(numero[:10])}.")
    return "Numéro illisible ou incomplet."


def image_en_base64(img, largeur_max=1024):
    h, w = img.shape[:2]
    if w > largeur_max:
        img = cv2.resize(img, (largeur_max, int(h * largeur_max / w)))
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return base64.b64encode(buf.tobytes()).decode("ascii")


@app.get("/")
def accueil():
    """Pour vérifier que le serveur répond (l'app l'utilise pour tester la connexion)."""
    return {"ok": True, **infos}


@app.post("/analyser")
async def analyser(photo: UploadFile = File(...)):
    contenu = await photo.read()
    # Les photos de téléphone sont souvent enregistrées couchées, avec l'orientation
    # dans les données EXIF : on remet l'image droite avant l'analyse.
    try:
        from PIL import Image, ImageOps
        pil = ImageOps.exif_transpose(Image.open(io.BytesIO(contenu))).convert("RGB")
        img = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    except Exception:
        img = cv2.imdecode(np.frombuffer(contenu, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "Image illisible")

    r = systeme.analyser(img)
    numeros = sorted([d for d in r["detections"] if d["classe"] == "container-number"],
                     key=lambda d: -d["conf"])
    lecture = {}
    if numeros:
        lecture = next((d["lecture"] for d in numeros if d["lecture"]["valide"]), numeros[0]["lecture"])

    numero = r["numero"] or ""
    calcul = None
    if FORMAT.match(numero):
        lignes = detail_calcul(numero[:10])
        somme = sum(l["produit"] for l in lignes)
        calcul = {"lignes": lignes, "somme": somme, "reste": somme % 11,
                  "cle_calculee": calculer_cle(numero[:10]), "cle_lue": int(numero[10])}

    return {
        "statut": r["statut"],
        "valide": r["valide"],
        "numero": formater(numero) if FORMAT.match(numero) else numero,
        "raison": expliquer(r, lecture),
        "iso_type": r["iso_type"],
        "iso_type_description": r["iso_type_description"],
        "calcul_cle": calcul,
        "lectures": [{"methode": e["methode"], "texte": e["texte_brut"], "valide": e["valide"]}
                     for e in lecture.get("essais", [])],
        "temps_ms": r["temps_ms"],
        "image_annotee": image_en_base64(r["image_annotee"]),
    }


def adresse_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    global systeme
    p = argparse.ArgumentParser()
    p.add_argument("--modele", default=str(RACINE / "models" / "best.pt"))
    p.add_argument("--crnn", default=str(RACINE / "models" / "ocr_crnn.pt"))
    p.add_argument("--codes", default=str(RACINE / "annotations" / "etiquettes_train.csv"))
    p.add_argument("--port", type=int, default=8000)
    args = p.parse_args()

    crnn = args.crnn if Path(args.crnn).exists() else None
    codes = args.codes if Path(args.codes).exists() else None
    print("Chargement des modèles...")
    systeme = SystemeISO6346(args.modele, crnn=crnn, rotations=False, codes=codes)
    infos.update({"modele": Path(args.modele).name, "crnn": crnn is not None,
                  "liste_codes": codes is not None, "gpu": systeme.gpu})
    print(f"  YOLO : {Path(args.modele).name} | CRNN : {'oui' if crnn else 'NON'} | "
          f"liste de codes : {'oui' if codes else 'NON'} | GPU : {'oui' if systeme.gpu else 'non'}")

    ip = adresse_ip()
    print("\n" + "=" * 60)
    print(f"  Adresse à taper dans l'app :  http://{ip}:{args.port}")
    print(f"  Test dans un navigateur    :  http://{ip}:{args.port}/docs")
    print("=" * 60 + "\n")

    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=args.port)


if __name__ == "__main__":
    main()
