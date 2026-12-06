/* « C'est mon compte » : reconnaissance locale, pas une connexion. Lu dans <head> avant la première
   peinture, pour qu'aucun bouton ne saute au chargement. Même règle que web/lib/moi.mjs (test de
   concordance dans web/tests/moi.test.mjs). La valeur mémorisée est revalidée et ne sert qu'à écrire une
   règle CSS de sélection ; elle n'est jamais insérée dans le HTML. Rien n'est envoyé nulle part. */
(function () {
  var CLE = 'bigcall:compte'
  var MOTIF = /^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/
  function regle(compte) {
    if (typeof compte !== 'string' || !MOTIF.test(compte)) return null
    var dans = '[data-participants~="' + compte + '"]'
    return dans + ' .si-pas-moi{display:none!important}' + dans + ' .si-moi[data-pour="' + compte + '"]{display:contents}'
  }
  function lire() {
    try {
      var v = window.localStorage.getItem(CLE)
      return regle(v) ? v : null
    } catch {
      return null
    }
  }
  function appliquer() {
    var style = document.getElementById('moi-regle')
    if (!style) {
      style = document.createElement('style')
      style.id = 'moi-regle'
      document.head.appendChild(style)
    }
    var compte = lire()
    style.textContent = compte ? regle(compte) : ''
  }
  document.documentElement.setAttribute('data-js', '')
  window.bigCallMoi = { cle: CLE, regle: regle, lire: lire, appliquer: appliquer }
  window.addEventListener('storage', appliquer)
  appliquer()
})()
