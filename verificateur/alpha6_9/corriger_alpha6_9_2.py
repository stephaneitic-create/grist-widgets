# -*- coding: utf-8 -*-
"""corriger_alpha6_9_2.py : correctif rejouable du Vérificateur SOFIA, pré-alpha6.9.1 -> pré-alpha6.9.2, 11/12/2026.

Usage :
    python corriger_alpha6_9_2.py index_691.html index.html [--version 3.2.0-pre-alpha6.9.2] [--verifier]

Entrée attendue : la 3.2.0-pre-alpha6.9.1 produite par corriger_alpha6_9_1.py (empreinte normalisée dans EMPREINTE_691).

Origine : démonstration du 11/12 et sondage BBB de l'équipe (10 participants : 9 pour la suppression des décisions
groupées, 1 abstention). Audit bénéfices/risques du 11/12.

  C39 Boutons « Tous Oui », « Tous Non », « Tous en attente » retirés de la vue Module, avec le réglage « Confirmer les
      décisions groupées ». Raisons : un Oui de passage part dans Grist en moins d'une seconde, compte dans les heures
      attribuées vues par les collègues et peut figer chez eux un motif « Heures déjà attribuées » erroné ; un Non groupé
      pose des motifs que personne n'a vus ; « Tous en attente » efface aussi les décisions des collègues du module.
      La fonction interne de décision groupée et ses garde-fous restent (socle de C40).
  C40 « Revenir sur mes décisions » (vue Module) : remet en attente les seules décisions Oui / Non dont l'auteur est le
      décisionnaire du poste, sur ce module et ce groupe, pour une période choisie (toute la campagne, aujourd'hui,
      4 dernières heures, dernière heure), après aperçu nominatif. Point de restauration, une entrée Ctrl+Z, file Grist
      et conflits comme toute décision. Remet « En attente », pas l'état d'avant la session (étape 2, plus tard :
      valeur précédente lue dans Decisions_journal).
  C41 Retour à un point de restauration avec les décisions partagées : avertissement. La restauration ne vaut que pour
      le poste ; à la synchronisation suivante, les décisions de Grist reprennent leur place.
  C42 Sélection automatique sur un module fermé dans SOFIA : avec l'option « Passent à Non », les candidats en attente
      passent à Non (motif « Formation fermée ou annulée », présumé par C37). Toujours aucun Oui. Remplace l'usage
      légitime de « Tous Non ». Libellé du bouton Appliquer sans « 0 Oui sur 0 module » quand seuls des Non s'appliquent.
      Bandeau du module fermé mis à jour.
      Hors champ (6.10, inchangé) : Oui déjà pris avant la fermeture, Oui d'un collègue reçus de Grist.

Règles du correctif : celles de corriger_alpha6_4.py, 6.8 et 6.9.1.
"""
import argparse, hashlib, os, re, shutil, subprocess, sys, tempfile

VERSION_DEFAUT = '3.2.0-pre-alpha6.9.2'
EMPREINTE_691 = '207745FA1FE8E5EC'
MARQUEUR = 'v3.2.0-pre-alpha6.9.2 (C39)'

