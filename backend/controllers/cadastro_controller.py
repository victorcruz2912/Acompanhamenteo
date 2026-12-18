"""
cadastro_controller.py: "Adicionar ficha" e "Adicionar colaborador" pela tela (ADR-0026).

Camada: CONTROLLER. Só o Gestor (permissão IMPORTAR, conferida na rota): um registro novo muda os
números que todos veem, como trocar a base.
- GET mostra o formulário, com as listas tiradas da base em uso;
- POST confere o formato (validators/cadastro_schemas.py), o que depende da base
  (services/registros_manuais.py), guarda o registro e trata a base de novo (ImportacaoService.adicionar).
Com a planilha online em uso, os formulários ficam desligados: os dados entram pela planilha, para
haver uma fonte da verdade só.
"""
from datetime import datetime

from flask import current_app, g, render_template, request
from pydantic import ValidationError

from backend.controllers.apoio import HTTP_PEDIDO_INVALIDO, indicadores, planilha_em_uso
from backend.controllers.importacao_controller import CHAVE_REPOSITORIO_DE_IMPORTACAO
from backend.server.sessao import obter_sessao
from backend.services import registros_manuais as R
from backend.services.importacao_service import ImportacaoService, RegistroManual, chave_da_base
from backend.services.indicadores_service import SemBaseImportada
from backend.services.leitura_csv import ErroDeImportacao
from backend.validators.cadastro_schemas import ColaboradorNovo, LancamentoNovo, mensagens

HTTP_CONFLITO = 409
ROTULOS = {
    "id_colaborador": "Código", "nome": "Nome", "funcao": "Função", "equipe": "Equipe",
    "horario_inicio": "Entrada", "horario_fim": "Saída", "inicio_almoco": "Início do almoço",
    "jornada_diaria_h": "Jornada diária (horas)", "folga_semanal": "Folga semanal", "data_inicio": "Início na equipe",
    "data": "Data", "hora": "Hora", "id_ficha": "Ficha", "prioridade": "Prioridade", "codigo_atividade": "Etapa",
    "id_responsavel": "Responsável pelo registro", "id_buscador": "Buscador", "area": "Área",
    "resultado_conferencia": "Resultado da conferência", "observacao": "Observação",
}
BLOQUEADO = ("A base em uso é a planilha online: para adicionar, digite os dados na própria planilha. O sistema "
             "a confere sozinho e atualiza as telas. Assim, a planilha continua sendo a única fonte dos dados.")
FORMULARIOS = {
    "producao.csv": ("adicionar_ficha.html", LancamentoNovo),
    "colaboradores.csv": ("adicionar_colaborador.html", ColaboradorNovo),
}


def _repositorio():
    return current_app.extensions[CHAVE_REPOSITORIO_DE_IMPORTACAO](obter_sessao())


def _pagina(arquivo: str, status: int = 200, **dados):
    pagina = FORMULARIOS[arquivo][0]
    dados.setdefault("erros", [])
    dados.setdefault("valores", {})
    dados.setdefault("sucesso", None)
    dados.update({"opcoes": None, "sem_base": None, "bloqueado": None, "adicionados": []})
    try:
        base = indicadores().base()
        dados["opcoes"] = R.opcoes_do_formulario(base)
        dados["adicionados"] = [r for r in _repositorio().registros_da_base(chave_da_base(base.arquivos))
                                if r.arquivo == arquivo][::-1]
    except SemBaseImportada as falta:
        dados["sem_base"] = str(falta)
    if planilha_em_uso():
        dados["bloqueado"] = BLOQUEADO
    return render_template(pagina, **dados), status


def _adicionar(arquivo: str, conferir, montar_valores, descrever):
    """O mesmo caminho para os dois formulários: formato, base, gravação e o resultado na tela."""
    schema = FORMULARIOS[arquivo][1]
    if request.method == "GET":
        return _pagina(arquivo)
    valores = {campo: request.form.get(campo, "") for campo in schema.model_fields}
    if planilha_em_uso():
        return _pagina(arquivo, HTTP_CONFLITO, valores=valores)
    try:
        entrada = schema(**valores)
    except ValidationError as erro:
        return _pagina(arquivo, HTTP_PEDIDO_INVALIDO, valores=valores, erros=mensagens(erro, ROTULOS))
    try:
        base = indicadores().base()
    except SemBaseImportada:
        return _pagina(arquivo, HTTP_PEDIDO_INVALIDO, valores=valores)
    problema = conferir(entrada, base)
    if problema:
        return _pagina(arquivo, HTTP_PEDIDO_INVALIDO, valores=valores, erros=[problema])
    registro = RegistroManual(arquivo, montar_valores(entrada, base), g.usuario.login, datetime.now().astimezone())
    try:
        resultado, linha = ImportacaoService(_repositorio()).adicionar(registro)
    except (ErroDeImportacao, ValueError) as erro:
        return _pagina(arquivo, HTTP_PEDIDO_INVALIDO, valores=valores, erros=[str(erro)])
    g.pop("indicadores", None)   # a base mudou: as telas desta resposta leem a nova
    g.pop("planilha_em_uso", None)
    return _pagina(arquivo, sucesso={"texto": descrever(entrada), "julgamento": R.julgamento(linha),
                                     "resultado": resultado, "entrada": entrada})


def adicionar_ficha():
    return _adicionar(
        R.PRODUCAO, R.conferir_lancamento,
        lambda e, base: R.valores_do_lancamento(e, R.proximo_id_de_lancamento(base)),
        lambda e: f"Registro da ficha {e.id_ficha} ({e.codigo_atividade}, {e.data:%d/%m/%Y} às {e.hora:%H:%M}) adicionado.",
    )


def adicionar_colaborador():
    return _adicionar(
        R.COLABORADORES, R.conferir_colaborador,
        lambda e, base: R.valores_do_colaborador(e),
        lambda e: f"Colaborador {e.id_colaborador} ({e.nome}) adicionado ao cadastro.",
    )
