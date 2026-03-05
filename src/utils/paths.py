# src/utils/paths.py
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProjectPaths:
    root: Path

    @property
    def configs(self) -> Path:
        return self.root / "configs"

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def raw_denue(self) -> Path:
        return self.data / "raw" / "denue"

    @property
    def processed_denue(self) -> Path:
        return self.data / "processed" / "denue"

    @property
    def logs(self) -> Path:
        return self.root / "outputs" / "logs"