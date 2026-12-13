// Contrôle de la clé ISO 6346, directement dans le téléphone
// (pour la saisie par l'agent, sans passer par le serveur).

final Map<String, int> valeurs = _construireValeurs();

Map<String, int> _construireValeurs() {
  final m = <String, int>{};
  for (var i = 0; i < 10; i++) {
    m['$i'] = i;
  }
  // A = 10, puis on saute les multiples de 11 (11, 22, 33)
  var v = 10;
  for (final c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')) {
    if (v % 11 == 0) v++;
    m[c] = v;
    v++;
  }
  return m;
}

final RegExp format10 = RegExp(r'^[A-Z]{3}[UJZ]\d{6}$');
final RegExp format11 = RegExp(r'^[A-Z]{3}[UJZ]\d{6}\d$');

String nettoyer(String s) => s.toUpperCase().replaceAll(RegExp(r'[^A-Z0-9]'), '');

int calculerCle(String code10) {
  var somme = 0;
  for (var i = 0; i < 10; i++) {
    somme += valeurs[code10[i]]! * (1 << i);
  }
  return (somme % 11) % 10;
}

String formater(String code11) =>
    '${code11.substring(0, 4)} ${code11.substring(4, 10)} ${code11.substring(10)}';

class Verification {
  final String code;
  final bool formatOk;
  final int? cleCalculee;
  final bool valide;
  final String message;
  Verification(this.code, this.formatOk, this.cleCalculee, this.valide, this.message);
}

Verification verifier(String saisie) {
  final c = nettoyer(saisie);
  if (c.length < 10) {
    return Verification(c, false, null, false, 'Encore ${11 - c.length} caractère(s)');
  }
  if (!format10.hasMatch(c.substring(0, 10))) {
    return Verification(c, false, null, false,
        'Format attendu : 3 lettres + U, J ou Z + 6 chiffres + la clé');
  }
  final cle = calculerCle(c.substring(0, 10));
  if (c.length == 10) {
    return Verification(c, true, cle, false, 'La clé devrait être $cle');
  }
  if (c.length > 11 || !format11.hasMatch(c)) {
    return Verification(c, false, cle, false, 'Le numéro doit faire 11 caractères');
  }
  final ok = int.parse(c[10]) == cle;
  return Verification(c, true, cle, ok,
      ok ? 'Clé correcte' : 'Clé incorrecte : clé saisie ${c[10]}, clé calculée $cle');
}
