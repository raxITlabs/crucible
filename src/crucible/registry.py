"""Platform registry for managing platform configurations."""

from __future__ import annotations

from crucible.config.loader import load_platform_config
from crucible.config.platform_config import PlatformConfig


class PlatformRegistry:
    """Registry for platform configurations."""

    _platforms: dict[str, PlatformConfig] = {}

    @classmethod
    def register(cls, config: PlatformConfig) -> None:
        """Register a platform configuration."""
        cls._platforms[config.name] = config

    @classmethod
    def get(cls, name: str) -> PlatformConfig:
        """Get a platform configuration by name."""
        if name not in cls._platforms:
            raise KeyError(f"Unknown platform: {name}")
        return cls._platforms[name]

    @classmethod
    def load_from_yaml(cls, path: str) -> PlatformConfig:
        """Load and register a platform configuration from YAML."""
        config = load_platform_config(path)
        cls.register(config)
        return config

    @classmethod
    def list(cls) -> list[str]:
        """List all registered platform names."""
        return list(cls._platforms.keys())

    @classmethod
    def clear(cls) -> None:
        """Clear all registered platforms."""
        cls._platforms = {}
