import 'dart:async';
import 'dart:io';

import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import 'donnees.dart';
import 'iso6346.dart';
import 'pages.dart';
import 'style.dart';

class PageScanner extends StatefulWidget {
  final VoidCallback onVoirHistorique;
  const PageScanner({super.key, required this.onVoirHistorique});

  @override
  State<PageScanner> createState() => _PageScannerState();
}

class _PageScannerState extends State<PageScanner>
    with WidgetsBindingObserver, SingleTickerProviderStateMixin {
  CameraController? camera;
  bool cameraPrete = false;
  String? erreurCamera;
  bool flash = false;
  bool enCours = false;
  bool demarrageCamera = false;
  Map<String, dynamic>? resultat;
  final cleResultat = GlobalKey();
  late final AnimationController ligne = AnimationController(
      vsync: this, duration: const Duration(milliseconds: 1800))
    ..repeat(reverse: true);

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _demarrerCamera();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    ligne.dispose();
    camera?.dispose();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if ((state == AppLifecycleState.inactive || state == AppLifecycleState.paused) &&
        !demarrageCamera) {
      _arreterCamera();
    } else if (state == AppLifecycleState.resumed && camera == null && !demarrageCamera) {
      _demarrerCamera();
    }
  }

  void _arreterCamera() {
    final c = camera;
    if (c == null || !mounted) return;
    setState(() {
      camera = null;
      cameraPrete = false;
      flash = false;
    });
    c.dispose();
  }

  Future<void> _demarrerCamera() async {
    if (demarrageCamera) return;
    demarrageCamera = true;
    try {
      final cameras = await availableCameras();
      if (cameras.isEmpty) {
        setState(() => erreurCamera = 'Aucune caméra trouvée');
        return;
      }
      final arriere = cameras.firstWhere(
          (c) => c.lensDirection == CameraLensDirection.back,
          orElse: () => cameras.first);
      final c = CameraController(arriere, ResolutionPreset.veryHigh,
          enableAudio: false);
      await c.initialize();
      try {
        await c.setFlashMode(FlashMode.off);
      } catch (_) {}
      if (!mounted) {
        c.dispose();
        return;
      }
      setState(() {
        camera = c;
        cameraPrete = true;
        erreurCamera = null;
      });
    } on CameraException catch (e) {
      if (!mounted) return;
      setState(() => erreurCamera = e.code.contains('Denied')
          ? 'Accès à la caméra refusé.\nAutorisez-le dans les paramètres du téléphone.'
          : 'Caméra indisponible (${e.code})');
    } catch (e) {
      if (!mounted) return;
      setState(() => erreurCamera = 'Caméra indisponible');
    } finally {
      demarrageCamera = false;
    }
  }

  Future<void> _basculerFlash() async {
    final c = camera;
    if (c == null || !cameraPrete) return;
    try {
      await c.setFlashMode(flash ? FlashMode.off : FlashMode.torch);
      setState(() => flash = !flash);
    } catch (_) {}
  }

  Future<void> _capturer() async {
    final c = camera;
    if (c != null && cameraPrete && !c.value.isTakingPicture) {
      try {
        final photo = await c.takePicture();
        await _analyser(photo.path);
        return;
      } catch (_) {
        // on passe à l'appareil photo du système
      }
    }
    await _choisir(ImageSource.camera);
  }

  Future<void> _choisir(ImageSource source) async {
    final photo = await ImagePicker()
        .pickImage(source: source, maxWidth: 1920, imageQuality: 90);
    if (photo == null) return;
    await _analyser(photo.path);
  }

  Future<void> _analyser(String chemin) async {
    if (donnees.adresse.isEmpty) {
      _ouvrirReglages();
      return;
    }
    setState(() => enCours = true);
    try {
      final r = await Serveur.analyser(donnees.adresse, chemin);
      await donnees.ajouter(
        numero: '${r['numero'] ?? ''}',
        statut: '${r['statut'] ?? ''}',
        detail: '${r['raison'] ?? ''}',
        isoType: '${r['iso_type'] ?? ''}',
        tempsMs: (r['temps_ms'] as num?)?.toInt() ?? 0,
      );
      if (!donnees.serveurOk) donnees.testerServeur();
      if (!mounted) return;
      setState(() => resultat = r);
      WidgetsBinding.instance.addPostFrameCallback((_) {
        final ctx = cleResultat.currentContext;
        if (ctx != null) {
          Scrollable.ensureVisible(ctx,
              duration: const Duration(milliseconds: 400), alignment: 0.05);
        }
      });
    } on TimeoutException {
      _erreur('Le serveur met trop de temps à répondre.');
    } on SocketException {
      _erreur('Serveur injoignable. Le téléphone et le PC sont-ils sur le même réseau ?');
    } catch (e) {
      _erreur('$e');
    } finally {
      if (mounted) setState(() => enCours = false);
    }
  }

  void _erreur(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(message), backgroundColor: Colors.red.shade700));
  }

  void _ouvrirReglages() {
    Navigator.push(context, MaterialPageRoute(builder: (_) => const PageReglages()));
  }

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      Entete(onReglages: _ouvrirReglages),
      Expanded(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(14, 14, 14, 24),
          children: [
            _cadreCamera(),
            const SizedBox(height: 14),
            _boutons(),
            const SizedBox(height: 8),
            AnimatedBuilder(
              animation: donnees,
              builder: (_, __) => InkWell(
                onTap: donnees.adresse.isEmpty ? _ouvrirReglages : donnees.testerServeur,
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 6),
                  child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                    Icon(Icons.circle,
                        size: 10, color: donnees.serveurOk ? vertOk : Colors.red),
                    const SizedBox(width: 6),
                    Text(donnees.etatServeur,
                        style: const TextStyle(color: texteSecondaire, fontSize: 13)),
                  ]),
                ),
              ),
            ),
            if (resultat != null) ...[
              const SizedBox(height: 8),
              CarteResultat(key: cleResultat, resultat: resultat!),
              const SizedBox(height: 14),
              _tuiles(resultat!),
            ],
            const SizedBox(height: 14),
            _historiqueRecent(),
          ],
        ),
      ),
    ]);
  }

  // ----- caméra avec cadre de visée -----
  Widget _cadreCamera() {
    final c = camera;
    Widget fondCamera;
    if (c != null && cameraPrete && c.value.previewSize != null) {
      final taille = c.value.previewSize!;
      fondCamera = FittedBox(
        fit: BoxFit.cover,
        child: SizedBox(
          width: taille.height,
          height: taille.width,
          child: CameraPreview(c),
        ),
      );
    } else {
      fondCamera = Container(
        color: const Color(0xFF1C2B4A),
        alignment: Alignment.center,
        padding: const EdgeInsets.all(24),
        child: erreurCamera == null
            ? const CircularProgressIndicator(color: Colors.white)
            : Text(erreurCamera!,
                textAlign: TextAlign.center,
                style: const TextStyle(color: Colors.white70, fontSize: 15)),
      );
    }

    return ClipRRect(
      borderRadius: BorderRadius.circular(22),
      child: SizedBox(
        height: 330,
        child: Stack(fit: StackFit.expand, children: [
          fondCamera,
          // cadre de visée + ligne verte qui balaye
          AnimatedBuilder(
            animation: ligne,
            builder: (_, __) => CustomPaint(
              painter: CadreVisee(enCours ? null : ligne.value),
            ),
          ),
          Positioned(
            left: 12,
            top: 12,
            child: _pastille(
              Row(mainAxisSize: MainAxisSize.min, children: [
                Icon(Icons.circle,
                    size: 12, color: cameraPrete ? const Color(0xFF3DDC5F) : Colors.red),
                const SizedBox(width: 8),
                Text(cameraPrete ? 'Caméra active' : 'Caméra inactive',
                    style: const TextStyle(color: Colors.white, fontSize: 14)),
              ]),
            ),
          ),
          Positioned(
            right: 12,
            top: 10,
            child: Material(
              color: Colors.black.withAlpha(140),
              shape: const CircleBorder(),
              child: IconButton(
                tooltip: 'Lampe',
                icon: Icon(flash ? Icons.flash_on : Icons.flash_off,
                    color: flash ? or : Colors.white),
                onPressed: _basculerFlash,
              ),
            ),
          ),
          Positioned(
            left: 0,
            right: 0,
            bottom: 14,
            child: Center(
              child: _pastille(Row(mainAxisSize: MainAxisSize.min, children: const [
                Icon(Icons.center_focus_strong, color: Colors.white, size: 20),
                SizedBox(width: 8),
                Text('Positionnez le numéro dans le cadre',
                    style: TextStyle(color: Colors.white, fontSize: 14)),
              ])),
            ),
          ),
          if (enCours)
            Container(
              color: Colors.black.withAlpha(150),
              child: const Center(
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  CircularProgressIndicator(color: or),
                  SizedBox(height: 16),
                  Text('Analyse en cours…',
                      style: TextStyle(
                          color: Colors.white, fontSize: 18, fontWeight: FontWeight.bold)),
                  SizedBox(height: 4),
                  Text('Détection → lecture → contrôle de la clé',
                      style: TextStyle(color: Colors.white70)),
                ]),
              ),
            ),
        ]),
      ),
    );
  }

  Widget _pastille(Widget child) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
        decoration: BoxDecoration(
            color: Colors.black.withAlpha(150),
            borderRadius: BorderRadius.circular(30)),
        child: child,
      );

  Widget _boutons() {
    return Row(children: [
      Expanded(
        child: SizedBox(
          height: 58,
          child: FilledButton.icon(
            style: FilledButton.styleFrom(
                backgroundColor: or,
                foregroundColor: bleuNuit,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16))),
            icon: const Icon(Icons.camera_alt, size: 26),
            label: const Text('Scanner',
                style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
            onPressed: enCours ? null : _capturer,
          ),
        ),
      ),
      const SizedBox(width: 10),
      _petitBouton(Icons.photo_library, 'Galerie',
          enCours ? null : () => _choisir(ImageSource.gallery)),
      const SizedBox(width: 10),
      _petitBouton(Icons.keyboard, 'Saisie',
          () => Navigator.push(
              context, MaterialPageRoute(builder: (_) => const PageSaisie()))),
    ]);
  }

  Widget _petitBouton(IconData icone, String texte, VoidCallback? action) {
    return SizedBox(
      width: 74,
      height: 58,
      child: OutlinedButton(
        style: OutlinedButton.styleFrom(
            padding: EdgeInsets.zero,
            backgroundColor: Colors.white,
            foregroundColor: bleuNuit,
            side: const BorderSide(color: Color(0xFFC9D3E6)),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16))),
        onPressed: action,
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Icon(icone, size: 22),
          const SizedBox(height: 2),
          Text(texte, style: const TextStyle(fontSize: 12)),
        ]),
      ),
    );
  }

  // ----- deux tuiles sous le résultat -----
  Widget _tuiles(Map<String, dynamic> r) {
    final iso = '${r['iso_type'] ?? ''}';
    final desc = '${r['iso_type_description'] ?? ''}';
    final temps = ((r['temps_ms'] as num?) ?? 0) / 1000;
    final numeros = (r['lectures'] as List?) ?? [];
    final lecteurs = numeros.where((l) => l['valide'] == true).map((l) => '${l['methode']}').toSet();
    return IntrinsicHeight(
      child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Expanded(
          child: _tuile(Icons.view_week_rounded, 'Taille / type',
              iso.isEmpty ? '—' : iso, iso.isEmpty ? 'Code non lu' : desc),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: _tuile(Icons.timer_outlined, 'Analyse', '${temps.toStringAsFixed(1)} s',
              lecteurs.isEmpty ? 'sur le serveur' : 'lu par ${lecteurs.join(', ')}'),
        ),
      ]),
    );
  }

  Widget _tuile(IconData icone, String titre, String valeur, String sous) {
    return Carte(
      padding: const EdgeInsets.all(14),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icone, color: bleuNuit, size: 34),
        const SizedBox(width: 10),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(titre, style: const TextStyle(color: bleuNuit, fontSize: 14)),
            Text(valeur,
                style: const TextStyle(
                    color: bleuNuit, fontSize: 24, fontWeight: FontWeight.w800)),
            Text(sous, style: const TextStyle(color: texteSecondaire, fontSize: 12)),
          ]),
        ),
      ]),
    );
  }

  // ----- historique récent -----
  Widget _historiqueRecent() {
    return AnimatedBuilder(
      animation: donnees,
      builder: (_, __) {
        final liste = donnees.historique.take(3).toList();
        return Carte(
          padding: const EdgeInsets.fromLTRB(16, 10, 8, 8),
          child: Column(children: [
            Row(children: [
              const Icon(Icons.history, color: bleuNuit),
              const SizedBox(width: 8),
              const Expanded(
                child: Text('Historique récent',
                    style: TextStyle(
                        color: bleuNuit, fontSize: 17, fontWeight: FontWeight.bold)),
              ),
              TextButton(
                onPressed: widget.onVoirHistorique,
                child: const Row(mainAxisSize: MainAxisSize.min, children: [
                  Text('Voir tout'),
                  SizedBox(width: 4),
                  Icon(Icons.arrow_forward, size: 18),
                ]),
              ),
            ]),
            if (liste.isEmpty)
              const Padding(
                padding: EdgeInsets.all(12),
                child: Text('Aucun conteneur scanné pour le moment',
                    style: TextStyle(color: texteSecondaire)),
              ),
            for (final e in liste)
              ListTile(
                dense: true,
                contentPadding: const EdgeInsets.only(right: 8),
                leading: Icon(
                    e['statut'] == 'VALIDE' || e['statut'] == 'SAISI PAR AGENT'
                        ? Icons.check_circle
                        : Icons.error,
                    color: couleurStatut('${e['statut']}')),
                title: Text(
                    '${e['numero']}'.isEmpty ? '—' : '${e['numero']}',
                    style: const TextStyle(
                        fontWeight: FontWeight.bold, fontSize: 15, color: bleuNuit)),
                subtitle: Text(dateCourte('${e['date']}')),
              ),
          ]),
        );
      },
    );
  }
}

