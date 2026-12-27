# Lecture des numéros de conteneurs ISO 6346, avec contrôle de la clé

Projet du module **IA sectorielle**, Master 2 IA et modélisation de données.

**Auteurs :** Ali Djama Hamad · Loukman Youssouf Miad · Samira Abdoulwasse Abdoulrahman

Un système qui lit automatiquement le numéro d'un conteneur sur une photo de caméra de gate, vérifie qu'il est juste grâce à la **clé de contrôle ISO 6346**, puis l'enregistre ou le transmet à un agent. Il s'utilise depuis une **démo web** ou depuis une **application Android**.

```
Photo (caméra du gate ou téléphone)
   │
   ▼
1. TROUVER le numéro     YOLO11m affiné (classes container-number et iso-type)
   ▼
2. LIRE le numéro        EasyOCR + notre CRNN (entraîné sur synthétique + réel)
   ▼
3. VÉRIFIER              clé ISO 6346 + règles de prudence + codes propriétaires connus
   ▼
✅ clé valide et lecteurs d'accord  → enregistré automatiquement
⚠️ sinon                            → vérification par l'agent
```

## Livrables

| Livrable | Où |
|---|---|
| Rapport (PDF) | [`livrables/Rapport_ISO6346.pdf`](livrables/Rapport_ISO6346.pdf) |
| Code du système | [`src/`](src) |
| Démo web (Gradio) | [`app/demo.py`](app/demo.py) |
| Application Android (Flutter) + serveur | [`mobile/`](mobile) et [`src/serveur.py`](src/serveur.py) |
| Annotations (vérité du test, étiquettes automatiques) | [`annotations/`](annotations) |
| Résultats chiffrés (CSV, courbes) | [`rapport/resultats/`](rapport/resultats) |
| Modèles entraînés (`best.pt`, `ocr_crnn.pt`) | page **Releases** du dépôt |

## Résultats

### Détection (jeu de test : 362 photos)

| Classe `container-number` | YOLO11s (23 époques) | **YOLO11m** (50 époques, version finale) |
|---|---|---|
| Précision | 0,923 | 0,930 |
| Rappel | 0,939 | **0,947** |
| mAP50 | 0,944 | **0,961** |
| mAP50-95 | 0,666 | **0,737** |
| Rappel du code taille/type | 0,727 | **0,825** |

### Lecture (337 découpes de test annotées à la main)

| Modèle de lecture | Données d'entraînement | Lecture exacte |
|---|---|---|
| EasyOCR | aucun entraînement (générique) | 22,6 % |
| CRNN | 20 000 images synthétiques seules | 9,8 % |
| CRNN | synthétique + 605 vraies découpes | 62,0 % |
| **CRNN (démo)** | synthétique + **1 476** vraies découpes | **68,2 %** |

Les vraies découpes ont été étiquetées **sans saisie manuelle** : on garde les lectures d'EasyOCR qui font 11 caractères avec une clé valide, puis on propage l'étiquette aux autres caméras du même passage.

### Système complet (321 photos de test avec un numéro lisible)

| | YOLO11m + CRNN (605) — rapport | **YOLO11m + CRNN (1 476) — démo** |
|---|---|---|
| Validés automatiquement | 62,0 % | **67,0 %** |
| Erreurs de lecture acceptées | 0 | 2 |
| Mauvais conteneur (un 2e conteneur au fond de la photo) | 1 | 1 |
| Numéros validés justes | **99,5 %** | 98,6 % |
| Temps par photo (PC portable sans GPU) | 2,4 s | ~3 s |

