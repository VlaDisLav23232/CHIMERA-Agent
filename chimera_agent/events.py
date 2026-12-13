"""A step-by-step log of one case while it runs, for the demo to show the agent at work.

Each tool call and model call is appended as one JSON line when it starts and when it ends. The log only observes:
the trace written at the end stays the record of the run.
"""
import json
import time
from pathlib import Path
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler

# Enough of a tool's result to show what came back; the full text is in the trace.
PREVIEW_CHARS = 600


def result_text(output: Any) -> str:
    content = getattr(output, "content", output)
    if isinstance(content, list):
        content = " ".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content)


class EventLog(BaseCallbackHandler):
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.started = time.monotonic()
        self.tools: dict[UUID, str] = {}

    def write(self, event: dict) -> None:
        with self.path.open("a") as log:
            log.write(json.dumps({"t": round(time.monotonic() - self.started, 2), **event}) + "\n")

    def on_tool_start(self, serialized: dict, input_str: str, *, run_id: UUID, inputs: dict | None = None,
                      **kwargs: Any) -> None:
        self.tools[run_id] = serialized.get("name", "")
        self.write({"type": "tool_start", "id": str(run_id), "tool": self.tools[run_id], "args": inputs or {}})

    def on_tool_end(self, output: Any, *, run_id: UUID, **kwargs: Any) -> None:
        self.write({"type": "tool_end", "id": str(run_id), "tool": self.tools.pop(run_id, ""),
                    "preview": result_text(output)[:PREVIEW_CHARS]})

    def on_tool_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        self.write({"type": "tool_end", "id": str(run_id), "tool": self.tools.pop(run_id, ""), "error": str(error)})

    def on_chat_model_start(self, serialized: dict, messages: list, *, run_id: UUID, **kwargs: Any) -> None:
        self.write({"type": "model_start", "id": str(run_id)})

    def on_llm_end(self, response: Any, *, run_id: UUID, **kwargs: Any) -> None:
        self.write({"type": "model_end", "id": str(run_id)})

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        self.write({"type": "model_end", "id": str(run_id), "error": str(error)})
