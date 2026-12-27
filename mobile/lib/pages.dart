import 'dart:convert';

import 'package:flutter/material.dart';

import 'donnees.dart';
import 'iso6346.dart';
import 'style.dart';

AppBar barre(String titre) => AppBar(
      title: Text(titre),
      backgroundColor: bleuNuit,
      foregroundColor: Colors.white,
    );

// ===========================================================================
// Réglages : adresse du serveur
// ===========================================================================
class PageReglages extends StatefulWidget {
  const PageReglages({super.key});

  @override
  State<PageReglages> createState() => _PageReglagesState();
}

class _PageReglagesState extends State<PageReglages> {
  late final TextEditingController ctrl =
      TextEditingController(text: donnees.adresse.replaceFirst('http://', ''));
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
      if (!mounted) return;
      setState(() => message =
          'Connecté ✔  modèle ${info['modele']} · CRNN ${info['crnn'] == true ? 'oui' : 'non'} · '
              '${info['gpu'] == true ? 'GPU' : 'processeur'}');
    } catch (_) {
      if (!mounted) return;
      setState(() => message =
          'Échec ✘  Vérifiez que le serveur est lancé et que le téléphone est sur le même réseau que le PC.');
    } finally {
      if (mounted) setState(() => test = false);
    }
  }

  Future<void> _enregistrer() async {
    await donnees.changerAdresse(Serveur.normaliser(ctrl.text));
    if (mounted) Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: fond,
      appBar: barre('Réglages'),
      body: ListView(padding: const EdgeInsets.all(18), children: [
        Carte(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('Adresse du serveur',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold, color: bleuNuit)),
            const SizedBox(height: 6),
            const Text(
                'C\'est l\'adresse affichée sur le PC par « python src/serveur.py », '
                'par exemple 192.168.1.20:8000',
                style: TextStyle(color: texteSecondaire)),
            const SizedBox(height: 14),
            TextField(
              controller: ctrl,
              keyboardType: TextInputType.url,
              decoration: const InputDecoration(
                  border: OutlineInputBorder(),
                  hintText: '192.168.1.20:8000',
                  prefixIcon: Icon(Icons.computer)),
            ),
            const SizedBox(height: 14),
            Row(children: [
              Expanded(
                  child: OutlinedButton(
                      onPressed: test ? null : _tester, child: const Text('Tester'))),
              const SizedBox(width: 12),
              Expanded(
                  child: FilledButton(
                      style: FilledButton.styleFrom(backgroundColor: bleuNuit),
                      onPressed: _enregistrer,
                      child: const Text('Enregistrer'))),
            ]),
            if (message.isNotEmpty) ...[
              const SizedBox(height: 14),
              Text(message),
            ],
          ]),
        ),
        const SizedBox(height: 16),
        const Carte(
          child: Text(
            'Astuce : le téléphone et le PC doivent être sur le même réseau. '
            'Le plus sûr est de connecter le PC au partage de connexion du téléphone.',
            style: TextStyle(color: texteSecondaire),
          ),
        ),
      ]),
    );
  }
}

// ===========================================================================
// Détail d'une analyse : image annotée, calcul de la clé, lectures
// ===========================================================================
class PageDetail extends StatelessWidget {
  final Map<String, dynamic> resultat;
  const PageDetail({super.key, required this.resultat});

  @override
  Widget build(BuildContext context) {
    final r = resultat;
    final calcul = r['calcul_cle'] as Map<String, dynamic>?;
    final lectures = (r['lectures'] as List?) ?? [];
    final image = r['image_annotee'] as String?;

    return Scaffold(
      backgroundColor: fond,
      appBar: barre('Détail de l\'analyse'),
      body: ListView(padding: const EdgeInsets.all(14), children: [
        if (image != null && image.isNotEmpty)
          Carte(
            padding: const EdgeInsets.all(8),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Padding(
                padding: EdgeInsets.fromLTRB(6, 4, 6, 8),
                child: Text('Ce que le détecteur a trouvé',
                    style: TextStyle(fontWeight: FontWeight.bold, color: bleuNuit)),
              ),
              ClipRRect(
                  borderRadius: BorderRadius.circular(12),
                  child: Image.memory(base64Decode(image))),
              const Padding(
                padding: EdgeInsets.fromLTRB(6, 8, 6, 4),
                child: Text('Vert : numéro validé · Orange : à vérifier · Bleu : code taille/type',
                    style: TextStyle(color: texteSecondaire, fontSize: 12)),
              ),
            ]),
          ),
        const SizedBox(height: 14),
        Carte(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('Pourquoi ce verdict ?',
                style: TextStyle(fontWeight: FontWeight.bold, color: bleuNuit, fontSize: 16)),
            const SizedBox(height: 6),
            Text('${r['raison'] ?? ''}', style: const TextStyle(fontSize: 15)),
          ]),
        ),
        if (calcul != null) ...[
          const SizedBox(height: 14),
          Carte(child: TableauCle(calcul: calcul)),
        ],
        if (lectures.isNotEmpty) ...[
          const SizedBox(height: 14),
          Carte(
            padding: const EdgeInsets.fromLTRB(16, 14, 16, 6),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('Ce que chaque lecteur a lu',
                  style: TextStyle(fontWeight: FontWeight.bold, color: bleuNuit, fontSize: 16)),
              for (final l in lectures)
                ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(l['valide'] == true ? Icons.check_circle : Icons.cancel,
                      color: l['valide'] == true ? vertOk : Colors.red),
                  title: Text('${l['texte']}'.isEmpty ? '(rien lu)' : '${l['texte']}',
                      style: const TextStyle(fontFamily: 'monospace', fontSize: 15)),
                  subtitle: Text('${l['methode']}'),
                ),
            ]),
          ),
        ],
        const SizedBox(height: 20),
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
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('Calcul de la clé de contrôle',
          style: TextStyle(fontWeight: FontWeight.bold, color: bleuNuit, fontSize: 16)),
      SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: DataTable(
          columnSpacing: 22,
          headingRowHeight: 36,
          dataRowMinHeight: 28,
          dataRowMaxHeight: 32,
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
      Text('Clé lue sur le conteneur : ${calcul['cle_lue']}  ${ok ? '✔' : '✘'}',
          style: TextStyle(fontWeight: FontWeight.bold, color: ok ? vertOk : Colors.red)),
    ]);
  }
}

// ===========================================================================
// Saisie à la main (agent), clé recalculée dans le téléphone
// ===========================================================================
class PageSaisie extends StatefulWidget {
  final String initial;
  final bool depuisAnalyse;
  const PageSaisie({super.key, this.initial = '', this.depuisAnalyse = false});

  @override
  State<PageSaisie> createState() => _PageSaisieState();
}

class _PageSaisieState extends State<PageSaisie> {
  late final TextEditingController ctrl = TextEditingController(text: widget.initial);

  @override
  Widget build(BuildContext context) {
    final v = verifier(ctrl.text);
    final couleur = v.valide ? vertOk : (v.formatOk ? orangeVerif : texteSecondaire);
    return Scaffold(
      backgroundColor: fond,
      appBar: barre(widget.depuisAnalyse ? 'Saisie par l\'agent' : 'Vérifier un numéro'),
      body: ListView(padding: const EdgeInsets.all(18), children: [
        Carte(
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            const Text('Tapez le numéro lu sur le conteneur :',
                style: TextStyle(color: bleuNuit, fontSize: 15)),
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
            const SizedBox(height: 14),
            Row(children: [
              Icon(v.valide ? Icons.check_circle : Icons.info_outline, color: couleur),
              const SizedBox(width: 8),
              Expanded(
                  child: Text(v.message,
                      style: TextStyle(
                          fontSize: 17, color: couleur, fontWeight: FontWeight.w600))),
            ]),
            if (v.valide) ...[
              const SizedBox(height: 10),
              Text(formater(v.code),
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                      fontSize: 28, fontWeight: FontWeight.w900, color: bleuNuit)),
              const SizedBox(height: 16),
              SizedBox(
                height: 52,
                child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: vertOk),
                  icon: const Icon(Icons.save),
                  label: const Text('Enregistrer ce conteneur', style: TextStyle(fontSize: 16)),
                  onPressed: () async {
                    await donnees.ajouter(
                        numero: formater(v.code),
                        statut: 'SAISI PAR AGENT',
                        detail: 'Saisi à la main, clé correcte');
                    if (!context.mounted) return;
                    ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('Conteneur enregistré')));
                    Navigator.pop(context);
                  },
                ),
              ),
            ],
          ]),
        ),
      ]),
    );
  }
}