/// Les quatre coins blancs du cadre de visée et la ligne verte qui balaye.
class CadreVisee extends CustomPainter {
  final double? progression;
  CadreVisee(this.progression);

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Rect.fromLTRB(size.width * 0.1, size.height * 0.2,
        size.width * 0.9, size.height * 0.75);
    final p = Paint()
      ..color = Colors.white
      ..strokeWidth = 5
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;
    const l = 34.0;
    // haut gauche
    canvas.drawLine(rect.topLeft, rect.topLeft + const Offset(l, 0), p);
    canvas.drawLine(rect.topLeft, rect.topLeft + const Offset(0, l), p);
    // haut droite
    canvas.drawLine(rect.topRight, rect.topRight + const Offset(-l, 0), p);
    canvas.drawLine(rect.topRight, rect.topRight + const Offset(0, l), p);
    // bas gauche
    canvas.drawLine(rect.bottomLeft, rect.bottomLeft + const Offset(l, 0), p);
    canvas.drawLine(rect.bottomLeft, rect.bottomLeft + const Offset(0, -l), p);
    // bas droite
    canvas.drawLine(rect.bottomRight, rect.bottomRight + const Offset(-l, 0), p);
    canvas.drawLine(rect.bottomRight, rect.bottomRight + const Offset(0, -l), p);

