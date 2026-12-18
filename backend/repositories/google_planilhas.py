"""
google_planilhas.py: baixa a planilha do Google Planilhas pelo link de compartilhamento (ADR-0026).

É o ÚNICO ponto do sistema que acessa a internet. Fica com os repositórios porque é uma fonte de
dados externa: o service recebe a função baixar() pronta e, nos testes, recebe uma falsa (os
testes nunca dependem da internet).

Segurança:
- o endereço é montado AQUI, a partir do identificador da planilha (só letras, números, - e _):
  ninguém consegue fazer o servidor baixar um endereço qualquer (o ataque chamado SSRF);
- só HTTPS, e os redirecionamentos só podem ir para servidores do Google. O arquivo precisa ser uma
  planilha de verdade (começa com "PK", a assinatura dos arquivos .xlsx): a página de login do Google
  quer dizer que a planilha não está compartilhada;
- tempo máximo (SEGUNDOS_PARA_BAIXAR_A_PLANILHA) e tamanho máximo (TAMANHO_MAXIMO_DA_PLANILHA_MB);
- o link não aparece em nenhuma mensagem de erro: quem tem o link lê os dados.
"""
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from backend.config import parametros as P
from backend.services.planilha_online import ErroDaPlanilha

ENDERECO = "https://docs.google.com/spreadsheets/d/{id}/export?format=xlsx"
DOMINIOS_DO_GOOGLE = ("google.com", "googleusercontent.com")
ASSINATURA_DO_XLSX = b"PK"   # um .xlsx é um arquivo zip

NAO_COMPARTILHADA = ("A planilha não está aberta para leitura. No Google Planilhas, clique em Compartilhar e, em "
                     "\"Acesso geral\", escolha \"Qualquer pessoa com o link\" (Leitor).")
SEM_ACESSO = "Não foi possível acessar o Google Planilhas agora (sem internet?). A base em uso não mudou."


def servidor_permitido(endereco: str) -> bool:
    partes = urlsplit(endereco)
    servidor = (partes.hostname or "").lower()
    return partes.scheme == "https" and any(servidor == d or servidor.endswith("." + d) for d in DOMINIOS_DO_GOOGLE)


class _SoGoogle(urllib.request.HTTPRedirectHandler):
    """Segue um redirecionamento só se ele for para um servidor do Google, por HTTPS."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not servidor_permitido(newurl):
            raise ErroDaPlanilha(NAO_COMPARTILHADA)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def baixar(id_planilha: str) -> bytes:
    """O arquivo .xlsx da planilha, exportado pelo próprio Google."""
    abridor = urllib.request.build_opener(_SoGoogle)   # substitui o redirecionamento padrão
    pedido = urllib.request.Request(ENDERECO.format(id=id_planilha), headers={"User-Agent": "acompanhamento"})
    limite = P.TAMANHO_MAXIMO_DA_PLANILHA_MB * 1024 * 1024
    try:
        with abridor.open(pedido, timeout=P.SEGUNDOS_PARA_BAIXAR_A_PLANILHA) as resposta:
            conteudo = resposta.read(limite + 1)
    except urllib.error.HTTPError as erro:
        if erro.code in (401, 403):
            raise ErroDaPlanilha(NAO_COMPARTILHADA) from None
        if erro.code == 404:
            raise ErroDaPlanilha("A planilha não foi encontrada. Confira o link.") from None
        raise ErroDaPlanilha(f"O Google Planilhas respondeu com o erro {erro.code}. Tente de novo em instantes.") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ErroDaPlanilha(SEM_ACESSO) from None
    if len(conteudo) > limite:
        raise ErroDaPlanilha(f"A planilha passa de {P.TAMANHO_MAXIMO_DA_PLANILHA_MB} MB.")
    if not conteudo.startswith(ASSINATURA_DO_XLSX):
        raise ErroDaPlanilha(NAO_COMPARTILHADA)
    return conteudo