// ===========================================================================
// Onglet Statistiques
// ===========================================================================
class PageStatistiques extends StatelessWidget {
  final VoidCallback onReglages;
  const PageStatistiques({super.key, required this.onReglages});

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      Entete(sousTitre: 'Statistiques', onReglages: onReglages),
      Expanded(
        child: AnimatedBuilder(
          animation: donnees,
          builder: (_, __) {
            final h = donnees.historique;
            final auto = h.where((e) => e['statut'] == 'VALIDE').length;
            final agent = h.where((e) => e['statut'] == 'SAISI PAR AGENT').length;
            final verif = h.where((e) => e['statut'] == 'A VERIFIER').length;
            final aucun = h.where((e) => e['statut'] == 'AUCUN NUMERO DETECTE').length;
            final analyses = h.where((e) => e['statut'] != 'SAISI PAR AGENT').toList();
            final temps = analyses
                .map((e) => (e['temps_ms'] as num?) ?? 0)
                .where((t) => t > 0)
                .toList();
            final moyenne = temps.isEmpty ? 0.0 : temps.reduce((a, b) => a + b) / temps.length / 1000;
            final taux = analyses.isEmpty ? 0.0 : 100 * auto / analyses.length;

            return ListView(padding: const EdgeInsets.all(14), children: [
              Row(children: [
                Expanded(child: _chiffre('Photos analysées', '${analyses.length}', Icons.photo_camera, bleuNuit)),
                const SizedBox(width: 12),
                Expanded(child: _chiffre('Validées seules', '$auto', Icons.check_circle, vertOk)),
              ]),
              const SizedBox(height: 12),
              Row(children: [
                Expanded(child: _chiffre('À vérifier', '$verif', Icons.warning_amber_rounded, orangeVerif)),
                const SizedBox(width: 12),
                Expanded(child: _chiffre('Saisies agent', '$agent', Icons.edit, bleuNuit2)),
              ]),
              const SizedBox(height: 12),
              Carte(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  const Text('Taux de validation automatique',
                      style: TextStyle(color: bleuNuit, fontWeight: FontWeight.bold, fontSize: 16)),
                  const SizedBox(height: 8),
                  Text('${taux.toStringAsFixed(0)} %',
                      style: const TextStyle(
                          color: bleuNuit, fontSize: 40, fontWeight: FontWeight.w900)),
                  const SizedBox(height: 10),
                  ClipRRect(
                    borderRadius: BorderRadius.circular(8),
                    child: SizedBox(
                      height: 16,
                      child: analyses.isEmpty
                          ? Container(color: bleuClair)
                          : Row(children: [
                              if (auto > 0) Expanded(flex: auto, child: Container(color: vertOk)),
                              if (verif > 0) Expanded(flex: verif, child: Container(color: orangeVerif)),
                              if (aucun > 0) Expanded(flex: aucun, child: Container(color: grisAucun)),
                            ]),
                    ),
                  ),
                  const SizedBox(height: 8),
                  const Wrap(spacing: 14, children: [
                    _Legende(vertOk, 'validées'),
                    _Legende(orangeVerif, 'à vérifier'),
                    _Legende(grisAucun, 'aucun numéro'),
                  ]),
                ]),
              ),
              const SizedBox(height: 12),
              _chiffre('Temps moyen par photo', '${moyenne.toStringAsFixed(1)} s',
                  Icons.timer_outlined, bleuNuit),
              const SizedBox(height: 12),
              const Carte(
                child: Text(
                  'Sur nos 321 photos de test, le système valide seul 62 % des conteneurs, '
                  'et 99,5 % des numéros qu\'il accepte sont justes.',
                  style: TextStyle(color: texteSecondaire),
                ),
              ),
            ]);
          },
        ),
      ),
    ]);
  }

  Widget _chiffre(String titre, String valeur, IconData icone, Color couleur) {
    return Carte(
      child: Row(children: [
        Icon(icone, color: couleur, size: 34),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(valeur,
                style: TextStyle(color: couleur, fontSize: 28, fontWeight: FontWeight.w900)),
            Text(titre, style: const TextStyle(color: texteSecondaire, fontSize: 13)),
          ]),
        ),
      ]),
    );
  }
}

