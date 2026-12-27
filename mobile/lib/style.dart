import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

const bleuNuit = Color(0xFF0B2557);
const bleuNuit2 = Color(0xFF173E8C);
const or = Color(0xFFF2B233);
const fond = Color(0xFFEEF2F8);
const vertOk = Color(0xFF2E9E44);
const orangeVerif = Color(0xFFE67E22);
const grisAucun = Color(0xFF6B7280);
const bleuClair = Color(0xFFDDEBFB);
const texteSecondaire = Color(0xFF5B6475);

Color couleurStatut(String statut) {
  switch (statut) {
    case 'VALIDE':
    case 'SAISI PAR AGENT':
      return vertOk;
    case 'A VERIFIER':
      return orangeVerif;
    default:
      return grisAucun;
  }
}

String libelleStatut(String statut) {
  switch (statut) {
    case 'VALIDE':
      return 'Validé automatiquement';
    case 'SAISI PAR AGENT':
      return 'Saisi par l\'agent';
    case 'A VERIFIER':
      return 'À vérifier';
    default:
      return 'Aucun numéro détecté';
  }
}

String dateCourte(String iso) {
  final d = DateTime.tryParse(iso);
  if (d == null) return '';
  String deux(int n) => n.toString().padLeft(2, '0');
  return '${deux(d.day)}/${deux(d.month)}/${d.year} – ${deux(d.hour)}:${deux(d.minute)}';
}

/// Bandeau du haut : rectangle bleu nuit compact.
/// Logo (conteneur doré) à gauche, nom de l'app au centre, réglages à droite.
class Entete extends StatelessWidget {
  final String titre;
  final String sousTitre; // gardé pour ne pas changer les autres écrans (plus affiché)
  final VoidCallback? onReglages;
  const Entete({
    super.key,
    this.titre = 'Lecteur de Conteneurs',
    this.sousTitre = '',
    this.onReglages,
  });

  @override
  Widget build(BuildContext context) {
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Container(
        color: bleuNuit,
        child: SafeArea(
          bottom: false,
          child: SizedBox(
            height: 68,
            child: Padding(
              padding: const EdgeInsets.only(left: 16, right: 6),
              child: Row(children: [
                const SizedBox(
                  width: 46,
                  height: 40,
                  child: CustomPaint(painter: IconeConteneur(or)),
                ),
                const SizedBox(width: 14),
                Container(width: 1.5, height: 38, color: Colors.white.withAlpha(110)),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(titre,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                              color: Colors.white,
                              fontSize: 18,
                              fontWeight: FontWeight.w700,
                              height: 1.15)),
                      const Text('ISO 6346',
                          style: TextStyle(
                              color: or,
                              fontSize: 17,
                              fontWeight: FontWeight.w700,
                              height: 1.15)),
                    ],
                  ),
                ),
                if (onReglages != null)
                  IconButton(
                    tooltip: 'Réglages',
                    iconSize: 28,
                    icon: const Icon(Icons.settings, color: Colors.white),
                    onPressed: onReglages,
                  ),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

/// Petit conteneur dessiné au trait (avec son palonnier), comme sur la maquette.
class IconeConteneur extends CustomPainter {
  final Color couleur;
  const IconeConteneur(this.couleur);

  @override
  void paint(Canvas canvas, Size t) {
    final p = Paint()
      ..color = couleur
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.4
      ..strokeJoin = StrokeJoin.round
      ..strokeCap = StrokeCap.round;
    final w = t.width, h = t.height;
    // caisse du conteneur
    final haut = h * 0.42;
    final caisse = RRect.fromLTRBR(w * 0.04, haut, w * 0.96, h * 0.96, const Radius.circular(2));
    canvas.drawRRect(caisse, p);
    // nervures verticales
    const n = 6;
    for (var i = 1; i <= n; i++) {
      final x = w * 0.04 + (w * 0.92) * i / (n + 1);
      canvas.drawLine(Offset(x, haut + h * 0.1), Offset(x, h * 0.86), p);
    }
    // palonnier (câbles + crochet)
    final sommet = Offset(w * 0.5, h * 0.14);
    canvas.drawLine(Offset(w * 0.16, haut), sommet, p);
    canvas.drawLine(Offset(w * 0.84, haut), sommet, p);
    canvas.drawLine(sommet, Offset(w * 0.5, h * 0.02), p);
    canvas.drawRect(Rect.fromCenter(center: Offset(w * 0.5, h * 0.2), width: w * 0.16, height: h * 0.09), p);
  }

  @override
  bool shouldRepaint(IconeConteneur old) => old.couleur != couleur;
}

/// Carte blanche arrondie avec ombre légère.
class Carte extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  const Carte({super.key, required this.child, this.padding = const EdgeInsets.all(16)});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: padding,
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        boxShadow: [
          BoxShadow(
              color: bleuNuit.withAlpha(20),
              blurRadius: 12,
              offset: const Offset(0, 4)),
        ],
      ),
      child: child,
    );
  }
}
