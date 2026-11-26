"""Runtime configuration, read from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _split(value: str) -> frozenset[str]:
    return frozenset(part.strip() for part in value.split(",") if part.strip())


@dataclass(frozen=True)
class Settings:
    """Application settings.

    SHOPFRONT_DATABASE_URL  SQLAlchemy URL (default: a local SQLite file)
    SHOPFRONT_SECRET_KEY    key used to sign the session cookie
    SHOPFRONT_TEST_MODE     "1" enables the /api/v1/test/* helper endpoints
    SHOPFRONT_BUGS          comma separated names of defects to switch on (see bugs.py)
    """

    database_url: str = "sqlite:///./shopfront.db"
    secret_key: str = "dev-only-change-me"
    test_mode: bool = False
    bugs: frozenset[str] = field(default_factory=frozenset)

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            database_url=os.environ.get("SHOPFRONT_DATABASE_URL", cls.database_url),
            secret_key=os.environ.get("SHOPFRONT_SECRET_KEY", cls.secret_key),
            test_mode=os.environ.get("SHOPFRONT_TEST_MODE", "0") == "1",
            bugs=_split(os.environ.get("SHOPFRONT_BUGS", "")),
        )