class _Legende extends StatelessWidget {
  final Color couleur;
  final String texte;
  const _Legende(this.couleur, this.texte);

  @override
  Widget build(BuildContext context) => Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(Icons.circle, size: 10, color: couleur),
        const SizedBox(width: 4),
        Text(texte, style: const TextStyle(fontSize: 13, color: texteSecondaire)),
      ]);
}

// ===========================================================================
// Onglet Historique
// ===========================================================================
class PageHistorique extends StatefulWidget {
  final VoidCallback onReglages;
  const PageHistorique({super.key, required this.onReglages});

  @override
  State<PageHistorique> createState() => _PageHistoriqueState();
}

class _PageHistoriqueState extends State<PageHistorique> {
  String filtre = 'tous';

  Future<void> _vider() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Vider l\'historique ?'),
        content: const Text('Tous les conteneurs scannés seront effacés du téléphone.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Annuler')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Vider')),
        ],
      ),
    );
    if (ok == true) await donnees.vider();
  }

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      Entete(sousTitre: 'Historique des scans', onReglages: widget.onReglages),
      Padding(
        padding: const EdgeInsets.fromLTRB(14, 12, 6, 0),
        child: Row(children: [
          Expanded(
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(children: [
                _chip('tous', 'Tous'),
                _chip('ok', 'Validés'),
                _chip('verif', 'À vérifier'),
              ]),
            ),
          ),
          IconButton(
              tooltip: 'Vider',
              icon: const Icon(Icons.delete_outline, color: bleuNuit),
              onPressed: _vider),
        ]),
      ),
      Expanded(
        child: AnimatedBuilder(
          animation: donnees,
          builder: (_, __) {
            final liste = donnees.historique.where((e) {
              final s = e['statut'];
              if (filtre == 'ok') return s == 'VALIDE' || s == 'SAISI PAR AGENT';
              if (filtre == 'verif') return s == 'A VERIFIER' || s == 'AUCUN NUMERO DETECTE';
              return true;
            }).toList();
            if (liste.isEmpty) {
              return const Center(
                  child: Text('Aucun conteneur ici pour le moment',
                      style: TextStyle(color: texteSecondaire)));
            }
            return ListView.separated(
              padding: const EdgeInsets.all(14),
              itemCount: liste.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (_, i) {
                final e = liste[i];
                final statut = '${e['statut']}';
                final numero = '${e['numero']}';
                final isoType = '${e['iso_type'] ?? ''}';
                return Carte(
                  padding: const EdgeInsets.all(12),
                  child: Row(children: [
                    Container(
                      width: 6,
                      height: 52,
                      decoration: BoxDecoration(
                          color: couleurStatut(statut),
                          borderRadius: BorderRadius.circular(4)),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(numero.isEmpty ? '—' : numero,
                            style: const TextStyle(
                                color: bleuNuit, fontSize: 18, fontWeight: FontWeight.w800)),
                        Text(isoType.isEmpty ? libelleStatut(statut) : '${libelleStatut(statut)} · $isoType',
                            style: TextStyle(
                                color: couleurStatut(statut), fontWeight: FontWeight.w600)),
                        Text('${e['detail']}',
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(color: texteSecondaire, fontSize: 12)),
                      ]),
                    ),
                    Text(dateCourte('${e['date']}').replaceFirst(' – ', '\n'),
                        textAlign: TextAlign.right,
                        style: const TextStyle(color: texteSecondaire, fontSize: 12)),
                  ]),
                );
              },
            );
          },
        ),
      ),
    ]);
  }

  Widget _chip(String valeur, String texte) => Padding(
        padding: const EdgeInsets.only(right: 8),
        child: ChoiceChip(
          label: Text(texte),
          selected: filtre == valeur,
          selectedColor: or,
          onSelected: (_) => setState(() => filtre = valeur),
        ),
      );
}

