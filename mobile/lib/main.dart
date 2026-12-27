import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'donnees.dart';
import 'pages.dart';
import 'scanner.dart';
import 'style.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  SystemChrome.setPreferredOrientations([DeviceOrientation.portraitUp]);
  runApp(const AppLecteur());
  donnees.charger();
}

class AppLecteur extends StatelessWidget {
  const AppLecteur({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Lecteur de Conteneurs',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(seedColor: bleuNuit, primary: bleuNuit, secondary: or),
        scaffoldBackgroundColor: fond,
      ),
      home: const Accueil(),
    );
  }
}

class Accueil extends StatefulWidget {
  const Accueil({super.key});

  @override
  State<Accueil> createState() => _AccueilState();
}

class _AccueilState extends State<Accueil> {
  int onglet = 0;
  bool reglagesProposes = false;

  @override
  void initState() {
    super.initState();
    donnees.addListener(_premierLancement);
  }

  @override
  void dispose() {
    donnees.removeListener(_premierLancement);
    super.dispose();
  }

  /// Au tout premier lancement (pas d'adresse), on ouvre les réglages.
  void _premierLancement() {
    if (reglagesProposes) return;
    reglagesProposes = true;
    if (donnees.adresse.isEmpty) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _reglages());
    }
  }

  void _reglages() {
    Navigator.push(context, MaterialPageRoute(builder: (_) => const PageReglages()));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: IndexedStack(index: onglet, children: [
        PageScanner(onVoirHistorique: () => setState(() => onglet = 2)),
        PageStatistiques(onReglages: _reglages),
        PageHistorique(onReglages: _reglages),
        PageAPropos(onReglages: _reglages),
      ]),
      bottomNavigationBar: _barreDuBas(),
    );
  }

  Widget _barreDuBas() {
    const items = [
      (Icons.center_focus_strong, 'Scanner'),
      (Icons.bar_chart_rounded, 'Statistiques'),
      (Icons.history, 'Historique'),
      (Icons.info, 'À propos'),
    ];
    return Container(
      decoration: const BoxDecoration(
        color: bleuNuit,
        borderRadius: BorderRadius.vertical(top: Radius.circular(26)),
      ),
      padding: const EdgeInsets.fromLTRB(8, 8, 8, 6),
      child: SafeArea(
        top: false,
        child: Row(children: [
          for (var i = 0; i < items.length; i++)
            Expanded(
              child: GestureDetector(
                behavior: HitTestBehavior.opaque,
                onTap: () => setState(() => onglet = i),
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 200),
                  margin: const EdgeInsets.symmetric(horizontal: 4),
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  decoration: BoxDecoration(
                    color: onglet == i ? or : Colors.transparent,
                    borderRadius: BorderRadius.circular(18),
                  ),
                  child: Column(mainAxisSize: MainAxisSize.min, children: [
                    Icon(items[i].$1,
                        size: 28, color: onglet == i ? bleuNuit : Colors.white),
                    const SizedBox(height: 2),
                    FittedBox(
                      child: Text(items[i].$2,
                          style: TextStyle(
                              fontSize: 13,
                              fontWeight: onglet == i ? FontWeight.w800 : FontWeight.w500,
                              color: onglet == i ? bleuNuit : Colors.white)),
                    ),
                  ]),
                ),
              ),
            ),
        ]),
      ),
    );
  }
}
