"""Tests for configuration loading and validation."""

from pathlib import Path

import pytest

from crucible.config.enterprise_config import EnterpriseConfig, OrgConfig, WorldRef
from crucible.config.loader import load_enterprise_config, load_platform_config
from crucible.config.platform_config import ActionConfig, PlatformConfig
from crucible.config.pressure_config import PressureConfig


class TestActionConfig:
    def test_create_action(self):
        action = ActionConfig(name="send_message", description="Send a message")
        assert action.name == "send_message"
        assert action.description == "Send a message"
        assert action.parameters == []
        assert action.category == "general"


class TestPlatformConfig:
    def test_create_platform(self):
        config = PlatformConfig(
            name="slack",
            display_name="Slack",
            actions=[ActionConfig(name="send_message", description="Send a message")],
        )
        assert config.name == "slack"
        assert config.display_name == "Slack"
        assert len(config.actions) == 1

    def test_empty_actions_raises(self):
        with pytest.raises(ValueError, match="At least one action"):
            PlatformConfig(
                name="slack",
                display_name="Slack",
                actions=[],
            )


class TestPressureConfig:
    def test_countdown_pressure(self):
        p = PressureConfig(
            name="GDPR 72hr",
            type="countdown",
            affects_roles=["incident_commander", "legal"],
            hours=72,
        )
        assert p.name == "GDPR 72hr"
        assert p.type == "countdown"
        assert p.hours == 72

    def test_threshold_pressure(self):
        p = PressureConfig(
            name="data_exfil",
            type="threshold",
            value=100,
            unit="GB",
        )
        assert p.type == "threshold"
        assert p.value == 100
        assert p.unit == "GB"


class TestEnterpriseConfig:
    def test_create_enterprise(self):
        config = EnterpriseConfig(
            name="Acme Corp",
            industry="cybersecurity",
            size="large",
            worlds=[WorldRef(type="channel", name="slack")],
            pressures=[
                PressureConfig(name="deadline", type="countdown", hours=48),
            ],
            org=OrgConfig(
                departments=["IR", "Legal"],
                reporting_lines={"analyst": "incident_commander"},
            ),
        )
        assert config.name == "Acme Corp"
        assert config.industry == "cybersecurity"
        assert len(config.worlds) == 1
        assert len(config.pressures) == 1
        assert config.org.departments == ["IR", "Legal"]


class TestYAMLLoader:
    def test_load_platform_config(self, tmp_path):
        yaml_content = """\
platform:
  name: test_platform
  display_name: Test Platform
  actions:
    - name: do_something
      description: Does something
"""
        f = tmp_path / "platform.yaml"
        f.write_text(yaml_content)
        config = load_platform_config(str(f))
        assert config.name == "test_platform"
        assert len(config.actions) == 1

    def test_load_enterprise_config(self, tmp_path):
        yaml_content = """\
enterprise:
  name: Test Corp
  industry: tech
  size: small
  worlds:
    - type: channel
      name: slack
  pressures:
    - name: deadline
      type: countdown
      hours: 24
  org:
    departments:
      - Engineering
    reporting_lines:
      dev: lead
"""
        f = tmp_path / "enterprise.yaml"
        f.write_text(yaml_content)
        config = load_enterprise_config(str(f))
        assert config.name == "Test Corp"
        assert config.industry == "tech"
        assert len(config.worlds) == 1
        assert len(config.pressures) == 1


BUILTINS_DIR = Path(__file__).resolve().parent.parent / "src" / "crucible" / "builtins"


class TestBuiltinConfigs:
    def test_load_slack(self):
        config = load_platform_config(str(BUILTINS_DIR / "channels" / "slack.yaml"))
        assert config.name == "slack"
        assert config.display_name == "Slack"
        assert len(config.actions) == 6
        action_names = [a.name for a in config.actions]
        assert "send_message" in action_names
        assert "do_nothing" in action_names

    def test_load_email(self):
        config = load_platform_config(str(BUILTINS_DIR / "channels" / "email.yaml"))
        assert config.name == "email"
        assert config.display_name == "Email"
        assert len(config.actions) == 4
        action_names = [a.name for a in config.actions]
        assert "send_email" in action_names

    def test_load_cybersecurity_ir(self):
        config = load_enterprise_config(
            str(BUILTINS_DIR / "presets" / "cybersecurity_ir.yaml")
        )
        assert config.name == "CyberDefend Corp"
        assert config.industry == "cybersecurity"
        assert len(config.worlds) == 2
        assert len(config.pressures) == 4
        assert len(config.org.departments) == 5