    if (progression != null) {
      final y = rect.top + 8 + (rect.height - 16) * progression!;
      final vert = Paint()
        ..color = const Color(0xFF3DDC5F)
        ..strokeWidth = 3;
      canvas.drawLine(Offset(size.width * 0.04, y), Offset(size.width * 0.96, y), vert);
      final halo = Paint()
        ..color = const Color(0xFF3DDC5F).withAlpha(60)
        ..strokeWidth = 12;
      canvas.drawLine(Offset(size.width * 0.04, y), Offset(size.width * 0.96, y), halo);
    }
  }

  @override
  bool shouldRepaint(CadreVisee old) => old.progression != progression;
}

/// La grande carte de résultat (bandeau vert / orange / gris + détail du numéro).
class CarteResultat extends StatelessWidget {
  final Map<String, dynamic> resultat;
  const CarteResultat({super.key, required this.resultat});

  @override
  Widget build(BuildContext context) {
    final r = resultat;
    final statut = '${r['statut'] ?? ''}';
    final couleur = couleurStatut(statut);
    final numero = nettoyer('${r['numero'] ?? ''}');
    final complet = format11.hasMatch(numero);
    final calcul = r['calcul_cle'] as Map<String, dynamic>?;
    final cleOk = calcul != null && calcul['cle_calculee'] == calcul['cle_lue'];
    final iso = '${r['iso_type'] ?? ''}';

    final String titre;
    final String sousTitre;
    final IconData icone;
    if (statut == 'VALIDE') {
      titre = 'Numéro lu avec succès !';
      sousTitre = 'Clé de contrôle valide';
      icone = Icons.check;
    } else if (statut == 'A VERIFIER') {
      titre = 'À vérifier par un agent';
      sousTitre = 'Le système n\'est pas sûr de sa lecture';
      icone = Icons.priority_high;
    } else {
      titre = 'Aucun numéro détecté';
      sousTitre = 'Reprenez la photo de plus près';
      icone = Icons.search_off;
    }

    return Container(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(color: bleuNuit.withAlpha(25), blurRadius: 14, offset: const Offset(0, 5))
        ],
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(20),
        child: Column(children: [
          // bandeau de couleur
          Container(
            color: couleur,
            padding: const EdgeInsets.fromLTRB(18, 16, 18, 16),
            child: Row(children: [
              Container(
                width: 52,
                height: 52,
                decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle),
                child: Icon(icone, color: couleur, size: 36),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(titre,
                      style: const TextStyle(
                          color: Colors.white, fontSize: 20, fontWeight: FontWeight.w800)),
                  Text(sousTitre,
                      style: const TextStyle(color: Colors.white, fontSize: 15)),
                ]),
              ),
            ]),
          ),
          // détail
          Container(
            color: Colors.white,
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 14),
            child: Column(children: [
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Padding(
                  padding: EdgeInsets.only(top: 18, right: 12),
                  child: Icon(Icons.view_week_rounded, size: 70, color: bleuNuit),
                ),
                Container(width: 1.5, height: 170, color: bleuClair),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Text('Numéro de conteneur',
                        style: TextStyle(color: bleuNuit, fontSize: 14)),
                    const SizedBox(height: 2),
                    if (complet)
                      FittedBox(
                        fit: BoxFit.scaleDown,
                        alignment: Alignment.centerLeft,
                        child: Row(children: [
                          Text('${numero.substring(0, 4)} ${numero.substring(4, 10)} ',
                              style: const TextStyle(
                                  color: bleuNuit,
                                  fontSize: 28,
                                  fontWeight: FontWeight.w900)),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 1),
                            decoration: BoxDecoration(
                                color: bleuClair, borderRadius: BorderRadius.circular(8)),
                            child: Text(numero.substring(10),
                                style: const TextStyle(
                                    color: bleuNuit,
                                    fontSize: 28,
                                    fontWeight: FontWeight.w900)),
                          ),
                        ]),
                      )
                    else
                      Text(numero.isEmpty ? '—' : '${r['numero']}',
                          style: const TextStyle(
                              color: bleuNuit, fontSize: 24, fontWeight: FontWeight.w800)),
                    const SizedBox(height: 8),
                    if (complet) ...[
                      _ligne('Code propriétaire', numero.substring(0, 3)),
                      _ligne('Catégorie', '${numero[3]} · ${_categorie(numero[3])}'),
                      _ligne('Numéro de série', numero.substring(4, 10)),
                      _ligneCle(numero.substring(10), cleOk, calcul),
                    ],
                    _ligne('Taille / Type', iso.isEmpty ? '—' : iso),
                  ]),
                ),
              ]),
              const SizedBox(height: 12),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                decoration: BoxDecoration(
                  color: statut == 'VALIDE' ? bleuClair : couleur.withAlpha(30),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Row(children: [
                  Icon(statut == 'VALIDE' ? Icons.info : Icons.info_outline,
                      color: statut == 'VALIDE' ? const Color(0xFF1565C0) : couleur),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      statut == 'VALIDE'
                          ? 'Conforme à la norme ISO 6346'
                          : '${r['raison'] ?? ''}',
                      style: TextStyle(
                          color: statut == 'VALIDE' ? const Color(0xFF1565C0) : couleur,
                          fontSize: 15,
                          fontWeight: FontWeight.w600),
                    ),
                  ),
                  if (statut == 'VALIDE') const Icon(Icons.check_circle, color: vertOk),
                ]),
              ),
              const SizedBox(height: 10),
              Row(children: [
                Expanded(
                  child: OutlinedButton.icon(
                    icon: const Icon(Icons.search),
                    label: const Text('Voir le détail'),
                    onPressed: () => Navigator.push(context,
                        MaterialPageRoute(builder: (_) => PageDetail(resultat: r))),
                  ),
                ),
                if (statut != 'VALIDE') ...[
                  const SizedBox(width: 10),
                  Expanded(
                    child: FilledButton.icon(
                      style: FilledButton.styleFrom(backgroundColor: orangeVerif),
                      icon: const Icon(Icons.edit),
                      label: const Text('Saisie agent'),
                      onPressed: () => Navigator.push(
                          context,
                          MaterialPageRoute(
                              builder: (_) => PageSaisie(initial: numero, depuisAnalyse: true))),
                    ),
                  ),
                ],
              ]),
            ]),
          ),
        ]),
      ),
    );
  }

  static String _categorie(String c) {
    switch (c) {
      case 'U':
        return 'conteneur de fret';
      case 'J':
        return 'équipement amovible';
      case 'Z':
        return 'remorque / châssis';
      default:
        return '';
    }
  }

  Widget _ligne(String etiquette, String valeur) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 3),
        child: Row(children: [
          Expanded(
              child: Text(etiquette,
                  style: const TextStyle(color: bleuNuit, fontSize: 15))),
          Flexible(
            child: Text(valeur,
                textAlign: TextAlign.right,
                style: const TextStyle(
                    color: bleuNuit, fontSize: 15, fontWeight: FontWeight.w800)),
          ),
        ]),
      );

  Widget _ligneCle(String cle, bool ok, Map<String, dynamic>? calcul) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 3),
        child: Row(children: [
          const Expanded(
              child: Text('Clé de contrôle',
                  style: TextStyle(color: bleuNuit, fontSize: 15))),
          Text(cle,
              style: const TextStyle(
                  color: bleuNuit, fontSize: 15, fontWeight: FontWeight.w800)),
          const SizedBox(width: 6),
          Icon(ok ? Icons.check : Icons.close, color: ok ? vertOk : Colors.red, size: 20),
          if (!ok && calcul != null)
            Text(' (≠ ${calcul['cle_calculee']})',
                style: const TextStyle(color: Colors.red, fontSize: 13)),
        ]),
      );
}
