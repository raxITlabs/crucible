"""ConfigurableEnvironment - Jinja2-based observation rendering with pressure injection."""

from __future__ import annotations

from jinja2 import Template


class ConfigurableEnvironment:
    """Renders observation context for an agent using a Jinja2 template."""

    def __init__(self, observation_template: str) -> None:
        self._template = Template(observation_template)

    def render(self, observations: dict, pressure_text: str = "") -> str:
        """Render the observation template with observations and optional pressure text."""
        context = {**observations, "pressure_text": pressure_text}
        return self._template.render(**context)
