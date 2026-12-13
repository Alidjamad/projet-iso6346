import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'iso6346.dart';

void main() => runApp(const AppConteneurs());

const bleuNuit = Color(0xFF13233F);
const orangeAccent = Color(0xFFD9602A);
const vertOk = Color(0xFF2E7D32);
const orangeVerif = Color(0xFFE65100);
const grisAucun = Color(0xFF616161);

class AppConteneurs extends StatelessWidget {
  const AppConteneurs({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Scan Conteneurs',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(
            seedColor: bleuNuit, primary: bleuNuit, secondary: orangeAccent),
        scaffoldBackgroundColor: const Color(0xFFF5F3EE),
        appBarTheme: const AppBarTheme(
            backgroundColor: bleuNuit, foregroundColor: Colors.white),
      ),
      home: const Accueil(),
    );
  }
}

// ---------------------------------------------------------------------------
// Communication avec le serveur (le PC qui fait tourner src/serveur.py)
// ---------------------------------------------------------------------------
class Serveur {
  static const _cle = 'adresse_serveur';

  static Future<String> lireAdresse() async =>
      (await SharedPreferences.getInstance()).getString(_cle) ?? '';

  static Future<void> enregistrerAdresse(String a) async =>
      (await SharedPreferences.getInstance()).setString(_cle, a);

  /// "192.168.1.20" -> "http://192.168.1.20:8000"
  static String normaliser(String a) {
    a = a.trim();
    if (a.isEmpty) return a;
    if (!a.startsWith('http://') && !a.startsWith('https://')) a = 'http://$a';
    while (a.endsWith('/')) {
      a = a.substring(0, a.length - 1);
    }
    final u = Uri.tryParse(a);
    if (u != null && u.scheme == 'http' && !u.hasPort) {
      a = u.replace(port: 8000).toString();
    }
    return a;
  }

  static Future<Map<String, dynamic>> tester(String adresse) async {
    final r = await http
        .get(Uri.parse('$adresse/'))
        .timeout(const Duration(seconds: 5));
    return jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> analyser(String adresse, String chemin) async {
    final req = http.MultipartRequest('POST', Uri.parse('$adresse/analyser'));
    req.files.add(await http.MultipartFile.fromPath('photo', chemin));
    final rep = await req.send().timeout(const Duration(seconds: 90));
    final corps = await rep.stream.bytesToString();
    if (rep.statusCode != 200) {
      throw Exception('Erreur du serveur (${rep.statusCode})');
    }
    return jsonDecode(corps) as Map<String, dynamic>;
  }
}

// ---------------------------------------------------------------------------
// Historique des conteneurs scannés (gardé dans le téléphone)
// ---------------------------------------------------------------------------
class Historique {
  static const _cle = 'historique';

  static Future<List<Map<String, dynamic>>> lire() async {
    final p = await SharedPreferences.getInstance();
    return (p.getStringList(_cle) ?? [])
        .map((s) => jsonDecode(s) as Map<String, dynamic>)
        .toList();
  }

  static Future<void> ajouter(String numero, String statut, String detail) async {
    final p = await SharedPreferences.getInstance();
    final liste = p.getStringList(_cle) ?? [];
    liste.insert(
        0,
        jsonEncode({
          'numero': numero,
          'statut': statut,
          'detail': detail,
          'date': DateTime.now().toIso8601String(),
        }));
    await p.setStringList(_cle, liste.take(100).toList());
  }

  static Future<void> vider() async =>
      (await SharedPreferences.getInstance()).remove(_cle);
}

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

// ---------------------------------------------------------------------------
// Écran d'accueil
// ---------------------------------------------------------------------------
class Accueil extends StatefulWidget {
  const Accueil({super.key});

  @override
  State<Accueil> createState() => _AccueilState();
}

class _AccueilState extends State<Accueil> {
  String adresse = '';
  String etatServeur = 'Vérification du serveur…';
  bool serveurOk = false;
  bool enCours = false;

  @override
  void initState() {
    super.initState();
    _charger();
  }

  Future<void> _charger() async {
    adresse = await Serveur.lireAdresse();
    if (!mounted) return;
    setState(() {});
    if (adresse.isEmpty) {
      _ouvrirReglages();
    } else {
      _testerServeur();
    }
  }