// ===========================================================================
// Onglet À propos
// ===========================================================================
class PageAPropos extends StatelessWidget {
  final VoidCallback onReglages;
  const PageAPropos({super.key, required this.onReglages});

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      Entete(sousTitre: 'À propos', onReglages: onReglages),
      Expanded(
        child: ListView(padding: const EdgeInsets.all(14), children: [
          Carte(
            child: Column(children: [
              ClipRRect(
                borderRadius: BorderRadius.circular(22),
                child: Image.asset('assets/icon/logo_petit.png', width: 130, height: 130),
              ),
              const SizedBox(height: 12),
              const Text('Lecteur de Conteneurs ISO 6346',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: bleuNuit, fontSize: 19, fontWeight: FontWeight.w800)),
              const SizedBox(height: 4),
              const Text('Version 1.1',
                  style: TextStyle(color: texteSecondaire)),
              const SizedBox(height: 10),
              const Text(
                'Cette application lit le numéro d\'un conteneur sur une photo, '
                'vérifie la clé de contrôle de la norme ISO 6346, puis valide le numéro '
                'ou le confie à un agent quand le système n\'est pas sûr.',
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 15),
              ),
            ]),
          ),
          const SizedBox(height: 14),
          const Carte(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Comment ça marche',
                  style: TextStyle(color: bleuNuit, fontSize: 17, fontWeight: FontWeight.bold)),
              SizedBox(height: 8),
              _Etape(Icons.center_focus_strong, '1. Trouver',
                  'YOLO11 repère le numéro et le code taille/type sur la photo.'),
              _Etape(Icons.text_fields, '2. Lire',
                  'EasyOCR et notre modèle CRNN lisent les 11 caractères.'),
              _Etape(Icons.verified, '3. Vérifier',
                  'La clé ISO 6346 est recalculée. Si elle est fausse ou si les lecteurs ne sont pas d\'accord, un agent vérifie.'),
            ]),
          ),
          const SizedBox(height: 14),
          const Carte(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('La clé de contrôle',
                  style: TextStyle(color: bleuNuit, fontSize: 17, fontWeight: FontWeight.bold)),
              SizedBox(height: 6),
              Text(
                'Chaque caractère reçoit une valeur (A = 10, B = 12…, on saute 11, 22 et 33), '
                'multipliée par un poids (1, 2, 4… 512). La somme est divisée par 11 : '
                'le reste, ramené à un chiffre, donne la clé.',
                style: TextStyle(fontSize: 15),
              ),
            ]),
          ),
          const SizedBox(height: 14),
          const Carte(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('Projet',
                  style: TextStyle(color: bleuNuit, fontSize: 17, fontWeight: FontWeight.bold)),
              SizedBox(height: 6),
              Text('Ali · Samira · Loukman', style: TextStyle(fontSize: 15)),
              Text('M2 IA et modélisation de données — module IA sectorielle',
                  style: TextStyle(color: texteSecondaire)),
            ]),
          ),
          const SizedBox(height: 14),
          OutlinedButton.icon(
            icon: const Icon(Icons.settings),
            label: const Text('Réglages du serveur'),
            onPressed: onReglages,
          ),
        ]),
      ),
    ]);
  }
}

class _Etape extends StatelessWidget {
  final IconData icone;
  final String titre;
  final String texte;
  const _Etape(this.icone, this.titre, this.texte);

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Container(
            padding: const EdgeInsets.all(8),
            decoration: const BoxDecoration(color: bleuClair, shape: BoxShape.circle),
            child: Icon(icone, color: bleuNuit, size: 22),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(titre,
                  style: const TextStyle(color: bleuNuit, fontWeight: FontWeight.bold)),
              Text(texte, style: const TextStyle(fontSize: 14)),
            ]),
          ),
        ]),
      );
}
