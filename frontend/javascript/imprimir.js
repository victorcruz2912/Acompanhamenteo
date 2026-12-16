/*
  imprimir.js: liga os botões "Imprimir" (ADR-0019).

  Os botões começam escondidos (atributo hidden) e só aparecem se o JavaScript estiver
  ligado: sem ele, um botão que não faz nada só confundiria. Sem JavaScript, o atalho
  Ctrl+P do navegador continua funcionando, com o mesmo resultado.
  Fica num arquivo separado porque a política de conteúdo (ADR-0018) bloqueia scripts
  escritos dentro do HTML.
*/
document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("[data-imprimir]").forEach(function (botao) {
    botao.hidden = false;
    botao.addEventListener("click", function () { window.print(); });
  });
});
