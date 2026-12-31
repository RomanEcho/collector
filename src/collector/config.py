"""Configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Config:
    db_host: str = field(default_factory=lambda: os.environ.get("DB_HOST", "localhost"))
    db_port: int = field(default_factory=lambda: int(os.environ.get("DB_PORT", "5432")))
    db_name: str = field(default_factory=lambda: os.environ.get("DB_NAME", "romanecho"))
    db_user: str = field(default_factory=lambda: os.environ.get("DB_USER", "romanecho"))
    db_password: str = field(default_factory=lambda: os.environ.get("DB_PASSWORD", ""))
    spool_dir: str = field(
        default_factory=lambda: os.environ.get("SPOOL_DIR", "/data/spool")
    )
    discovery_interval: int = field(
        default_factory=lambda: int(os.environ.get("DISCOVERY_INTERVAL", "3600"))
    )
    download_workers: int = field(
        default_factory=lambda: int(os.environ.get("DOWNLOAD_WORKERS", "2"))
    )
    max_file_size_gb: float = field(
        default_factory=lambda: float(os.environ.get("MAX_FILE_SIZE_GB", "1.0"))
    )
    max_downloads_per_cycle: int = field(
        default_factory=lambda: int(
            os.environ.get("MAX_DOWNLOADS_PER_CYCLE", "10")
        )
    )
    instruments: list[str] = field(
        default_factory=lambda: os.environ.get("INSTRUMENTS", "WFI").split(",")
    )
    calib_levels: list[int] = field(
        default_factory=lambda: [
            int(x) for x in os.environ.get("CALIB_LEVELS", "2").split(",")
        ]
    )

    @property
    def db_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )
