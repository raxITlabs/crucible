"""Tests for PlatformRegistry."""

import pytest

from crucible.config.platform_config import ActionConfig, PlatformConfig
from crucible.registry import PlatformRegistry


@pytest.fixture(autouse=True)
def clear_registry():
    """Clear the registry before each test."""
    PlatformRegistry.clear()
    yield
    PlatformRegistry.clear()


def _make_config(name: str = "test") -> PlatformConfig:
    return PlatformConfig(
        name=name,
        display_name=name.title(),
        actions=[ActionConfig(name="act", description="do")],
    )


class TestPlatformRegistry:
    def test_register_and_get(self):
        config = _make_config("slack")
        PlatformRegistry.register(config)
        assert PlatformRegistry.get("slack") is config

    def test_unknown_raises_key_error(self):
        with pytest.raises(KeyError, match="Unknown platform"):
            PlatformRegistry.get("nonexistent")

    def test_load_from_yaml(self, tmp_path):
        yaml_content = """\
platform:
  name: yaml_test
  display_name: YAML Test
  actions:
    - name: act
      description: do
"""
        f = tmp_path / "test.yaml"
        f.write_text(yaml_content)
        config = PlatformRegistry.load_from_yaml(str(f))
        assert config.name == "yaml_test"
        assert PlatformRegistry.get("yaml_test") is config

    def test_list(self):
        PlatformRegistry.register(_make_config("a"))
        PlatformRegistry.register(_make_config("b"))
        names = PlatformRegistry.list()
        assert sorted(names) == ["a", "b"]
