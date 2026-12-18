/*
  imprimir.js: a impressão do relatório (ADR-0019 e ADR-0027).

  1. Liga os botões "Imprimir". Eles começam escondidos (atributo hidden) e só aparecem se o
     JavaScript estiver ligado: sem ele, um botão que não faz nada só confundiria. Sem
     JavaScript, o atalho Ctrl+P do navegador continua funcionando, com o mesmo resultado.
  2. O botão "Imprimir relatório" da tela Relatório abre a página do relatório numa nova aba,
     marcada com data-imprimir-ao-abrir: a janela de impressão abre sozinha, depois que a página
     carregou o estilo e as fontes (evento "load"), para o papel sair completo.
  3. Na tela Relatório, o PDF é baixado sem trocar de página. Por isso, ao enviar o formulário, o
     motivo de um pedido recusado antes (no topo) sai da tela: senão, depois de corrigir e baixar,
     pareceria que o novo pedido também falhou.
  Fica num arquivo separado porque a política de conteúdo (ADR-0018) bloqueia scripts
  escritos dentro do HTML.
*/
document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("[data-imprimir]").forEach(function (botao) {
    botao.hidden = false;
    botao.addEventListener("click", function () { window.print(); });
  });
});

window.addEventListener("load", function () {
  if (document.querySelector("[data-imprimir-ao-abrir]")) {
    window.print();
  }
});

document.addEventListener("DOMContentLoaded", function () {
  var formulario = document.querySelector("[data-formulario-do-relatorio]");
  if (!formulario) { return; }
  formulario.addEventListener("submit", function () {
    document.querySelectorAll("main .erro[role='alert']").forEach(function (motivo) { motivo.remove(); });
  });
});
