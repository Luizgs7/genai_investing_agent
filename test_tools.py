"""Validação isolada das ferramentas do agente (Frente 1).

Uso: python test_tools.py
Sai com código 0 se todos os testes passarem e 1 caso contrário.
"""

import asyncio
import json
import sys

from tools import (
    carregar_ferramentas,
    consultar_cambio,
    consultar_empresa_cnpj,
    consultar_indicador_economico,
)

falhas: list[str] = []


def _resumo(valor, limite: int = 300) -> str:
    texto = valor if isinstance(valor, str) else json.dumps(valor, ensure_ascii=False, default=str)
    return texto if len(texto) <= limite else texto[:limite] + "..."


def verificar(nome: str, ferramenta, args: dict, espera_erro: bool) -> None:
    """Invoca a tool e confere: retorna dict, não lança exceção e (não) contém 'erro'."""
    try:
        resultado = ferramenta.invoke(args)
    except Exception as exc:  # noqa: BLE001
        falhas.append(nome)
        print(f"  [FALHA] {nome}: lançou {type(exc).__name__}: {exc}")
        return

    ok = isinstance(resultado, dict) and (("erro" in resultado) == espera_erro)
    if not ok:
        falhas.append(nome)
    print(f"  [{'OK' if ok else 'FALHA'}] {nome} -> {_resumo(resultado)}")


def testar_ferramentas_proprias() -> None:
    print("\n=== 1. Ferramentas próprias ===")
    casos = [
        ("indicador SELIC", consultar_indicador_economico, {"indicador": "SELIC"}, False),
        ("indicador ' cdi ' (normalização)", consultar_indicador_economico, {"indicador": " cdi "}, False),
        ("indicador IPCA", consultar_indicador_economico, {"indicador": "IPCA"}, False),
        ("indicador inválido 'PIB'", consultar_indicador_economico, {"indicador": "PIB"}, True),
        ("câmbio USD", consultar_cambio, {"moeda": "USD"}, False),
        ("câmbio 'eur' (normalização)", consultar_cambio, {"moeda": "eur"}, False),
        ("câmbio inexistente 'XYZ'", consultar_cambio, {"moeda": "XYZ"}, True),
        ("CNPJ 00.000.000/0001-91", consultar_empresa_cnpj, {"cnpj": "00.000.000/0001-91"}, False),
        ("CNPJ inválido '123'", consultar_empresa_cnpj, {"cnpj": "123"}, True),
        ("CNPJ inexistente 11111111111111", consultar_empresa_cnpj, {"cnpj": "11111111111111"}, True),
    ]
    for nome, ferramenta, args, espera_erro in casos:
        verificar(nome, ferramenta, args, espera_erro)


async def testar_carregamento_e_mcp() -> None:
    print("\n=== 2. carregar_ferramentas() ===")
    ferramentas = await carregar_ferramentas()
    for t in ferramentas:
        descricao = " ".join((t.description or "").split())
        print(f"  - {t.name}: {_resumo(descricao, 120)}")

    nomes = {t.name for t in ferramentas}
    proprias = {"consultar_indicador_economico", "consultar_cambio", "consultar_empresa_cnpj"}
    if not proprias <= nomes:
        falhas.append("ferramentas próprias ausentes")
        print(f"  [FALHA] faltando: {proprias - nomes}")

    print("\n=== 3. Chamada ao MCP Yahoo Finance ===")
    get_quote = next((t for t in ferramentas if t.name == "get_quote"), None)
    if get_quote is None:
        falhas.append("MCP get_quote")
        print("  [FALHA] ferramenta 'get_quote' do MCP não foi carregada.")
        return

    schema = get_quote.args_schema if isinstance(get_quote.args_schema, dict) else get_quote.args
    print(f"  schema de get_quote: {_resumo(schema, 400)}")
    propriedades = schema.get("properties", schema)
    campo = next(iter(propriedades))
    valor = ["PETR4.SA", "AAPL"] if propriedades[campo].get("type") == "array" else "PETR4.SA,AAPL"

    try:
        resultado = await get_quote.ainvoke({campo: valor})
    except Exception as exc:  # noqa: BLE001
        falhas.append("MCP get_quote")
        print(f"  [FALHA] get_quote lançou {type(exc).__name__}: {exc}")
        return
    # O adaptador MCP devolve blocos de conteúdo [{"type": "text", "text": "<json>"}]
    blocos = resultado if isinstance(resultado, list) else [resultado]
    texto = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in blocos)
    ok = "PETR4.SA" in texto and "AAPL" in texto
    if not ok:
        falhas.append("MCP get_quote")
    try:
        cotacoes = [
            f"{q.get('symbol')}: {q.get('regularMarketPrice')} {q.get('currency')}" for q in json.loads(texto)
        ]
    except (ValueError, TypeError, AttributeError):
        cotacoes = [_resumo(texto, 400)]
    print(f"  [{'OK' if ok else 'FALHA'}] get_quote({campo}={valor}) -> {'; '.join(cotacoes)}")


async def main() -> int:
    testar_ferramentas_proprias()
    await testar_carregamento_e_mcp()
    print("\n=== Resultado ===")
    if falhas:
        print(f"  {len(falhas)} falha(s): {falhas}")
        return 1
    print("  Todos os testes passaram.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
