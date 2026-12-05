"""Cliente MCP (Yahoo Finance) e agregador das ferramentas do agente.

A configuração do servidor replica ``referencia_aula.ipynb``: transporte ``http``
para o gateway público ``yahoo-finance`` do mcpservers.org.
"""

import sys
from langchain_mcp_adapters.client import MultiServerMCPClient
from tools.custom_tools import FERRAMENTAS_PROPRIAS

MCP_SERVERS = {
    "YahooFinance": {
        "transport": "http",
        "url": "https://gateway.mcpservers.org/yahoo-finance/mcp",
    }
}


def _descrever_erro(exc: BaseException) -> str:
    """Achata ExceptionGroups (comuns em anyio/MCP) numa mensagem legível."""
    if isinstance(exc, BaseExceptionGroup):
        return "; ".join(_descrever_erro(e) for e in exc.exceptions)
    return f"{type(exc).__name__}: {exc}"


async def carregar_ferramentas_mcp() -> list:
    """Retorna as ferramentas do MCP yahoo-finance, ou [] se o servidor falhar."""
    try:
        client = MultiServerMCPClient(MCP_SERVERS)
        return await client.get_tools()
    except Exception as exc:  # noqa: BLE001 - qualquer falha do MCP não pode derrubar o agente
        print(
            "[mcp_client] AVISO: não foi possível carregar as ferramentas do servidor MCP "
            f"'YahooFinance' ({MCP_SERVERS['YahooFinance']['url']}).\n"
            f"  Causa: {_descrever_erro(exc)}\n"
            "  O agente seguirá apenas com as ferramentas próprias.",
            file=sys.stderr,
        )
        return []


async def carregar_ferramentas() -> list:
    """Retorna a lista unificada com as ferramentas próprias e as ferramentas do MCP yahoo-finance."""
    return list(FERRAMENTAS_PROPRIAS) + await carregar_ferramentas_mcp()