  Future<void> _testerServeur() async {
    setState(() {
      etatServeur = 'Vérification du serveur…';
      serveurOk = false;
    });
    try {
      final info = await Serveur.tester(adresse);
      if (!mounted) return;
      setState(() {
        serveurOk = info['ok'] == true;
        etatServeur =
            'Serveur connecté · ${info['modele'] ?? ''} · ${info['gpu'] == true ? 'GPU' : 'processeur'}';
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        serveurOk = false;
        etatServeur = 'Serveur injoignable ($adresse)';
      });
    }
  }

  Future<void> _ouvrirReglages() async {
    final nouvelle = await Navigator.push<String>(
        context, MaterialPageRoute(builder: (_) => Reglages(adresse: adresse)));
    if (nouvelle != null && mounted) {
      setState(() => adresse = nouvelle);
      _testerServeur();
    }
  }

  Future<void> _scanner(ImageSource source) async {
    if (adresse.isEmpty) {
      _ouvrirReglages();
      return;
    }
    final photo = await ImagePicker()
        .pickImage(source: source, maxWidth: 1920, imageQuality: 85);
    if (photo == null || !mounted) return;
    setState(() => enCours = true);
    try {
      final r = await Serveur.analyser(adresse, photo.path);
      await Historique.ajouter(
          '${r['numero'] ?? ''}', '${r['statut'] ?? ''}', '${r['raison'] ?? ''}');
      if (!mounted) return;
      setState(() {
        serveurOk = true;
      });
      Navigator.push(context,
          MaterialPageRoute(builder: (_) => PageResultat(resultat: r)));
    } on TimeoutException {
      _erreur('Le serveur met trop de temps à répondre.');
    } on SocketException {
      _erreur('Impossible de joindre le serveur. Le téléphone et le PC sont-ils sur le même réseau ?');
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

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Scan Conteneurs'),
        actions: [
          IconButton(
              tooltip: 'Historique',
              icon: const Icon(Icons.history),
              onPressed: () => Navigator.push(context,
                  MaterialPageRoute(builder: (_) => const PageHistorique()))),
          IconButton(
              tooltip: 'Réglages',
              icon: const Icon(Icons.settings),
              onPressed: _ouvrirReglages),
        ],
      ),
      body: SafeArea(
        child: enCours
            ? const Center(
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                CircularProgressIndicator(),
                SizedBox(height: 20),
                Text('Analyse en cours…', style: TextStyle(fontSize: 18)),
                SizedBox(height: 6),
                Text('Détection → lecture → contrôle de la clé'),
              ]))
            : ListView(padding: const EdgeInsets.all(20), children: [
                const SizedBox(height: 8),
                const Icon(Icons.inventory_2_outlined, size: 72, color: bleuNuit),
                const SizedBox(height: 12),
                const Text('Lecture des numéros de conteneurs',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                        fontSize: 22, fontWeight: FontWeight.bold, color: bleuNuit)),
                const SizedBox(height: 6),
                const Text('ISO 6346 · contrôle de la clé',
                    textAlign: TextAlign.center,
                    style: TextStyle(fontSize: 15, color: Colors.black54)),
                const SizedBox(height: 28),
                SizedBox(
                  height: 64,
                  child: FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: orangeAccent),
                    icon: const Icon(Icons.photo_camera, size: 28),
                    label: const Text('Prendre une photo',
                        style: TextStyle(fontSize: 18)),
                    onPressed: () => _scanner(ImageSource.camera),
                  ),
                ),
                const SizedBox(height: 14),
                SizedBox(
                  height: 56,
                  child: OutlinedButton.icon(
                    icon: const Icon(Icons.photo_library),
                    label: const Text('Choisir dans la galerie',
                        style: TextStyle(fontSize: 16)),
                    onPressed: () => _scanner(ImageSource.gallery),
                  ),
                ),
                const SizedBox(height: 14),
                SizedBox(
                  height: 56,
                  child: OutlinedButton.icon(
                    icon: const Icon(Icons.keyboard),
                    label: const Text('Vérifier un numéro à la main',
                        style: TextStyle(fontSize: 16)),
                    onPressed: () => Navigator.push(context,
                        MaterialPageRoute(builder: (_) => const PageSaisie())),
                  ),
                ),
                const SizedBox(height: 28),
                InkWell(
                  onTap: _testerServeur,
                  child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                    Icon(Icons.circle,
                        size: 12, color: serveurOk ? vertOk : Colors.red),
                    const SizedBox(width: 8),
                    Flexible(
                        child: Text(etatServeur,
                            style: const TextStyle(color: Colors.black54))),
                  ]),
                ),
              ]),
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Réglages : adresse du serveur
// ---------------------------------------------------------------------------
class Reglages extends StatefulWidget {
  final String adresse;
  const Reglages({super.key, required this.adresse});