REVERT_MINE = r"""  /** v3.2.0-pre-alpha6.9.2 (C40) : « Revenir sur mes décisions ». Remet en attente, sur ce module et ce groupe, les seules
   *  décisions Oui / Non dont l'auteur est le décisionnaire de ce poste, pour la période choisie, après aperçu nominatif.
   *  Remplace « Tous en attente » (C39), qui effaçait aussi les décisions des collègues. Passe par la décision groupée :
   *  point de restauration, une seule entrée Ctrl+Z, file Grist et conflits signalés comme pour toute décision.
   *  Une décision reprise de Grist porte comme auteur la colonne Auteur : si elle diffère du décisionnaire, elle n'est pas
   *  comptée (prudence : on ne touche jamais une décision dont on n'est pas sûr d'être l'auteur). */
  function revertMine(m) {
    var me = String(S().settings.decideur || '').trim();
    if (!me) { ui.toast('Décisionnaire non renseigné (en haut à droite) : il sert à reconnaître tes décisions', 'warn', 6000); return; }
    var nk = function (s) { return SV.norm ? SV.norm(String(s || '')) : String(s || '').trim().toLowerCase(); };
    var meN = nk(me), seen = {}, mine = [], autres = 0;
    m.candidates.forEach(function (c) {
      if (seen[c.personKey]) return;
      seen[c.personKey] = true;
      var d = SV.store.getDecision(c.personKey, m.code);
      if (!d || (d.value !== 'Oui' && d.value !== 'Non')) return;
      if (nk(d.decideur) === meN) mine.push({ c: c, d: d }); else autres++;
    });
    if (!mine.length) { ui.toast('Aucune décision Oui ou Non de « ' + esc(me) + ' » sur ce module', 'info', 5000); return; }
    var now = Date.now(), minuit = new Date();
    minuit.setHours(0, 0, 0, 0);
    var periodes = [['jour', 'Aujourd\'hui (depuis 00 h 00)', minuit.getTime()], ['4h', 'Les 4 dernières heures', now - 4 * 3600000],
      ['1h', 'La dernière heure', now - 3600000], ['tout', 'Toute la campagne', 0]];
    var choix = 'jour';
    var liste = function () { var p = periodes.filter(function (x) { return x[0] === choix; })[0]; return mine.filter(function (x) { return (x.d.ts || 0) >= p[2]; }); };
    var nom = function (c) { return (c.nomAff || c.nom2 || '') + ' ' + (c.prenomAff || c.prenom2 || ''); };
    var corps = function () {
      var l = liste();
      if (!l.length) return '<p class="muted">Aucune de tes décisions sur cette période.</p>';
      return '<p><b>' + ui.plural(l.length, 'décision') + '</b> repasser' + (l.length > 1 ? 'ont' : 'a') + ' « En attente » :</p><ul style="margin:6px 0 6px 18px;max-height:260px;overflow:auto">' +
        l.slice(0, 60).map(function (x) {
          return '<li>' + esc(nom(x.c)) + ' : <b>' + esc(x.d.value) + '</b>' + (x.d.value === 'Non' && x.d.motif && SV.motifLibelle ? ' (' + esc(SV.motifLibelle(x.d.motif)) + ')' : '') + ' <span class="muted">· ' + esc(ui.fmtWhen(x.d.ts)) + '</span></li>';
        }).join('') + (l.length > 60 ? '<li>… et ' + (l.length - 60) + ' autre(s)</li>' : '') + '</ul>';
    };
    var html = '<p>Remet « En attente » les décisions Oui et Non prises par <b>' + esc(me) + '</b> sur le module <b>' + esc(m.code) + '</b>' + (m.groupe ? ' (groupe ' + esc(m.groupe) + ')' : '') + '. ' +
      (autres ? ui.plural(autres, 'décision') + ' d\'autres auteurs (collègues, consolidé) ' + (autres > 1 ? 'restent' : 'reste') + ' telle' + (autres > 1 ? 's' : '') + ' quelle' + (autres > 1 ? 's' : '') + '.' : '') + '</p>' +
      '<div class="field"><label for="revert-periode">Période</label><select id="revert-periode">' +
      periodes.map(function (p) { return '<option value="' + p[0] + '"' + (p[0] === choix ? ' selected' : '') + '>' + esc(p[1]) + '</option>'; }).join('') + '</select></div>' +
      '<div id="revert-liste">' + corps() + '</div>' +
      '<p class="muted">Les décisions repassent en attente : ce n\'est pas forcément l\'état d\'avant ta session. Elles partent dans Grist comme toute décision ; si un collègue en a modifié une entre-temps, le bandeau de conflit le signale. Ctrl+Z annule le tout tant que la page n\'est pas rechargée.</p>';
    return ui.modal({ title: 'Revenir sur mes décisions', html: html, wide: true,
      buttons: [{ label: 'Annuler', value: null, cls: 'btn-neutral' }, { label: 'Remettre en attente', cls: 'btn-danger', value: function () { return liste(); } }],
      after: function (back) {
        var sel = back.querySelector('#revert-periode'), zone = back.querySelector('#revert-liste'), btn = back.querySelector('[data-modal-btn="1"]');
        var maj = function () { var n = liste().length; if (zone) zone.innerHTML = corps(); if (btn) { btn.disabled = !n; btn.textContent = n ? 'Remettre en attente (' + n + ')' : 'Rien à remettre'; } };
        if (sel) sel.addEventListener('change', function () { choix = sel.value; maj(); });
        maj();
      } }).then(function (l) {
      if (!l || !l.length) return;
      SV.log('Revenir sur mes décisions : ' + l.length + ' décision(s) de ' + me + ' remise(s) en attente (' + m.code + (m.groupe ? ' grp ' + m.groupe : '') + ', période : ' + choix + ')', 'info');
      return SV.store.setDecisionsBulk(m.id, l.map(function (x) { return x.c.personKey; }), 'En attente').then(function (n) {
        ui.toast(ui.plural(n, 'décision') + ' remise' + (n > 1 ? 's' : '') + ' en attente. Ctrl+Z pour annuler', 'ok', 5000);
      });
    });
  }
"""

