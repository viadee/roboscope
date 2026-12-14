"""The tools the assistant's model may call.

A tool registers itself with `TOOLS[tool.name] = tool`. The loop offers every
registered tool it `offered` to the model and runs a call through `Tool.run`, which gets
the parsed arguments and the turn's context and returns the text fed back to
the model (anything else is sent as JSON). An exception becomes an error result
the model sees; it does not end the turn.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from src.assistant.masking import Masker, masker
from src.assistant.models import Conversation
from src.auth.models import User


@dataclass
class ToolContext:
    """Who is asking, where: calls act with this user's rights."""

    db: Session
    user: User
    conversation: Conversation
    call_id: str = ""  # the tool call being run
    token: str = ""  # the turn's lease (`lease`), for a tool that blocks long
    # Changing actions proposed in this turn (`approval.propose`): the turn ends
    # after the step that proposed one.
    proposed: list = field(default_factory=list)
    # Actions run without the user's click in this turn (autonomous building,
    # `approval._automatic`): shown like proposed ones; the turn goes on unless
    # one started a long operation.
    automatic: list = field(default_factory=list)
    # An unattended repair's envelope (`repair.Envelope`, ADR-0008): set, only
    # its tools are offered and callable, and nothing can be proposed.
    envelope: Any = None
    _masker: Masker | None = field(default=None, repr=False)

    def mask(self, text: str) -> str:
        """`text` with the instance's secrets masked (`masking`). The secrets are
        read on first use and kept only as long as this context: one request."""
        if self._masker is None:
            self._masker = masker(self.db)
        return self._masker(text)


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict  # JSON Schema of the arguments object
    run: Callable[[dict, ToolContext], Any]
    # Whether the tool exists for this user now (a feature flag, a role floor):
    # a tool not offered is neither shown to the model nor run.
    offered: Callable[[ToolContext], bool] = lambda ctx: True

    def spec(self) -> dict:
        """What the model is told about this tool, in neither wire format."""
        return {"name": self.name, "description": self.description, "parameters": self.parameters}


TOOLS: dict[str, Tool] = {}