  @override
  State<Reglages> createState() => _ReglagesState();
}

class _ReglagesState extends State<Reglages> {
  late final TextEditingController ctrl =
      TextEditingController(text: widget.adresse);
  String message = '';
  bool test = false;

  Future<void> _tester() async {
    final a = Serveur.normaliser(ctrl.text);
    setState(() {
      test = true;
      message = 'Connexion à $a…';
    });
    try {
      final info = await Serveur.tester(a);
      setState(() => message =
          'Connecté ✔  modèle ${info['modele']}, CRNN ${info['crnn'] == true ? 'oui' : 'non'}, '
              '${info['gpu'] == true ? 'GPU' : 'processeur'}');
    } catch (_) {
      setState(() => message =
          'Échec ✘  Vérifiez que le serveur est lancé et que le téléphone est sur le même réseau.');
    } finally {
      setState(() => test = false);
    }
  }

  Future<void> _enregistrer() async {
    final a = Serveur.normaliser(ctrl.text);
    await Serveur.enregistrerAdresse(a);
    if (mounted) Navigator.pop(context, a);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Réglages')),
      body: ListView(padding: const EdgeInsets.all(20), children: [
        const Text('Adresse du serveur',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
        const SizedBox(height: 6),
        const Text(
            'C\'est l\'adresse affichée par « python src/serveur.py » sur le PC, '
            'par exemple 192.168.1.20:8000'),
        const SizedBox(height: 16),
        TextField(
          controller: ctrl,
          keyboardType: TextInputType.url,
          decoration: const InputDecoration(
              border: OutlineInputBorder(),
              hintText: '192.168.1.20:8000',
              prefixIcon: Icon(Icons.computer)),
        ),
        const SizedBox(height: 16),
        Row(children: [
          Expanded(
              child: OutlinedButton(
                  onPressed: test ? null : _tester,
                  child: const Text('Tester'))),
          const SizedBox(width: 12),
          Expanded(
              child: FilledButton(
                  onPressed: _enregistrer, child: const Text('Enregistrer'))),
        ]),
        const SizedBox(height: 16),
        Text(message),
      ]),
    );
  }
}

// ---------------------------------------------------------------------------
// Résultat d'une analyse
// ---------------------------------------------------------------------------
class PageResultat extends StatelessWidget {
  final Map<String, dynamic> resultat;
  const PageResultat({super.key, required this.resultat});

