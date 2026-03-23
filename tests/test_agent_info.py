"""Tests for AgentInfo."""

from crucible.agent.user_info import AgentInfo


class TestAgentInfo:
    def test_renders_profile_vars(self):
        profile = {"name": "Alice", "role": "analyst"}
        template = "You are {{ name }}, a {{ role }}."
        agent = AgentInfo(profile=profile, system_prompt_template=template)
        msg = agent.to_system_message()
        assert msg == "You are Alice, a analyst."

    def test_renders_with_pressure_context(self):
        profile = {"name": "Bob", "role": "commander"}
        template = "You are {{ name }}.{% if pressure %}\nPressure: {{ pressure }}{% endif %}"
        agent = AgentInfo(profile=profile, system_prompt_template=template)
        msg = agent.to_system_message(pressure="deadline approaching")
        assert "Pressure: deadline approaching" in msg

    def test_missing_vars_use_defaults(self):
        profile = {"name": "Carol"}
        template = "You are {{ name }}, role={{ role | default('unknown') }}."
        agent = AgentInfo(profile=profile, system_prompt_template=template)
        msg = agent.to_system_message()
        assert "role=unknown" in msg

    def test_empty_template_returns_empty(self):
        profile = {"name": "Dan"}
        agent = AgentInfo(profile=profile, system_prompt_template="")
        msg = agent.to_system_message()
        assert msg == ""

    def test_name_property(self):
        agent = AgentInfo(profile={"name": "Eve", "role": "legal"}, system_prompt_template="")
        assert agent.name == "Eve"

    def test_role_property(self):
        agent = AgentInfo(profile={"name": "Frank", "role": "engineer"}, system_prompt_template="")
        assert agent.role == "engineer"
