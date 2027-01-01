"""The AI connectors, one module per AI. `adapter_for` is the only place that knows them all."""

from __future__ import annotations

from wfm.connectors.ai.claude import ClaudeAdapter
from wfm.connectors.ai.codex import CodexAdapter
from wfm.core.ai import Adapter, ChatOptions

ADAPTERS = {"claude": ClaudeAdapter, "codex": CodexAdapter}


def adapter_for(ai: str, options: ChatOptions) -> Adapter:
    return ADAPTERS[ai](options)