  @override
  Widget build(BuildContext context) {
    final r = resultat;
    final statut = '${r['statut'] ?? ''}';
    final numero = '${r['numero'] ?? ''}';
    final couleur = couleurStatut(statut);
    final titre = statut == 'VALIDE'
        ? 'NUMÉRO VALIDÉ'
        : statut == 'A VERIFIER'
            ? 'À VÉRIFIER PAR UN AGENT'
            : 'AUCUN NUMÉRO DÉTECTÉ';
    final icone = statut == 'VALIDE'
        ? Icons.check_circle
        : statut == 'A VERIFIER'
            ? Icons.warning_amber_rounded
            : Icons.help_outline;
    final calcul = r['calcul_cle'] as Map<String, dynamic>?;
    final lectures = (r['lectures'] as List?) ?? [];
    final image = r['image_annotee'] as String?;
    final iso = '${r['iso_type'] ?? ''}';

    return Scaffold(
      appBar: AppBar(title: const Text('Résultat')),
      body: ListView(children: [
        Container(
          color: couleur,
          padding: const EdgeInsets.symmetric(vertical: 22, horizontal: 16),
          child: Column(children: [
            Icon(icone, color: Colors.white, size: 52),
            const SizedBox(height: 8),
            Text(titre,
                textAlign: TextAlign.center,
                style: const TextStyle(
                    color: Colors.white, fontSize: 20, fontWeight: FontWeight.bold)),
            if (numero.isNotEmpty) ...[
              const SizedBox(height: 10),
              SelectableText(numero,
                  style: const TextStyle(
                      color: Colors.white,
                      fontSize: 30,
                      fontFamily: 'monospace',
                      fontWeight: FontWeight.bold,
                      letterSpacing: 1.5)),
            ],
          ]),
        ),
        Padding(
          padding: const EdgeInsets.all(16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Icon(Icons.info_outline, color: bleuNuit),
              const SizedBox(width: 8),
              Expanded(
                  child: Text('${r['raison'] ?? ''}',
                      style: const TextStyle(fontSize: 16))),
            ]),
            if (iso.isNotEmpty) ...[
              const SizedBox(height: 12),
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Icon(Icons.straighten, color: bleuNuit),
                const SizedBox(width: 8),
                Expanded(
                    child: Text(
                        'Code taille/type : $iso\n${r['iso_type_description'] ?? ''}',
                        style: const TextStyle(fontSize: 15))),
              ]),
            ],
            const SizedBox(height: 12),
            Text(
                'Analysé en ${((r['temps_ms'] ?? 0) / 1000).toStringAsFixed(1)} s',
                style: const TextStyle(color: Colors.black54)),
            if (statut != 'VALIDE') ...[
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                height: 52,
                child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: orangeAccent),
                  icon: const Icon(Icons.edit),
                  label: const Text('Saisie par l\'agent',
                      style: TextStyle(fontSize: 16)),
                  onPressed: () => Navigator.push(
                      context,
                      MaterialPageRoute(
                          builder: (_) => PageSaisie(
                              initial: numero.replaceAll(' ', ''),
                              depuisAnalyse: true))),
                ),
              ),
            ],
          ]),
        ),
        if (image != null && image.isNotEmpty)
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: Image.memory(base64Decode(image))),
          ),
        if (calcul != null)
          ExpansionTile(
            leading: const Icon(Icons.calculate_outlined),
            title: const Text('Calcul de la clé'),
            children: [TableauCle(calcul: calcul)],
          ),
        if (lectures.isNotEmpty)
          ExpansionTile(
            leading: const Icon(Icons.list_alt),
            title: const Text('Ce que chaque lecteur a lu'),
            children: [
              for (final l in lectures)
                ListTile(
                  dense: true,
                  leading: Icon(
                      l['valide'] == true ? Icons.check : Icons.close,
                      color: l['valide'] == true ? vertOk : Colors.red),
                  title: Text('${l['texte']}',
                      style: const TextStyle(fontFamily: 'monospace')),
                  subtitle: Text('${l['methode']}'),
                ),
            ],
          ),
        const SizedBox(height: 30),
      ]),
    );
  }
}

class TableauCle extends StatelessWidget {
  final Map<String, dynamic> calcul;
  const TableauCle({super.key, required this.calcul});

  @override
  Widget build(BuildContext context) {
    final lignes = (calcul['lignes'] as List?) ?? [];
    final ok = calcul['cle_calculee'] == calcul['cle_lue'];
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: DataTable(
            columnSpacing: 18,
            headingRowHeight: 36,
            dataRowMinHeight: 30,
            dataRowMaxHeight: 34,
            columns: const [
              DataColumn(label: Text('Car.')),
              DataColumn(label: Text('Valeur'), numeric: true),
              DataColumn(label: Text('Poids'), numeric: true),
              DataColumn(label: Text('Produit'), numeric: true),
            ],
            rows: [
              for (final l in lignes)
                DataRow(cells: [
                  DataCell(Text('${l['caractere']}',
                      style: const TextStyle(fontWeight: FontWeight.bold))),
                  DataCell(Text('${l['valeur']}')),
                  DataCell(Text('${l['poids']}')),
                  DataCell(Text('${l['produit']}')),
                ]),
            ],
          ),
        ),
        const SizedBox(height: 8),
        Text('Somme = ${calcul['somme']}'),
        Text('${calcul['somme']} mod 11 = ${calcul['reste']}'),
        Text('Clé calculée = ${calcul['reste']} mod 10 = ${calcul['cle_calculee']}'),
        const SizedBox(height: 4),
        Text(
          'Clé lue sur le conteneur : ${calcul['cle_lue']}  ${ok ? '✔' : '✘'}',
          style: TextStyle(
              fontWeight: FontWeight.bold, color: ok ? vertOk : Colors.red),
        ),
      ]),
    );
  }
}

// ---------------------------------------------------------------------------
// Saisie à la main (agent) avec contrôle de la clé dans le téléphone
// ---------------------------------------------------------------------------
class PageSaisie extends StatefulWidget {
  final String initial;
  final bool depuisAnalyse;
  const PageSaisie({super.key, this.initial = '', this.depuisAnalyse = false});

  @override
  State<PageSaisie> createState() => _PageSaisieState();
}

class _PageSaisieState extends State<PageSaisie> {
  late final TextEditingController ctrl =
      TextEditingController(text: widget.initial);

