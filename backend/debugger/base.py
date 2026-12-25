import ast
from abc import ABC, abstractmethod
from typing import Literal
from pydantic import BaseModel, Field


class DiagnosticFinding(BaseModel):
    rule_id: str
    severity: Literal["low", "medium", "high", "error"]
    line: int = Field(ge=0)
    message: str
    suggestion: str


class BaseRule(ABC):
    """Every AST rule must implement check(tree) and return a list of findings."""

    @abstractmethod
    def check(self, tree: ast.AST) -> list[DiagnosticFinding]:
        pass
