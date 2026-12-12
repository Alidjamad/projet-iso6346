"""
Étape 4.3 : outil pour écrire le VRAI texte de chaque découpe (la "vérité").

Lancement (depuis la racine du projet) :
    python app/annoter.py                 # les découpes de test
    python app/annoter.py --split valid   # une autre partie

Puis ouvrir http://127.0.0.1:7861 dans le navigateur.

- Tapez le numéro vu sur l'image (espaces acceptés), puis Entrée.
- La clé ISO 6346 vérifie votre saisie : si elle est invalide, relisez l'image.
  Si vous êtes sûr de vous (numéro réellement mal peint), validez une 2e fois.
- "Illisible" : numéro coupé, caché, flou... impossible à lire même pour un humain.
- Tout est enregistré après chaque image dans annotations/verite_<split>.csv
  (on peut fermer et reprendre plus tard : l'outil repart où vous en étiez).
"""

import argparse
import csv
import sys
from pathlib import Path

import cv2
import gradio as gr

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))
from iso6346 import FORMAT, est_valide, formater, nettoyer  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--split", default="test")
parser.add_argument("--crops", default=str(RACINE / "data" / "ocr_crops"))
args = parser.parse_args()

DOSSIER = Path(args.crops)
SORTIE = RACINE / "annotations" / f"verite_{args.split}.csv"
SORTIE.parent.mkdir(exist_ok=True)

with open(DOSSIER / "index.csv", encoding="utf-8") as f:
    DECOUPES = [l for l in csv.DictReader(f) if l["split"] == args.split]

VERITE = {}
if SORTIE.exists():
    with open(SORTIE, encoding="utf-8") as f:
        VERITE = {l["fichier"]: l for l in csv.DictReader(f)}


def sauvegarder():
    with open(SORTIE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["fichier", "texte", "statut"])
        w.writeheader()
        for d in DECOUPES:  # même ordre que l'index
            if d["fichier"] in VERITE:
                w.writerow(VERITE[d["fichier"]])


def premier_non_fait():
    for i, d in enumerate(DECOUPES):
        if d["fichier"] not in VERITE:
            return i
    return len(DECOUPES) - 1


def afficher(i):
    d = DECOUPES[i]
    img = cv2.imread(str(DOSSIER / d["fichier"]))
    h, w = img.shape[:2]
    f = 360 / max(h, w)
    img = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    deja = VERITE.get(d["fichier"])
    fait = sum(1 for x in DECOUPES if x["fichier"] in VERITE)
    info = (f"**Découpe {i + 1} / {len(DECOUPES)}** · {d['orientation']} · "
            f"déjà annotées : {fait}/{len(DECOUPES)}")
    if deja:
        info += f"\n\nDéjà saisi : `{deja['texte']}` ({deja['statut']})"
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB), info, (deja["texte"] if deja else "")


def enregistrer(i, texte, statut):
    VERITE[DECOUPES[i]["fichier"]] = {"fichier": DECOUPES[i]["fichier"], "texte": texte, "statut": statut}
    sauvegarder()


def valider(i, saisie, a_confirmer):
    texte = nettoyer(saisie or "")
    if not FORMAT.match(texte):
        return (i, a_confirmer, *afficher(i)[:2], saisie,
                f"❌ Format incorrect : `{texte}` ({len(texte)} caractères). "
                "Attendu : 4 lettres (U, J ou Z en 4e) + 7 chiffres.")
    if not est_valide(texte) and a_confirmer != texte:
        return (i, texte, *afficher(i)[:2], saisie,
                f"⚠️ Clé invalide pour `{formater(texte)}`. Relisez l'image. "
                "Si vous êtes sûr, appuyez de nouveau sur Entrée pour confirmer.")
    statut = "valide" if est_valide(texte) else "cle_invalide_confirmee"
    enregistrer(i, texte, statut)
    suivant = min(i + 1, len(DECOUPES) - 1)
    img, info, deja = afficher(suivant)
    return suivant, "", img, info, deja, f"✅ Enregistré : `{formater(texte)}` ({statut})"


def illisible(i):
    enregistrer(i, "", "illisible")
    suivant = min(i + 1, len(DECOUPES) - 1)
    img, info, deja = afficher(suivant)
    return suivant, "", img, info, deja, "Marqué illisible."


def aller(i, pas):
    i = max(0, min(len(DECOUPES) - 1, i + pas))
    img, info, deja = afficher(i)
    return i, "", img, info, deja, ""


with gr.Blocks(title=f"Annotation du texte ({args.split})") as appli:
    gr.Markdown(f"# Annotation du texte des numéros ({args.split})\n"
                "Tapez le numéro exactement comme sur l'image, puis **Entrée**.")
    etat_i = gr.State(premier_non_fait())
    etat_confirm = gr.State("")
    image = gr.Image(label="Découpe", height=380)
    info = gr.Markdown()
    saisie = gr.Textbox(label="Numéro (ex : CSQU 305438 3)", autofocus=True)
    message = gr.Markdown()
    with gr.Row():
        b_prec = gr.Button("◀ Précédent")
        b_illisible = gr.Button("Illisible")
        b_suiv = gr.Button("Suivant ▶")

    sorties = [etat_i, etat_confirm, image, info, saisie, message]
    saisie.submit(valider, [etat_i, saisie, etat_confirm], sorties)
    b_illisible.click(illisible, etat_i, [etat_i, etat_confirm, image, info, saisie, message])
    b_prec.click(lambda i: aller(i, -1), etat_i, sorties)
    b_suiv.click(lambda i: aller(i, 1), etat_i, sorties)
    appli.load(lambda i: aller(i, 0), etat_i, sorties)

if __name__ == "__main__":
    print(f"{len(DECOUPES)} découpes '{args.split}' · résultats dans {SORTIE}")
    appli.launch(server_port=7861)
