@echo off
REM Fabrique l'APK sur ce PC (il faut Flutter + le SDK Android, voir LISEZMOI.txt)
cd /d "%~dp0"
call flutter create --platforms=android --org com.projetiso6346 --project-name lecteur_conteneurs .
python outils\reglages_android.py
call flutter pub get
call dart run flutter_launcher_icons
call flutter build apk --release
echo.
echo APK : build\app\outputs\flutter-apk\app-release.apk
pause