PATCHES = [
    ("Version de l'application (page et worker)",
     "g.SV.VERSION = g.SV.VERSION || '3.2.0-pre-alpha6.9.1';",
     "g.SV.VERSION = g.SV.VERSION || '@@VERSION@@';", 2),
    ('Titre de la page',
     '<title>Vérificateur SOFIA v3.2.0-pre-alpha6.9.1 — EAFC Créteil</title>',
     '<title>Vérificateur SOFIA v@@VERSION@@ — EAFC Créteil</title>', 1),
    ('Étiquette de version de la barre',
     'title="Version 3.2.0-pre-alpha6.9.1 · traitement 100 % local, aucune connexion requise">v3.2.0-pre-alpha6.9.1 · 100 % local</span>',
     'title="Version @@VERSION@@ · traitement 100 % local, aucune connexion requise">v@@VERSION@@ · 100 % local</span>', 1),

    ('C39/C40 : barre des décisions groupées remplacée par « Revenir sur mes décisions »',
     "      '<div class=\"bulk-actions\"><span class=\"muted\">Pour les <b id=\"mod-shown-n\">' + local.rows.length + '</b> lignes affichées :</span>' +\n"
     "      '<button type=\"button\" class=\"btn btn-sm btn-ok\" data-action=\"bulk\" data-value=\"Oui\">Tous Oui</button>' +\n"
     "      '<button type=\"button\" class=\"btn btn-sm btn-ko\" data-action=\"bulk\" data-value=\"Non\">Tous Non</button>' +\n"
     "      '<button type=\"button\" class=\"btn btn-sm btn-neutral\" data-action=\"bulk\" data-value=\"En attente\">Tous en attente</button></div></div>';\n",
     "      // v3.2.0-pre-alpha6.9.2 (C39) : « Tous Oui », « Tous Non », « Tous en attente » retirés (sondage d'équipe du 11/12) ; C40 : « Revenir sur mes décisions »\n"
     "      '<div class=\"bulk-actions\"><button type=\"button\" class=\"btn btn-sm btn-neutral\" data-action=\"revert-mine\" title=\"Remettre en attente mes décisions Oui et Non sur ce module, après aperçu\">Revenir sur mes décisions…</button></div></div>';\n", 1),
    ('C40 : action de la vue Module',
     "        case 'bulk': bulk(m, el.dataset.value); return true;\n",
     "        case 'revert-mine': revertMine(m); return true; // v3.2.0-pre-alpha6.9.2 (C40)\n", 1),
    ('C39/C40 : fonction bulk de la vue Module remplacée par revertMine',
     "  function bulk(m, value) {\n"
     "    var rows = local.rows;\n"
     "    if (!rows.length) { ui.toast('Aucune ligne affichée', 'warn'); return; }\n"
     "    var apply = function () {\n"
     "      SV.store.setDecisionsBulk(m.id, rows.map(function (c) { return c.personKey; }), value).then(function (n) { ui.toast(n + ' décision(s) modifiée(s) — Ctrl+Z pour annuler', 'ok'); });\n"
     "    };\n"
     "    if (S().settings.confirmBulk === false || rows.length <= 10) { apply(); return; }\n"
     "    ui.confirm('Appliquer la décision « ' + value + ' » aux ' + rows.length + ' candidats actuellement affichés du module ' + (m.code || '') + ' ?', { ok: 'Appliquer', title: 'Décision groupée' })\n"
     "      .then(function (ok) { if (ok) apply(); });\n"
     "  }\n",
     REVERT_MINE, 1),
    ('C39 : réglage « Confirmer les décisions groupées » retiré',
     "        prefRow('Confirmer les décisions groupées', 'Demande une confirmation au-delà de 10 lignes', ui.switchBtn('confirmBulk', s.confirmBulk !== false)) +\n",
     "", 1),
    ('C39 : libellé des points de restauration',
     "juste avant chaque action groupée (décision groupée, sélection automatique,",
     "juste avant chaque action groupée (retour sur mes décisions, sélection automatique,", 1),
    ('C39 : en-tête des garde-fous',
     "« Oui à tous » : une seule confirmation.",
     "« Oui à tous » : une seule confirmation (bouton retiré en pré-alpha6.9.2, C39 ; la fonction reste, socle de C40).", 1),
    ('C39 : conseil de la confirmation groupée',
     "Pour les écarter, filtre la liste (≤ 24 h) avant « Oui à tous ».",
     "Pour les écarter, annule et décide-les un par un.", 1),

    ('C41 : avertissement au retour à un point de restauration (décisions partagées)',
     "Un point de l\\'état actuel est pris juste avant, pour pouvoir revenir en arrière.', { ok: 'Revenir à ce point'",
     "Un point de l\\'état actuel est pris juste avant, pour pouvoir revenir en arrière.' +\n"
     "            (SV.gristDecisions && SV.gristDecisions.isOn() ? ' Décisions partagées actives : ce retour ne vaut que pour ce poste. À la synchronisation suivante, les décisions déjà enregistrées dans Grist reprendront leur place. Pour défaire tes propres décisions sur un module, utilise plutôt « Revenir sur mes décisions » dans la vue Module.' : ''), // v3.2.0-pre-alpha6.9.2 (C41)\n"
     "            { ok: 'Revenir à ce point'", 1),

    ('C42 : sélection automatique, module fermé (page et worker)',
     "      if (capacities && typeof capacities.closedOf === 'function' && capacities.closedOf(m)) { // v3.2.0-pre-alpha6.9 (C37) : module fermé dans SOFIA, aucune décision proposée\n"
     "        r.ferme = true; r.alreadyOui = cands.filter(function (x) { return dv(x.c) === 'Oui'; }).length; report.push(r); return;\n"
     "      }\n",
     "      if (capacities && typeof capacities.closedOf === 'function' && capacities.closedOf(m)) { // v3.2.0-pre-alpha6.9 (C37) : module fermé dans SOFIA, aucun Oui proposé\n"
     "        r.ferme = true; r.alreadyOui = cands.filter(function (x) { return dv(x.c) === 'Oui'; }).length;\n"
     "        // v3.2.0-pre-alpha6.9.2 (C42) : option « Passent à Non » : les candidats en attente passent à Non (motif « Formation fermée ou annulée », C37)\n"
     "        if (opts.othersToNon) cands.forEach(function (x) { var v = dv(x.c); if (v === 'Oui') return; if (v === 'Non') { r.alreadyNon++; return; } push(x.c, code, m.id, 'Non'); r.setNon++; });\n"
     "        report.push(r); return;\n"
     "      }\n", 2),
    ('C42 : aperçu de la sélection automatique, module fermé',
     "(r.ferme ? '<span class=\"t-ko b\">module fermé dans SOFIA</span>' : full",
     "(r.ferme ? '<span class=\"t-ko b\">module fermé dans SOFIA</span>' + (r.setNon ? ' · ' + r.setNon + ' Non, formation fermée' : ' · « Passent à Non » pour les refuser') : full", 1),
    ('C42 : libellé du bouton Appliquer',
     "    return 'Appliquer · ' + c.sel + ' Oui sur ' + ui.plural(c.mods, 'module') + (c.non ? ' · ' + c.non + ' Non' : '') + (c.reset ? ' · ' + c.reset + ' remis en attente' : '');\n",
     "    // v3.2.0-pre-alpha6.9.2 (C42) : pas de « 0 Oui sur 0 module » quand seuls des Non s'appliquent (module fermé)\n"
     "    var parts = [];\n"
     "    if (c.sel || !c.non) parts.push(c.sel + ' Oui sur ' + ui.plural(c.mods, 'module'));\n"
     "    if (c.non) parts.push(c.non + ' Non');\n"
     "    if (c.reset) parts.push(c.reset + ' remis en attente');\n"
     "    return 'Appliquer · ' + parts.join(' · ');\n", 1),
    ('C42 : bandeau du module fermé',
     "aucun Oui n\\'est possible sur ce module (sélection automatique, clic ou « Oui à tous »).</span></div>';",
     "aucun Oui n\\'est possible sur ce module. Pour refuser d\\'un coup les candidats en attente : sélection automatique, option « Passent à Non ».</span></div>';", 1),
]


