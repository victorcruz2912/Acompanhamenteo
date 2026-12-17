/*
  preferencias.js: aplica o tema (claro ou escuro) e o tamanho do texto escolhidos antes
  (ADR-0021). Roda no <head>, ANTES de a página aparecer, para a tela não piscar com o tema
  errado. As escolhas ficam só neste navegador (localStorage), e não no servidor.
  Fica num arquivo separado porque a política de conteúdo (ADR-0018) bloqueia scripts
  escritos dentro do HTML.
*/
(function () {
  try {
    var raiz = document.documentElement;
    var tema = window.localStorage.getItem("tema");
    var fonte = window.localStorage.getItem("fonte");
    if (tema === "claro" || tema === "escuro") {
      raiz.setAttribute("data-tema", tema);
    }
    if (fonte === "-1" || fonte === "1" || fonte === "2") {
      raiz.setAttribute("data-fonte", fonte);
    }
  } catch (e) {
    /* navegador sem localStorage: ficam o tema e o tamanho padrão */
  }
})();