Les erreurs restantes sont des cas que la clé ne peut pas voir : deux erreurs qui se compensent modulo 11, ou un numéro dont le reste vaut 10 (la clé s'écrit alors 0, comme pour un reste de 0).

## Structure du dépôt

```
projet-iso6346/
├── src/
│   ├── iso6346.py               # clé de contrôle : calcul, vérification, correction par position
│   ├── inspecter_dataset.py     # statistiques et planche d'exemples d'un dataset YOLO
│   ├── fusionner_datasets.py    # fusion, renumérotation des classes, suppression des doublons
│   ├── entrainer_yolo.py        # entraînement YOLO (reprise automatique)
│   ├── evaluer_detection.py     # évaluation du détecteur + analyse des numéros ratés
│   ├── decouper_numeros.py      # découpe des numéros (données de la lecture)
│   ├── generer_synthetique.py   # 20 000 numéros synthétiques valides
│   ├── auto_annoter.py          # étiquetage automatique des découpes grâce à la clé (--gpu)
│   ├── propager_annotations.py  # propagation des étiquettes entre caméras d'un même passage
│   ├── ocr_crnn.py              # notre modèle de lecture (CNN + LSTM + CTC)
│   ├── entrainer_ocr.py         # entraînement du CRNN (synthétique + réel)
│   ├── ocr_lecture.py           # lecture combinée EasyOCR + CRNN + règles de prudence
│   ├── pipeline.py              # le système complet : photo -> décision
│   ├── evaluer_ocr.py           # évaluation de la lecture seule
│   ├── evaluer_systeme.py       # évaluation de bout en bout sur les photos de test
│   └── serveur.py               # serveur FastAPI pour l'application Android
├── app/
│   ├── demo.py                  # démo web (Gradio)
│   └── annoter.py               # outil d'annotation du texte des découpes
├── mobile/                      # application Android (Flutter) — voir mobile/README.md
├── tests/test_iso6346.py        # tests du module ISO 6346
├── annotations/
│   ├── verite_test.csv          # texte des 359 découpes de test, annoté à la main
│   ├── etiquettes_train.csv     # 1 331 étiquettes réelles automatiques (train)
│   ├── etiquettes_valid.csv     # 145 étiquettes réelles automatiques (validation)
│   └── auto_train.csv, auto_valid.csv   # journal de l'étiquetage automatique
├── rapport/resultats/           # métriques, courbes et résultats détaillés (CSV)
└── livrables/                   # rapport PDF
```

Les données (`data/`) et les modèles (`models/`) ne sont pas dans le dépôt car ils sont trop lourds. Les modèles sont sur la page **Releases**.

## Installation

Python 3.10 ou plus.

```bash
git clone https://github.com/Alidjamad/projet-iso6346.git
cd projet-iso6346
python -m venv .venv
# Windows : .venv\Scripts\activate      Linux / Mac : source .venv/bin/activate
pip install -r requirements.txt
```

Pour entraîner sur GPU, installer d'abord PyTorch avec CUDA (voir pytorch.org).

Télécharger les deux modèles depuis **Releases** et les placer dans `models/` :

| Fichier | Rôle |
|---|---|
| `models/best.pt` | détecteur YOLO11m |
| `models/ocr_crnn.pt` | CRNN de lecture (1 476 vraies découpes) |

## Utilisation

### Démo web

```bash
python app/demo.py --crnn --sans-rotation --codes
```

Ouvrir http://127.0.0.1:7860, déposer une photo et cliquer sur **Analyser**. La page affiche le numéro, le verdict, le calcul de la clé, le code taille/type et ce que chaque lecteur a lu.

### Application Android

```bash
python src/serveur.py
```

Le serveur affiche son adresse (par exemple `http://192.168.1.20:8000`). Le téléphone doit être sur le même réseau. Dans l'application : Réglages → adresse → Tester → Enregistrer. L'APK se fabrique avec GitHub Actions (voir `mobile/README.md`).

### Une photo en ligne de commande

```bash
python src/pipeline.py chemin/vers/photo.jpg
```

### Tests et évaluations

```bash
python -m pytest -q tests
python src/evaluer_detection.py --modele models/best.pt --data data/detection/data.yaml
python src/evaluer_ocr.py --crnn models/ocr_crnn.pt --sans-rotation --codes annotations/etiquettes_train.csv
python src/evaluer_systeme.py --crnn --sans-rotation --codes
```

## Reproduire le projet

Datasets (Roboflow Universe, format YOLOv8, licence CC BY 4.0) :
- Container OCR : https://universe.roboflow.com/aditya017/container-ocr-byxl7 → dans data/ocr
- Container Shipping Number : https://universe.roboflow.com/dany-ardyansyah/container-shipping-number → dans data/ocr_shipping

1. Télécharger les datasets Roboflow (format YOLO) dans `data/`, puis :
   `python src/fusionner_datasets.py data/ocr data/ocr_shipping --sortie data/detection`
2. Entraîner le détecteur : `python src/entrainer_yolo.py --modele yolo11m.pt`
3. Découper les numéros : `python src/decouper_numeros.py`
4. Générer le synthétique : `python src/generer_synthetique.py --n 20000`
5. Étiqueter le réel : `python src/auto_annoter.py --gpu`, puis `python src/propager_annotations.py`
6. Entraîner le CRNN :
   `python src/entrainer_ocr.py --reel annotations/etiquettes_train.csv annotations/etiquettes_valid.csv --epochs 25`

## Méthode, en bref

- **Détection** : YOLO pré-entraîné sur COCO, affiné sur environ 6 500 photos de conteneurs annotées (classes `container-number` et `iso-type`).
- **Lecture** : CRNN entraîné depuis zéro sur 20 000 images synthétiques (clé encadrée, verticaux, deux lignes), puis sur de vraies découpes étiquetées automatiquement grâce à la clé et aux autres caméras du même passage. EasyOCR sert de deuxième lecteur.
- **Règles de prudence** : exactement 11 caractères ; retrait contrôlé du cadre de la clé lu comme un caractère en trop ; refus si les lecteurs ne sont pas d'accord ; code propriétaire obligatoirement connu. Chaque règle a été gardée ou retirée selon sa mesure sur le jeu de test.

## Limites et perspectives

- Quand plusieurs conteneurs sont visibles, le système peut lire celui du fond : garder le plus grand rectangle, ou fusionner les caméras d'un même passage.
- La liste de 129 codes propriétaires bloque des codes réels absents : le registre officiel du BIC lèverait cette limite.
- Plus de vraies découpes amélioreraient encore la lecture (62 % → 68 % en passant de 605 à 1 476).
- Un GPU permettrait le temps réel.

## Crédits

- Datasets : Roboflow Universe, « Container OCR » et « Container Shipping Number » (CC BY 4.0).
- Détection : Ultralytics YOLO11 (licence AGPL-3.0).
- Lecteur de référence : EasyOCR (licence Apache 2.0).
- Norme : ISO 6346, codes propriétaires gérés par le BIC.
