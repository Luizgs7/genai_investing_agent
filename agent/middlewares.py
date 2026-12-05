"""Middlewares de privacidade e aviso educativo do agente."""

import re
from typing import Any

from langchain.agents.middleware import AgentState, PIIMiddleware, after_model
from langchain.messages import AIMessage
from langgraph.runtime import Runtime

CPF_PATTERN = r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}"

EDUCATIONAL_DISCLAIMER = (
    "Informação apenas para fins educativos. "
    "Não constitui recomendação de investimento."
)

cpf_pii_middleware = PIIMiddleware(
    "cpf",
    detector=CPF_PATTERN,
    strategy="redact",
)

FINANCIAL_CONTENT_PATTERN = re.compile(
    r"""
    (?:
        \b(?:ativo(?:s)?|ação(?:ões)?|ticker(?:s)?|cotação(?:ões)?|
        taxa(?:s)?|juros|dividendo(?:s)?|renda\s+fixa|renda\s+variável|
        criptomoeda(?:s)?|mercado\s+financeiro|investimento(?:s)?|bolsa)\b
        |
        R\$\s*\d
        |
        \b\d+(?:[.,]\d+)?\s*(?:%|por\s*cento)\b
        |
        \b(?:PETR4|VALE3|ITUB4|AAPL|MSFT|GOOGL|AMZN|TSLA|BTC|ETH)\b
        |
        \b[A-Z]{2,5}(?:[0-9]{1,2})\b
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)


def _message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, str):
                text_parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                text_parts.append(item["text"])
        return "\n".join(text_parts)
    return str(content)


@after_model
def educational_disclaimer_middleware(
    state: AgentState,
    runtime: Runtime,
) -> dict[str, Any] | None:
    """Anexa o disclaimer financeiro a respostas com conteúdo de mercado."""
    messages = state.get("messages", [])
    if not messages:
        return None

    last_message = messages[-1]
    if not isinstance(last_message, AIMessage):
        return None

    text = _message_text(last_message.content)
    if (
        EDUCATIONAL_DISCLAIMER in text
        or not FINANCIAL_CONTENT_PATTERN.search(text)
    ):
        return None

    updated_text = f"{text.rstrip()}\n\n{EDUCATIONAL_DISCLAIMER}"

    if hasattr(last_message, "model_copy"):
        state["messages"][-1] = last_message.model_copy(
            update={"content": updated_text}
        )
    else:
        last_message.content = updated_text

    return None