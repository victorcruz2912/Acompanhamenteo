/*
  interface.js: os extras das telas (ADR-0021).

  - botões do topo: tema claro/escuro e tamanho do texto (A− e A+), guardados no navegador;
  - dicas dos gráficos: ao passar o mouse (ou focar) um elemento com data-dica, o texto dele
    aparece num balão;
  - sino de alertas (ADR-0022): fecha ao clicar fora dele ou com Esc. Sem JavaScript ele
    abre e fecha do mesmo jeito, só não fecha sozinho.
  Tudo aqui é um extra: sem JavaScript, os botões ficam escondidos (atributo hidden) e os
  números de cada gráfico continuam escritos na tela e em "Ver os números".
  O texto da dica entra com textContent (nunca como HTML), então não executa nada.
*/
document.addEventListener("DOMContentLoaded", function () {
  var raiz = document.documentElement;

  function guardar(chave, valor) {
    try {
      if (valor === null) { window.localStorage.removeItem(chave); } else { window.localStorage.setItem(chave, valor); }
    } catch (e) { /* sem localStorage: a escolha vale só nesta página */ }
  }

  document.querySelectorAll("[data-ferramentas]").forEach(function (ferramentas) { ferramentas.hidden = false; });

  /* No celular o menu rola de lado: a tela atual começa visível. */
  var telaAtual = document.querySelector('.menu [aria-current="page"]');
  if (telaAtual) {
    var lista = telaAtual.closest("ul");
    if (lista && lista.scrollWidth > lista.clientWidth) { lista.scrollLeft = telaAtual.parentElement.offsetLeft - 16; }
  }

  /* Tema: a página de entrada é escura por padrão; as demais, claras. */
  function temaAtual() {
    return raiz.getAttribute("data-tema") || (document.body.classList.contains("entrada") ? "escuro" : "claro");
  }
  var botaoTema = document.querySelector("[data-alternar-tema]");
  function marcarTema() {
    if (botaoTema) { botaoTema.setAttribute("aria-pressed", temaAtual() === "escuro" ? "true" : "false"); }
  }
  if (botaoTema) {
    marcarTema();
    botaoTema.addEventListener("click", function () {
      var novo = temaAtual() === "escuro" ? "claro" : "escuro";
      raiz.setAttribute("data-tema", novo);
      guardar("tema", novo);
      marcarTema();
    });
  }

  /* Tamanho do texto: quatro níveis (-1 a 2); 0 é o tamanho do navegador. */
  document.querySelectorAll("[data-mudar-fonte]").forEach(function (botao) {
    botao.addEventListener("click", function () {
      var atual = parseInt(raiz.getAttribute("data-fonte") || "0", 10);
      var novo = Math.max(-1, Math.min(2, atual + parseInt(botao.getAttribute("data-mudar-fonte"), 10)));
      if (novo === 0) {
        raiz.removeAttribute("data-fonte");
        guardar("fonte", null);
      } else {
        raiz.setAttribute("data-fonte", String(novo));
        guardar("fonte", String(novo));
      }
    });
  });

  /* Sino de alertas */
  var sino = document.querySelector("[data-sino]");
  if (sino) {
    document.addEventListener("click", function (evento) {
      if (sino.open && !sino.contains(evento.target)) { sino.open = false; }
    });
    document.addEventListener("keydown", function (evento) {
      if (evento.key === "Escape" && sino.open) {
        sino.open = false;
        sino.querySelector("summary").focus();
      }
    });
  }

  /* Dicas dos gráficos */
  var balao = document.createElement("div");
  balao.className = "dica-flutuante";
  balao.setAttribute("role", "tooltip");
  balao.hidden = true;
  document.body.appendChild(balao);

  function mostrar(alvo, x, y) {
    balao.textContent = alvo.getAttribute("data-dica");
    balao.hidden = false;
    var caixa = balao.getBoundingClientRect();
    var esquerda = Math.min(Math.max(8, x - caixa.width / 2), window.innerWidth - caixa.width - 8);
    var topo = y - caixa.height - 14;
    if (topo < 8) { topo = y + 20; }
    balao.style.left = (esquerda + window.scrollX) + "px";
    balao.style.top = (topo + window.scrollY) + "px";
  }
  function esconder() { balao.hidden = true; }
  function alvoDe(elemento) {
    return elemento && elemento.closest ? elemento.closest("[data-dica]") : null;
  }

  document.addEventListener("mousemove", function (evento) {
    var alvo = alvoDe(evento.target);
    if (alvo) { mostrar(alvo, evento.clientX, evento.clientY); } else { esconder(); }
  });
  document.addEventListener("focusin", function (evento) {
    var alvo = alvoDe(evento.target);
    if (!alvo) { return; }
    var caixa = alvo.getBoundingClientRect();
    mostrar(alvo, caixa.left + caixa.width / 2, caixa.top);
  });
  document.addEventListener("focusout", esconder);
  document.addEventListener("scroll", esconder, { passive: true });
  document.addEventListener("keydown", function (evento) { if (evento.key === "Escape") { esconder(); } });
});

/*
  Planilha online (ADR-0026). Com a planilha em uso, a página traz data-verificar-planilha: a cada
  data-intervalo segundos, a tela pergunta ao servidor se a planilha mudou. Se mudou (o servidor já
  importou a versão nova), aparece o aviso e a tela recarrega sozinha, a não ser que a pessoa esteja
  digitando num campo: aí o aviso fica, com o link "Atualizar a tela".
  Sem ninguém mexendo na tela por MINUTOS_SEM_USO, a conferência para (a sessão expira do mesmo jeito).
*/
document.addEventListener("DOMContentLoaded", function () {
  var endereco = document.body.getAttribute("data-verificar-planilha");
  if (!endereco) { return; }
  var segundos = parseInt(document.body.getAttribute("data-intervalo"), 10) || 30;
  var MINUTOS_SEM_USO = 30;
  var aviso = document.getElementById("aviso-de-sincronizacao");
  var ultimoUso = Date.now();
  ["click", "keydown", "scroll", "mousemove", "touchstart"].forEach(function (tipo) {
    document.addEventListener(tipo, function () { ultimoUso = Date.now(); }, { passive: true });
  });

  function digitando() {
    var ativo = document.activeElement;
    return ativo && /^(INPUT|SELECT|TEXTAREA)$/.test(ativo.tagName);
  }

  var temporizador = window.setInterval(function () {
    if (Date.now() - ultimoUso > MINUTOS_SEM_USO * 60 * 1000) { window.clearInterval(temporizador); return; }
    fetch(endereco, { method: "POST", credentials: "same-origin", headers: { "Accept": "application/json" } })
      .then(function (resposta) {
        if (resposta.redirected || !resposta.ok) { window.clearInterval(temporizador); return null; }
        return resposta.json();
      })
      .then(function (dados) {
        if (!dados || dados.situacao !== "atualizada") { return; }
        if (aviso) { aviso.hidden = false; }
        if (!digitando()) { window.setTimeout(function () { window.location.reload(); }, 1500); }
      })
      .catch(function () { /* sem conexão agora: tenta de novo no próximo intervalo */ });
  }, segundos * 1000);
});
