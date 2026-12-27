"""Réglages Android ajoutés après « flutter create » : internet, caméra, http local, nom de l'app."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "android/app/src/main/AndroidManifest.xml"
s = p.read_text(encoding="utf-8")
for perm in ["android.permission.INTERNET", "android.permission.CAMERA"]:
    if perm not in s:
        s = s.replace("<application", f'<uses-permission android:name="{perm}"/>\n    <application', 1)
if "usesCleartextTraffic" not in s:
    s = s.replace("<application", '<application android:usesCleartextTraffic="true"', 1)
s = s.replace('android:label="lecteur_conteneurs"', 'android:label="Lecteur Conteneurs"')
p.write_text(s, encoding="utf-8")
print("AndroidManifest.xml mis à jour")
