"""Construcao do modelo e do grafo do agente."""

from typing import Iterable

from langchain_ollama import ChatOllama
from tools.mcp_client import carregar_ferramentas
from agent.middlewares import (
    cpf_pii_middleware,
    educational_disclaimer_middleware,
)
from agent.prompts import SYSTEM_PROMPT

OLLAMA_MODEL = "llama3.1"


def create_model(tools: Iterable[object] | None = None) -> ChatOllama:
    """Cria o modelo local usado pelo agente."""
    model = ChatOllama(model=OLLAMA_MODEL, temperature=0)
    if tools:
        model = model.bind_tools(list(tools))
    return model


def build_graph(
    tools: Iterable[object] | None = None,
    checkpointer: object | None = None,
):
    """Constroi o grafo ReAct do agente com o prompt padrao."""
    from langchain.agents import create_agent

    available_tools = list(tools or [])
    model = create_model(available_tools)
    return create_agent(
        model=model,
        tools=available_tools,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
        middleware=[
            cpf_pii_middleware,
            educational_disclaimer_middleware,
        ],
    )


async def abuild_graph(checkpointer: object | None = None):
    """Carrega as ferramentas (proprias + MCP yahoo-finance) e constroi o grafo."""
    tools = await carregar_ferramentas()
    return build_graph(tools, checkpointer=checkpointer)


llm = create_model()
chat_model = llm