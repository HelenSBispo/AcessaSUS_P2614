// Tela de avaliação (UC-02 passo 5 / UC-03).
// 1) Mostra só os campos que se aplicam ao resultado escolhido (sem JS, tudo fica visível).
// 2) Prévia acessível da severidade: o cálculo é feito no servidor (ADR-06, fonte única da regra).
(function () {
  var script = document.currentScript || document.querySelector('script[data-url]');
  var url = script && script.getAttribute('data-url');
  var impacto = document.getElementById('id_impacto');
  var alcance = document.getElementById('id_alcance');
  var saida = document.getElementById('previa-severidade');
  var blocoNc = document.getElementById('bloco-nc');
  var blocoJust = document.getElementById('bloco-justificativa');
  var radios = document.querySelectorAll('input[name="status"]');

  function statusAtual() {
    for (var i = 0; i < radios.length; i++) { if (radios[i].checked) { return radios[i].value; } }
    return '';
  }
  function alternarBlocos() {
    var s = statusAtual();
    if (blocoNc) { blocoNc.hidden = s !== '' && s !== 'NAO_CONFORME'; }
    if (blocoJust) { blocoJust.hidden = s !== '' && s !== 'NAO_APLICAVEL'; }
  }
  for (var i = 0; i < radios.length; i++) { radios[i].addEventListener('change', alternarBlocos); }
  alternarBlocos();

  function marcarCelula() {
    var celulas = document.querySelectorAll('#matriz-severidade td[data-impacto]');
    for (var j = 0; j < celulas.length; j++) {
      var c = celulas[j];
      c.classList.toggle('atual', c.getAttribute('data-impacto') === impacto.value && c.getAttribute('data-alcance') === alcance.value);
    }
  }
  function mostrar(rotulo, nivel, detalhe) {
    saida.textContent = '';
    var p1 = document.createElement('p'); p1.textContent = rotulo;
    var n = document.createElement('span'); n.className = 'nivel'; n.textContent = nivel;
    var p2 = document.createElement('p'); p2.textContent = detalhe;
    saida.appendChild(p1); saida.appendChild(n); saida.appendChild(p2);
  }
  function atualizar() {
    if (!url || !impacto || !alcance || !saida) { return; }
    marcarCelula();
    if (!impacto.value || !alcance.value) { return; }
    fetch(url + '?impacto=' + encodeURIComponent(impacto.value) + '&alcance=' + encodeURIComponent(alcance.value), { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (d) { mostrar('Severidade calculada', d.rotulo, 'Pontuação ' + d.pontuacao + '. Será gravada ao salvar a avaliação.'); }
      });
  }
  if (impacto && alcance) {
    impacto.addEventListener('change', atualizar);
    alcance.addEventListener('change', atualizar);
  }
})();