def empreinte(texte_lf):
    return hashlib.sha256(texte_lf.encode('utf-8')).hexdigest()[:16].upper()


def controle_syntaxe(html):
    """node --check sur le script de la page et sur le script du worker ; None si Node.js est absent."""
    node = shutil.which('node')
    if not node:
        return None
    blocs = []
    m = re.search(r'<script id="worker-src" type="text/plain">(.*?)</script>', html, re.S)
    if m:
        blocs.append(('worker', m.group(1)))
    scripts = re.findall(r'<script>(.*?)</script>', html, re.S)
    if scripts:
        blocs.append(('page', scripts[-1]))
    erreurs = []
    for nom, code in blocs:
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
            f.write(code)
            chemin = f.name
        try:
            r = subprocess.run([node, '--check', chemin], capture_output=True, text=True)
            if r.returncode != 0:
                erreurs.append('%s : %s' % (nom, (r.stderr or r.stdout).strip()[:800]))
        finally:
            os.unlink(chemin)
    return erreurs


def corriger(html, version):
    if MARQUEUR in html:
        raise SystemExit('Refusé : ce fichier est déjà corrigé (marqueur pré-alpha6.9.2 présent).')
    e = empreinte(html)
    if e != EMPREINTE_691:
        raise SystemExit('Refusé : empreinte normalisée %s, %s attendue (3.2.0-pre-alpha6.9.1 produite par corriger_alpha6_9_1.py).' % (e, EMPREINTE_691))
    ecarts = []
    for i, (lib, avant, apres, n) in enumerate(PATCHES, 1):
        trouve = html.count(avant)
        if trouve != n:
            ecarts.append('  %2d. %s : %d occurrence(s) trouvée(s), %d attendue(s)\n      texte cherché : %r' % (i, lib, trouve, n, avant[:160]))
        # régression C27 : si le texte posé finit par un commentaire « // » (sans fin de ligne), la suite doit être une fin de ligne
        if re.search(r'(^|\s)// [^\n]*\Z', apres):
            if any(html[p.end():p.end() + 1] != '\n' for p in re.finditer(re.escape(avant), html)):
                ecarts.append('  %2d. %s : du code suivrait un commentaire « // »' % (i, lib))
    if ecarts:
        raise SystemExit('Structure différente de la pré-alpha6.9.1 attendue, rien n\'est écrit :\n' + '\n'.join(ecarts))
    for lib, avant, apres, n in PATCHES:
        html = html.replace(avant, apres.replace('@@VERSION@@', version))
    return html


