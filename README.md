# Lecture des numéros de conteneurs ISO 6346, avec contrôle de la clé

Projet du module **IA sectorielle**, M2 IA et modélisation de données.

Un système qui lit automatiquement le numéro d'un conteneur sur une photo de caméra de gate, vérifie qu'il est juste grâce à la **clé de contrôle ISO 6346**, puis l'enregistre ou le transmet à un agent.

```
Photo du gate
   │
   ▼
1. TROUVER le numéro          YOLO11s fine-tuné (container-number, iso-type)
   ▼
2. LIRE le numéro             EasyOCR + notre CRNN (entraîné sur synthétique + réel)
   ▼
3. VÉRIFIER                   clé ISO 6346 + règles de prudence + codes propriétaires connus
   ▼
✅ clé valide  → enregistré automatiquement
⚠️ sinon       → vérification par l'agent
```

## Résultats

Système complet, sur **321 photos de test** jamais vues (avec un numéro lisible) :

| Mesure | Résultat |
|---|---|
| Conteneurs validés automatiquement | **62,9 %** |
| Envoyés à l'agent | 35,5 % |
| Aucun numéro détecté | 0,9 % |
| Faux acceptés | **2** (0,6 %) |
| **Fiabilité des numéros validés** | **99,0 %** |
| Temps par photo (PC portable, sans GPU) | 2,1 s |

Lecture seule, sur 337 découpes de test :

| Lecteur | Lus et validés | Verticaux validés | Fiabilité |
|---|---|---|---|
| EasyOCR seul | 19,9 % | 4,9 % | 95,7 % |
| EasyOCR + CRNN (synthétique seul) | 24,3 % | 7,0 % | 93,2 % |
| **EasyOCR + CRNN (synthétique + réel)** | **65,9 %** | **55,7 %** | **97,4 %** |

Détection (YOLO11s, jeu de test) : précision 0,923, rappel 0,939, mAP50 0,944 pour la classe `container-number`.

Les deux faux acceptés restants sont des doubles substitutions qui se compensent dans le calcul modulo 11 : une limite mathématique de la clé.

## Structure du dépôt

```
projet-iso6346/
├── src/
│   ├── iso6346.py               # clé de contrôle : calcul, vérification, correction par position
│   ├── inspecter_dataset.py     # statistiques et planche d'exemples d'un dataset YOLO
│   ├── fusionner_datasets.py    # fusion, renumérotation des classes, suppression des doublons
│   ├── entrainer_yolo.py        # entraînement YOLO sur GPU local (reprise automatique)
│   ├── evaluer_detection.py     # évaluation du détecteur + analyse des numéros ratés
│   ├── decouper_numeros.py      # découpe des numéros (données de l'OCR)
│   ├── ocr_lecture.py           # lecteur : EasyOCR + CRNN + règles de la clé
│   ├── ocr_crnn.py              # notre modèle de lecture (CNN + LSTM + CTC)
│   ├── generer_synthetique.py   # 20 000 numéros synthétiques valides
│   ├── auto_annoter.py          # étiquetage automatique des découpes grâce à la clé
│   ├── propager_annotations.py  # propagation des étiquettes entre caméras d'un même passage
│   ├── entrainer_ocr.py         # entraînement du CRNN (synthétique + réel)
│   ├── evaluer_ocr.py           # évaluation de la lecture sur les découpes de test
│   ├── pipeline.py              # le système complet : photo -> décision
│   └── evaluer_systeme.py       # évaluation finale de bout en bout sur les photos de test
├── app/
│   ├── demo.py                  # démo web (Gradio)
│   └── annoter.py               # outil d'annotation du texte des découpes
├── tests/test_iso6346.py        # tests du module ISO 6346
├── annotations/
│   ├── verite_test.csv          # texte des 359 découpes de test, annoté à la main
│   └── etiquettes_train.csv     # 605 étiquettes réelles (automatiques)
└── rapport/                     # figures et résultats (CSV)
```

