from dataclasses import dataclass, field
from typing import Optional, Any


@dataclass
class Doc:
    text: str
    source: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class RetrieveResult:
    doc: Doc
    score: float = 0.0
