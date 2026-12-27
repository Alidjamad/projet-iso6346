import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

// ---------------------------------------------------------------------------
// Communication avec le serveur (le PC qui fait tourner src/serveur.py)
// ---------------------------------------------------------------------------
class Serveur {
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
// Données de l'app : adresse du serveur + historique des scans
// ---------------------------------------------------------------------------
class Donnees extends ChangeNotifier {
  static const _cleAdresse = 'adresse_serveur';
  static const _cleHistorique = 'historique_v2';

  String adresse = '';
  List<Map<String, dynamic>> historique = [];
  bool serveurOk = false;
  String etatServeur = 'Serveur non configuré';

  Future<void> charger() async {
    final p = await SharedPreferences.getInstance();
    adresse = p.getString(_cleAdresse) ?? '';
    historique = (p.getStringList(_cleHistorique) ?? [])
        .map((s) => jsonDecode(s) as Map<String, dynamic>)
        .toList();
    notifyListeners();
    if (adresse.isNotEmpty) await testerServeur();
  }

  Future<void> changerAdresse(String a) async {
    adresse = a;
    final p = await SharedPreferences.getInstance();
    await p.setString(_cleAdresse, a);
    notifyListeners();
    await testerServeur();
  }

  Future<void> testerServeur() async {
    if (adresse.isEmpty) {
      serveurOk = false;
      etatServeur = 'Serveur non configuré';
      notifyListeners();
      return;
    }
    etatServeur = 'Connexion au serveur…';
    notifyListeners();
    try {
      final info = await Serveur.tester(adresse);
      serveurOk = info['ok'] == true;
      etatServeur = serveurOk
          ? 'Serveur connecté · ${info['gpu'] == true ? 'GPU' : 'processeur'}'
          : 'Réponse inattendue du serveur';
    } catch (_) {
      serveurOk = false;
      etatServeur = 'Serveur injoignable';
    }
    notifyListeners();
  }

  Future<void> ajouter({
    required String numero,
    required String statut,
    required String detail,
    String isoType = '',
    int tempsMs = 0,
  }) async {
    historique.insert(0, {
      'numero': numero,
      'statut': statut,
      'detail': detail,
      'iso_type': isoType,
      'temps_ms': tempsMs,
      'date': DateTime.now().toIso8601String(),
    });
    if (historique.length > 200) historique = historique.sublist(0, 200);
    await _sauver();
    notifyListeners();
  }

  Future<void> vider() async {
    historique = [];
    await _sauver();
    notifyListeners();
  }

  Future<void> _sauver() async {
    final p = await SharedPreferences.getInstance();
    await p.setStringList(
        _cleHistorique, historique.map((e) => jsonEncode(e)).toList());
  }
}

final donnees = Donnees();