Les données (`data/`) et les modèles (`models/`) ne sont pas sur GitHub, car ils sont trop lourds.

## Installation

Python 3.10 ou plus.

```bash
git clone https://github.com/Alidjamad/projet-iso6346.git
cd projet-iso6346
python -m venv .venv
# Windows : .venv\Scripts\activate      Linux / Mac : source .venv/bin/activate
pip install -r requirements.txt
pip install ultralytics easyocr gradio pyyaml
```

Pour entraîner sur GPU, installez d'abord PyTorch avec CUDA (voir pytorch.org).

### Modèles

Placez les deux modèles entraînés dans `models/` (à demander à l'équipe, ou à réentraîner) :

| Fichier | Rôle |
|---|---|
| `models/best.pt` | Détecteur YOLO11s |
| `models/ocr_crnn.pt` | CRNN de lecture |

## Utilisation

### Démo

```bash
python app/demo.py --crnn --sans-rotation --codes
```

Ouvrir http://127.0.0.1:7860, déposer une photo, cliquer sur **Analyser**. La page affiche le numéro, le verdict, le calcul de la clé, le code taille/type et le détail de chaque lecture.

### Une photo en ligne de commande

```bash
python src/pipeline.py chemin/vers/photo.jpg
```

### Tests du module ISO 6346

```bash
python -m pytest -q tests
```

### Évaluations

```bash
python src/evaluer_detection.py --modele models/best.pt --data data/detection/data.yaml
python src/evaluer_ocr.py --crnn models/ocr_crnn.pt --sans-rotation --codes annotations/etiquettes_train.csv
python src/evaluer_systeme.py --crnn --sans-rotation --codes --nom final
```

## Reproduire le projet

1. Télécharger les datasets Roboflow (format YOLO) dans `data/`, puis :
   `python src/fusionner_datasets.py data/ocr data/ocr_shipping --sortie data/detection`
2. Entraîner le détecteur : `python src/entrainer_yolo.py --modele yolo11s.pt`
3. Découper les numéros : `python src/decouper_numeros.py`
4. Générer le synthétique : `python src/generer_synthetique.py --n 20000`
5. Étiqueter le réel : `python src/auto_annoter.py`, puis `python src/propager_annotations.py`
6. Entraîner le CRNN : `python src/entrainer_ocr.py --reel annotations/etiquettes_train.csv --epochs 25`

## Méthode, en bref

- **Détection** : YOLO11s pré-entraîné sur COCO, fine-tuné sur environ 6 500 photos de conteneurs annotées (classes `container-number` et `iso-type`).
- **Lecture** : CRNN entraîné depuis zéro, d'abord sur 20 000 images synthétiques (clé encadrée, verticaux, deux lignes), puis sur 605 découpes réelles étiquetées automatiquement grâce à la clé et à la propagation entre caméras.
- **Règles de prudence** : validation seulement avec exactement 11 caractères ; retrait contrôlé des traits parasites du cadre de la clé ; refus en cas de désaccord entre lecteurs ; code propriétaire obligatoirement connu.

## Limites et perspectives

- La liste des codes propriétaires (129 codes) bloque des codes réels absents ; le registre officiel du BIC lèverait cette limite.
- Plus de données réelles amélioreraient encore le CRNN.
- Fusionner les lectures des différentes caméras d'un même passage.
- Exécution sur GPU pour le temps réel.

## Crédits

- Datasets : Roboflow Universe, « Container OCR » et « Container Shipping Number » (CC BY 4.0).
- Détection : Ultralytics YOLO11 (licence AGPL-3.0).
- OCR de référence : EasyOCR (licence Apache 2.0).
- Norme : ISO 6346, codes propriétaires gérés par le BIC.

Auteurs : *Ali Djama Hamad* *Loukman Youssouf Miad* *Samira Abdoulrahman Abdoulwasse*