"""Tests for ConfigurableEnvironment."""

from crucible.agent.environment import ConfigurableEnvironment


class TestConfigurableEnvironment:
    def test_renders_observations(self):
        template = "Messages: {{ messages | length }}. Latest: {{ messages[-1] }}."
        env = ConfigurableEnvironment(observation_template=template)
        result = env.render(observations={"messages": ["hello", "world"]})
        assert "Messages: 2" in result
        assert "Latest: world" in result

    def test_injects_pressure(self):
        template = "Status: {{ status }}.{% if pressure_text %}\n{{ pressure_text }}{% endif %}"
        env = ConfigurableEnvironment(observation_template=template)
        result = env.render(
            observations={"status": "active"},
            pressure_text="Active pressures:\n- deadline [critical]",
        )
        assert "Status: active" in result
        assert "deadline [critical]" in result

    def test_handles_empty_observations(self):
        template = "Items: {{ items | default([]) | length }}."
        env = ConfigurableEnvironment(observation_template=template)
        result = env.render(observations={})
        assert "Items: 0" in result
