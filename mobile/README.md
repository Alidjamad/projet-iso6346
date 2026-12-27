# Application Android « Lecteur de Conteneurs »

Application Flutter qui photographie un conteneur, envoie la photo au serveur
(`src/serveur.py`) et affiche le verdict : numéro validé, à vérifier par l'agent,
ou aucun numéro trouvé.

| Fichier | Rôle |
|---|---|
| `lib/main.dart` | l'app et la barre du bas (Scanner, Statistiques, Historique, À propos) |
| `lib/scanner.dart` | écran Scanner : caméra, cadre de visée, carte de résultat |
| `lib/pages.dart` | Statistiques, Historique, À propos, Réglages, Détail, Saisie agent |
| `lib/donnees.dart` | communication avec le serveur et historique enregistré dans le téléphone |
| `lib/style.dart` | couleurs, en-tête, cartes |
| `lib/iso6346.dart` | calcul de la clé dans le téléphone (saisie de l'agent) |
| `outils/reglages_android.py` | permissions internet et caméra, nom de l'app |

## Fabriquer l'APK

- **Avec GitHub** : à chaque envoi dans `mobile/`, l'onglet **Actions** construit l'APK
  (workflow `.github/workflows/apk.yml`), à télécharger dans **Artifacts**.
- **Sur un PC avec Flutter et le SDK Android** : lancer `construire_apk.bat`.

## Utilisation

1. Sur le PC : `python src/serveur.py` (note l'adresse affichée, par exemple `192.168.1.20:8000`).
2. Le téléphone et le PC doivent être sur le même réseau (le plus sûr : partage de connexion du téléphone).
3. Dans l'app : Réglages → adresse du serveur → Tester → Enregistrer.
