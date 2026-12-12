"""
Démo : déposer une photo de conteneur et voir le système travailler.

Lancement (depuis la racine du projet) :
    python app/demo.py
Puis ouvrir dans le navigateur l'adresse affichée (http://127.0.0.1:7860).
"""

import sys
from pathlib import Path

import cv2
import gradio as gr

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))
from iso6346 import detail_calcul, formater  # noqa: E402
from pipeline import SystemeISO6346  # noqa: E402

# Options :  python app/demo.py --crnn            (ajoute notre CRNN au lecteur)
#            python app/demo.py --crnn --sans-rotation --codes   (configuration finale)
_CRNN = RACINE / "models" / "ocr_crnn.pt"
_CODES = RACINE / "annotations" / "etiquettes_train.csv"
_avec_codes = "--codes" in sys.argv and _CODES.exists()
_avec_crnn = "--crnn" in sys.argv and _CRNN.exists()
_rotations = "--sans-rotation" not in sys.argv
systeme = SystemeISO6346(modele=str(RACINE / "models" / "best.pt"),
                         crnn=str(_CRNN) if _avec_crnn else None, rotations=_rotations,
                         codes=str(_CODES) if _avec_codes else None)
print(f"Lecteur : EasyOCR{' + CRNN' if _avec_crnn else ''}{'' if _rotations else ', sans rotation'}"
      f"{', codes propriétaires connus' if _avec_codes else ''}")


def tableau_calcul(numero):
    """Le détail du calcul de la clé, comme on l'a fait à la main."""
    lignes = detail_calcul(numero[:10])
    somme = sum(l["produit"] for l in lignes)
    cle = somme % 11 % 10
    md = "| Position | " + " | ".join(str(l["position"]) for l in lignes) + " |\n"
    md += "|---|" + "---|" * len(lignes) + "\n"
    md += "| Caractère | " + " | ".join(l["caractere"] for l in lignes) + " |\n"
    md += "| Valeur | " + " | ".join(str(l["valeur"]) for l in lignes) + " |\n"
    md += "| Poids | " + " | ".join(str(l["poids"]) for l in lignes) + " |\n"
    md += "| Produit | " + " | ".join(str(l["produit"]) for l in lignes) + " |\n"
    md += (f"\nSomme = **{somme}** → {somme} mod 11 = **{somme % 11}**"
           f"{' → 10 devient 0' if somme % 11 == 10 else ''} → clé calculée **{cle}**, "
           f"clé lue **{numero[10] if len(numero) > 10 else '?'}**")
    return md


def analyser(image_rgb):
    if image_rgb is None:
        return None, "Déposez une photo."
    r = systeme.analyser(cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR))
    image = cv2.cvtColor(r["image_annotee"], cv2.COLOR_BGR2RGB)

    if r["statut"] == "VALIDE":
        md = f"## ✅ {formater(r['numero'])}\n**Clé de contrôle valide** : numéro enregistré automatiquement.\n"
    elif r["statut"] == "A VERIFIER":
        md = (f"## ⚠️ {formater(r['numero']) if len(r['numero']) == 11 else (r['numero'] or '?')}\n"
              "**Clé invalide ou lecture incomplète** : vérification par l'agent nécessaire.\n")
    else:
        md = "## ❌ Aucun numéro détecté\nVérification par l'agent nécessaire.\n"

    if r["numero"] and len(r["numero"]) == 11:
        md += "\n### Calcul de la clé ISO 6346\n" + tableau_calcul(r["numero"]) + "\n"
    if r["iso_type"]:
        md += f"\n### Code taille/type\n**{r['iso_type']}** : {r['iso_type_description']}\n"
    md += (f"\n---\nDétections : {r['nb_detections']} · "
           f"confiance détection : {r['confiance_detection']:.2f} · " if r["confiance_detection"] else "\n---\n")
    md += f"lecture : {r['methode_lecture'] or '—'} · temps : {r['temps_ms']} ms"

    # Détail de tous les essais de lecture (pour comprendre les erreurs)
    numeros = [d for d in r["detections"] if "lecture" in d]
    if numeros:
        md += "\n\n### Détail des lectures\n"
        for k, d in enumerate(numeros, 1):
            md += f"\n**Numéro détecté {k}** (confiance {d['conf']:.2f})\n\n"
            md += "| Essai | Texte lu brut | Numéro proposé | Clé valide |\n|---|---|---|---|\n"
            for e in d["lecture"]["essais"]:
                md += (f"| {e['methode']} | `{e['texte_brut'] or '—'}` | `{e['numero'] or '—'}` | "
                       f"{'✅' if e['valide'] else '❌'} |\n")
    return image, md


exemples = sorted((RACINE / "data" / "detection" / "test" / "images").glob("*.jpg"))[:6]

with gr.Blocks(title="Lecture des numéros de conteneurs ISO 6346") as demo:
    gr.Markdown("# Lecture des numéros de conteneurs ISO 6346\n"
                "Photo → **trouver** le numéro (YOLO) → **lire** (OCR) → **vérifier** la clé de contrôle")
    with gr.Row():
        entree = gr.Image(type="numpy", label="Photo du conteneur")
        sortie_image = gr.Image(type="numpy", label="Résultat")
    bouton = gr.Button("Analyser", variant="primary")
    sortie_texte = gr.Markdown()
    bouton.click(analyser, inputs=entree, outputs=[sortie_image, sortie_texte])
    if exemples:
        gr.Examples([[str(p)] for p in exemples], inputs=entree)

if __name__ == "__main__":
    demo.launch()