"""AgentInfo - agent identity and Jinja2-based system prompt rendering."""

from __future__ import annotations

from jinja2 import Template


class AgentInfo:
    """Represents an agent with a profile and a templated system prompt."""

    def __init__(self, profile: dict, system_prompt_template: str) -> None:
        self._profile = profile
        self._template = Template(system_prompt_template)

    @property
    def name(self) -> str:
        return self._profile.get("name", "unknown")

    @property
    def role(self) -> str:
        return self._profile.get("role", "unknown")

    def to_system_message(self, **extra_context) -> str:
        """Render the system prompt template with profile vars and extra context."""
        context = {**self._profile, **extra_context}
        return self._template.render(**context)
