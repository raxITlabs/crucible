"""YAML configuration loader."""

from __future__ import annotations

from pathlib import Path

import yaml

from crucible.config.enterprise_config import EnterpriseConfig
from crucible.config.platform_config import PlatformConfig


def load_platform_config(path: str) -> PlatformConfig:
    """Load a platform configuration from a YAML file."""
    data = yaml.safe_load(Path(path).read_text())
    return PlatformConfig(**data["platform"])


def load_enterprise_config(path: str) -> EnterpriseConfig:
    """Load an enterprise configuration from a YAML file."""
    data = yaml.safe_load(Path(path).read_text())
    return EnterpriseConfig(**data["enterprise"])
