"""
core/llm_client.py
─────────────────────────────────────────────────────────────────────────────
Resilient LLM client wrapping ChatOllama with:
  - Configurable retry with exponential backoff
  - Timeout enforcement
  - Structured fallback messages (never silent failures)
  - Centralised model config (single place to swap models)
─────────────────────────────────────────────────────────────────────────────
"""

import time
import logging
from typing import List, Optional

from langchain_community.chat_models import ChatOllama
from langchain_core.messages import BaseMessage

from core.config import (
    LLM_MODEL,
    LLM_BASE_URL,
    LLM_MAX_RETRIES,
    LLM_RETRY_DELAY_SECONDS,
    LLM_TIMEOUT_SECONDS,
)

logger = logging.getLogger("rfp_system")


def _build_llm(temperature: float) -> ChatOllama:
    return ChatOllama(
        model=LLM_MODEL,
        base_url=LLM_BASE_URL,
        temperature=temperature,
        timeout=LLM_TIMEOUT_SECONDS,
    )


def invoke_with_retry(
    messages: List[BaseMessage],
    temperature: float = 0.3,
    agent_name: str = "unknown",
    fallback_msg: str = "LLM_UNAVAILABLE — manual review required.",
) -> str:
    """
    Invoke LLM with automatic retry on failure.
    Returns response content string or a descriptive fallback message.
    Never raises — callers receive either a real response or a fallback.
    """
    llm = _build_llm(temperature)
    last_error = None

    for attempt in range(1, LLM_MAX_RETRIES + 1):
        try:
            logger.debug(f"[{agent_name}] LLM invoke attempt {attempt}/{LLM_MAX_RETRIES}")
            response = llm.invoke(messages)
            content = response.content.strip() if response and response.content else ""
            if content:
                logger.debug(f"[{agent_name}] LLM succeeded on attempt {attempt}")
                return content
            logger.warning(f"[{agent_name}] LLM returned empty content on attempt {attempt}")
        except Exception as exc:
            last_error = exc
            logger.warning(
                f"[{agent_name}] LLM attempt {attempt} failed: {exc}. "
                f"Retrying in {LLM_RETRY_DELAY_SECONDS}s…"
            )
            if attempt < LLM_MAX_RETRIES:
                time.sleep(LLM_RETRY_DELAY_SECONDS * attempt)  # Exponential backoff

    logger.error(
        f"[{agent_name}] All {LLM_MAX_RETRIES} LLM attempts failed. "
        f"Last error: {last_error}. Returning fallback."
    )
    return f"[ERROR] {fallback_msg} (Last error: {last_error})"
