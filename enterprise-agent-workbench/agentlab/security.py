"""Checks that run outside the language model."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Principal:
    tenant: str
    subject: str
    roles: tuple[str, ...]


SENSITIVE = re.compile(
    r"\b(?:\d[ -]*?){13,19}\b|\b\d{3}-\d{2}-\d{4}\b|"
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b|"
    r"\b(?:sk-|hvs\.|ghp_)[A-Za-z0-9_-]{8,}|"
    r"(?i:Bearer\s+[A-Za-z0-9._-]+)"
)


def sanitize(text: str) -> str:
    return SENSITIVE.sub("[REDACTED]", text)


def require_safe(text: str) -> None:
    if sanitize(text) != text:
        raise ValueError("Use a record or token reference instead of sensitive values.")


def allowed(principal: Principal, tenant: str, roles: list[str]) -> bool:
    return principal.tenant == tenant and bool(set(principal.roles).intersection(roles))
