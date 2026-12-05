"""Interface de chat persistente do agente de investimento."""

import asyncio

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agent.graph_builder import build_graph


async def main() -> None:
    nome_usuario = input("Digite seu nome: ").strip().lower()
    if not nome_usuario:
        nome_usuario = "usuario"

    config = {"configurable": {"thread_id": nome_usuario}}

    try:
        from langchain_mcp_adapters.client import MultiServerMCPClient
    except ImportError:
        mcp_tools = []
    else:
        mcp_client = MultiServerMCPClient(connections={})
        mcp_tools = await mcp_client.get_tools()

    async with AsyncSqliteSaver.from_conn_string("checkpoints.db") as checkpointer:
        agent = build_graph(mcp_tools, checkpointer=checkpointer)

        print("Chat iniciado. Digite 'sair' para encerrar.")
        while True:
            entrada = input("Você: ").strip()
            if entrada.lower() in {"sair", "exit", "quit"}:
                break
            if not entrada:
                continue

            resposta = await agent.ainvoke(
                {"messages": [{"role": "user", "content": entrada}]},
                config=config,
            )

            mensagens = resposta.get("messages", [])
            if mensagens:
                print(f"Agente: {mensagens[-1].content}")


if __name__ == "__main__":
    asyncio.run(main())