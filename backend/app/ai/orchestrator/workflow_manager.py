"""Workflow coordinator encapsulating sequential RAG -> Nemotron execution."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class WorkflowResult:
    success: bool
    data: dict[str, Any] = field(default_factory=dict)
    providers_used: list[str] = field(default_factory=list)
    grounded: bool = False
    error: str | None = None
    error_code: str | None = None