def main():
    ap = argparse.ArgumentParser(description='Vérificateur SOFIA : pré-alpha6.9.1 -> pré-alpha6.9.2')
    ap.add_argument('entree')
    ap.add_argument('sortie', nargs='?')
    ap.add_argument('--version', default=VERSION_DEFAUT)
    ap.add_argument('--verifier', action='store_true', help='contrôler sans écrire')
    a = ap.parse_args()
    with open(a.entree, 'rb') as f:
        brut = f.read()
    html = brut.decode('utf-8')
    crlf = '\r\n' in html
    if crlf:
        html = html.replace('\r\n', '\n')
    out = corriger(html, a.version)
    syn = controle_syntaxe(out)
    if syn:
        raise SystemExit('Syntaxe JavaScript en erreur après correction, rien n\'est écrit :\n' + '\n'.join(syn))
    print('OK : %d modifications appliquées.' % len(PATCHES))
    print('Syntaxe : ' + ('contrôlée par Node.js (page et worker)' if syn == [] else 'non contrôlée (Node.js absent)'))
    print('Entrée : %s (%d octets, empreinte normalisée %s)' % (a.entree, len(brut), EMPREINTE_691))
    print('Sortie : empreinte normalisée %s' % empreinte(out))
    if crlf:
        out = out.replace('\n', '\r\n')
    data = out.encode('utf-8')
    if a.verifier or not a.sortie:
        print('Contrôle seul : rien n\'est écrit.' if a.verifier else 'Aucun fichier de sortie indiqué : rien n\'est écrit.')
        return
    with open(a.sortie, 'wb') as f:
        f.write(data)
    print('Sortie : %s (%d octets), version %s' % (a.sortie, len(data), a.version))


if __name__ == '__main__':
    main()
