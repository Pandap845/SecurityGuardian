"""Tree nodes produced by the SQL parser."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Value:
    """A fixed value or a column reference. kind is 'id', 'number' or 'string'."""
    kind: str
    text: str  # strings keep no quotes


@dataclass
class Compare:
    left: Value
    op: str
    right: Value


@dataclass
class Not:
    operand: object


@dataclass
class And:
    left: object
    right: object


@dataclass
class Or:
    left: object
    right: object


@dataclass
class Select:
    columns: list[str]  # ["*"] for all
    table: str
    where: object | None = None
    unions: list[Select] = field(default_factory=list)  # each UNION member (no unions of its own)
    order_by: list[tuple[str, str]] = field(default_factory=list)  # (column, "ASC" | "DESC")
    limit: str | None = None


@dataclass
class Update:
    table: str
    assignments: list[tuple[str, Value]]
    where: object | None = None


@dataclass
class Delete:
    table: str
    where: object | None = None


@dataclass
class DropTable:
    table: str


@dataclass
class Program:
    statements: list
