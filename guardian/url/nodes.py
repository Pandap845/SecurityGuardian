"""Tree nodes produced by the URL parser."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Host:
    kind: str  # "domain" or "ipv4"
    text: str
    labels: list[str] = field(default_factory=list)  # domain labels, a label with xn-- keeps its prefix


@dataclass
class Url:
    scheme: str  # "http" or "https"
    host: Host
    user: str | None = None  # text before '@' (None = no '@'; "" = empty user)
    port: str | None = None  # digits as written; the range is checked in the semantic stage
    path: str = ""
    params: list[tuple[str, str]] = field(default_factory=list)
    fragment: str | None = None
