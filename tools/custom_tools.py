"""Ferramentas próprias do agente de investimentos (BrasilAPI e Banco Central do Brasil).

Todas as ferramentas:
- são decoradas com ``@tool``;
- retornam sempre um ``dict``;
- nunca propagam exceções: em caso de falha retornam ``{"erro": "<descrição>"}``.
"""

import re
from datetime import date, timedelta

import requests
from langchain.tools import tool

TIMEOUT = 10.0
BRASILAPI_URL = "https://brasilapi.com.br/api"
BCB_SGS_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{serie}/dados/ultimos/1?formato=json"

# Indicador -> (nome na BrasilAPI, código da série SGS no BCB, descrição da unidade)
INDICADORES = {
    "SELIC": ("Selic", 432, "% ao ano (meta definida pelo Copom)"),
    "CDI": ("CDI", 4389, "% ao ano (taxa DI anualizada, base 252)"),
    "IPCA": ("IPCA", 13522, "% acumulado em 12 meses"),
}

MOEDAS_SUPORTADAS = ["AUD", "CAD", "CHF", "DKK", "EUR", "GBP", "JPY", "NOK", "SEK", "USD"]


def _get_json(url: str):
    """Faz um GET com timeout e devolve (json, None) ou (None, mensagem_de_erro)."""
    try:
        resposta = requests.get(url, timeout=TIMEOUT)
    except requests.exceptions.Timeout:
        return None, f"Tempo limite de {TIMEOUT:.0f}s excedido ao acessar {url}."
    except requests.exceptions.ConnectionError:
        return None, f"Falha de conexão ao acessar {url}. Verifique a internet."
    except requests.exceptions.RequestException as exc:
        return None, f"Erro na requisição para {url}: {exc}"

    try:
        conteudo = resposta.json()
    except ValueError:
        conteudo = None

    if resposta.status_code != 200:
        detalhe = conteudo.get("message") if isinstance(conteudo, dict) else None
        return None, f"HTTP {resposta.status_code}" + (f": {detalhe}" if detalhe else "")
    if conteudo is None:
        return None, f"Resposta inválida (não é JSON) de {url}."
    return conteudo, None


@tool
def consultar_indicador_economico(indicador: str) -> dict:
    """Consulta o valor atual de um indicador econômico brasileiro.

    Use esta ferramenta quando o usuário perguntar sobre a taxa Selic, o CDI ou a
    inflação (IPCA), por exemplo: "qual a Selic hoje?", "quanto está o CDI?",
    "qual a inflação atual?".

    Args:
        indicador: nome do indicador. Valores aceitos: "SELIC", "CDI" ou "IPCA"
            (maiúsculas/minúsculas não importam).

    Returns:
        dict com as chaves "indicador", "valor" (número, em percentual),
        "unidade" (como interpretar o valor) e "fonte". Em caso de falha ou de
        indicador não suportado, retorna {"erro": "..."}.
    """
    chave = (indicador or "").strip().upper()
    if chave not in INDICADORES:
        return {
            "erro": f"Indicador '{indicador}' não suportado.",
            "indicadores_validos": list(INDICADORES),
        }

    nome_brasilapi, serie_sgs, unidade = INDICADORES[chave]

    # 1ª tentativa: BrasilAPI
    dados, erro_brasilapi = _get_json(f"{BRASILAPI_URL}/taxas/v1/{nome_brasilapi.lower()}")
    if dados is not None and dados.get("valor") is not None:
        return {
            "indicador": chave,
            "valor": float(dados["valor"]),
            "unidade": unidade,
            "fonte": "BrasilAPI (/api/taxas/v1)",
        }

    # 2ª tentativa (fallback): SGS do Banco Central
    dados, erro_bcb = _get_json(BCB_SGS_URL.format(serie=serie_sgs))
    if dados:
        try:
            return {
                "indicador": chave,
                "valor": float(dados[-1]["valor"]),
                "unidade": unidade,
                "data_referencia": dados[-1]["data"],
                "fonte": f"Banco Central do Brasil (SGS, série {serie_sgs})",
            }
        except (KeyError, IndexError, TypeError, ValueError):
            erro_bcb = "Formato inesperado na resposta do SGS/BCB."

    return {
        "erro": f"Não foi possível obter o indicador {chave}. "
        f"BrasilAPI: {erro_brasilapi or 'sem valor'}; BCB: {erro_bcb or 'sem dados'}."
    }