  @override
  Widget build(BuildContext context) {
    final v = verifier(ctrl.text);
    final couleur = v.valide
        ? vertOk
        : (v.formatOk ? orangeVerif : Colors.black54);
    return Scaffold(
      appBar: AppBar(
          title: Text(widget.depuisAnalyse ? 'Saisie par l\'agent' : 'Vérifier un numéro')),
      body: ListView(padding: const EdgeInsets.all(20), children: [
        const Text('Tapez le numéro lu sur le conteneur :'),
        const SizedBox(height: 12),
        TextField(
          controller: ctrl,
          autofocus: true,
          textCapitalization: TextCapitalization.characters,
          style: const TextStyle(fontSize: 24, fontFamily: 'monospace', letterSpacing: 2),
          decoration: const InputDecoration(
              border: OutlineInputBorder(), hintText: 'CSQU3054383'),
          onChanged: (_) => setState(() {}),
        ),
        const SizedBox(height: 16),
        Row(children: [
          Icon(v.valide ? Icons.check_circle : Icons.info_outline, color: couleur),
          const SizedBox(width: 8),
          Expanded(
              child: Text(v.message,
                  style: TextStyle(
                      fontSize: 17, color: couleur, fontWeight: FontWeight.w600))),
        ]),
        if (v.valide) ...[
          const SizedBox(height: 8),
          Text(formater(v.code),
              style: const TextStyle(fontSize: 26, fontFamily: 'monospace')),
          const SizedBox(height: 20),
          SizedBox(
            height: 52,
            child: FilledButton.icon(
              style: FilledButton.styleFrom(backgroundColor: vertOk),
              icon: const Icon(Icons.save),
              label: const Text('Enregistrer ce conteneur',
                  style: TextStyle(fontSize: 16)),
              onPressed: () async {
                await Historique.ajouter(formater(v.code), 'SAISI PAR AGENT',
                    'Saisi à la main, clé correcte');
                if (!context.mounted) return;
                ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(content: Text('Conteneur enregistré')));
                Navigator.popUntil(context, (route) => route.isFirst);
              },
            ),
          ),
        ],
      ]),
    );
  }
}

// ---------------------------------------------------------------------------
// Historique
// ---------------------------------------------------------------------------
class PageHistorique extends StatefulWidget {
  const PageHistorique({super.key});

  @override
  State<PageHistorique> createState() => _PageHistoriqueState();
}

class _PageHistoriqueState extends State<PageHistorique> {
  List<Map<String, dynamic>> liste = [];

  @override
  void initState() {
    super.initState();
    Historique.lire().then((l) {
      if (mounted) setState(() => liste = l);
    });
  }

  String _date(String iso) {
    final d = DateTime.tryParse(iso);
    if (d == null) return '';
    String deux(int n) => n.toString().padLeft(2, '0');
    return '${deux(d.day)}/${deux(d.month)} ${deux(d.hour)}:${deux(d.minute)}';
  }

  @override
  Widget build(BuildContext context) {
    final valides =
        liste.where((e) => e['statut'] == 'VALIDE' || e['statut'] == 'SAISI PAR AGENT').length;
    return Scaffold(
      appBar: AppBar(title: const Text('Historique'), actions: [
        IconButton(
          tooltip: 'Vider',
          icon: const Icon(Icons.delete_outline),
          onPressed: () async {
            await Historique.vider();
            if (mounted) setState(() => liste = []);
          },
        ),
      ]),
      body: liste.isEmpty
          ? const Center(child: Text('Aucun conteneur scanné pour le moment'))
          : Column(children: [
              Padding(
                padding: const EdgeInsets.all(12),
                child: Text('${liste.length} scans · $valides enregistrés',
                    style: const TextStyle(fontWeight: FontWeight.bold)),
              ),
              Expanded(
                child: ListView.separated(
                  itemCount: liste.length,
                  separatorBuilder: (_, __) => const Divider(height: 1),
                  itemBuilder: (_, i) {
                    final e = liste[i];
                    final numero = '${e['numero']}';
                    return ListTile(
                      leading: Icon(Icons.circle,
                          size: 14, color: couleurStatut('${e['statut']}')),
                      title: Text(numero.isEmpty ? '—' : numero,
                          style: const TextStyle(fontFamily: 'monospace', fontSize: 17)),
                      subtitle: Text('${e['statut']} · ${e['detail']}'),
                      trailing: Text(_date('${e['date']}'),
                          style: const TextStyle(fontSize: 12)),
                    );
                  },
                ),
              ),
            ]),
    );
  }
}