@tool
def consultar_cambio(moeda: str) -> dict:
    """Consulta a cotação mais recente de uma moeda estrangeira em reais (BRL).

    Use esta ferramenta quando o usuário perguntar quanto está o dólar, o euro
    ou outra moeda em relação ao real. A cotação é a PTAX do Banco Central do
    último dia útil disponível.

    Args:
        moeda: código ISO de 3 letras da moeda, por exemplo "USD" (dólar),
            "EUR" (euro), "GBP" (libra). Aceitos: AUD, CAD, CHF, DKK, EUR,
            GBP, JPY, NOK, SEK, USD.

    Returns:
        dict com "moeda", "data", "cotacao_compra", "cotacao_venda" (em R$),
        "tipo_boletim" e "fonte". Em caso de falha ou moeda inválida, retorna
        {"erro": "..."}.
    """
    codigo = (moeda or "").strip().upper()
    if codigo not in MOEDAS_SUPORTADAS:
        return {
            "erro": f"Moeda '{moeda}' não suportada.",
            "moedas_validas": MOEDAS_SUPORTADAS,
        }

    # A BrasilAPI não aceita a data de hoje e não há boletim em fins de semana/feriados:
    # recua dia a dia (começando em ontem) até encontrar uma cotação.
    ultimo_erro = None
    for dias_atras in range(1, 8):
        dia = date.today() - timedelta(days=dias_atras)
        if dia.weekday() >= 5:  # sábado/domingo
            continue
        dados, ultimo_erro = _get_json(f"{BRASILAPI_URL}/cambio/v1/cotacao/{codigo}/{dia.isoformat()}")
        cotacoes = (dados or {}).get("cotacoes") or []
        if cotacoes:
            ultima = cotacoes[-1]  # o último boletim do dia é o fechamento PTAX
            return {
                "moeda": codigo,
                "moeda_base": "BRL",
                "data": dados.get("data", dia.isoformat()),
                "cotacao_compra": ultima.get("cotacao_compra"),
                "cotacao_venda": ultima.get("cotacao_venda"),
                "tipo_boletim": ultima.get("tipo_boletim"),
                "fonte": "BrasilAPI / PTAX Banco Central",
            }
        if ultimo_erro and not ultimo_erro.startswith("HTTP"):
            break  # timeout/falha de conexão não melhoram trocando a data

    return {"erro": f"Não foi possível obter a cotação de {codigo}: {ultimo_erro or 'sem cotações nos últimos dias'}."}


@tool
def consultar_empresa_cnpj(cnpj: str) -> dict:
    """Consulta os dados cadastrais de uma empresa brasileira a partir do CNPJ.

    Use esta ferramenta quando o usuário informar um CNPJ ou pedir informações
    cadastrais de uma empresa (razão social, situação na Receita, atividade,
    localização, capital social).

    Args:
        cnpj: CNPJ com 14 dígitos, com ou sem pontuação, por exemplo
            "00.000.000/0001-91" ou "00000000000191".

    Returns:
        dict com "cnpj", "razao_social", "nome_fantasia", "situacao_cadastral",
        "cnae_principal" (código e descrição), "municipio", "uf",
        "capital_social" (em R$) e "data_inicio_atividade". Em caso de CNPJ
        inválido ou falha na consulta, retorna {"erro": "..."}.
    """
    digitos = re.sub(r"\D", "", cnpj or "")
    if len(digitos) != 14:
        return {"erro": f"CNPJ '{cnpj}' inválido: deve conter 14 dígitos (recebidos {len(digitos)})."}

    dados, erro = _get_json(f"{BRASILAPI_URL}/cnpj/v1/{digitos}")
    if erro:
        return {"erro": f"Não foi possível consultar o CNPJ {digitos}: {erro}."}

    return {
        "cnpj": digitos,
        "razao_social": dados.get("razao_social"),
        "nome_fantasia": dados.get("nome_fantasia") or None,
        "situacao_cadastral": dados.get("descricao_situacao_cadastral"),
        "cnae_principal": {
            "codigo": dados.get("cnae_fiscal"),
            "descricao": dados.get("cnae_fiscal_descricao"),
        },
        "municipio": dados.get("municipio"),
        "uf": dados.get("uf"),
        "capital_social": dados.get("capital_social"),
        "data_inicio_atividade": dados.get("data_inicio_atividade"),
        "fonte": "BrasilAPI (/api/cnpj/v1)",
    }


FERRAMENTAS_PROPRIAS = [consultar_indicador_economico, consultar_cambio, consultar_empresa_cnpj]
