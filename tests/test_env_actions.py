"""Tests for ManualAction and LLMAction dataclasses."""

from crucible.environment.env_action import ManualAction, LLMAction


class TestEnvActions:
    def test_manual_action_fields(self):
        action = ManualAction(action_type="send_message", action_args={"content": "hi"})
        assert action.action_type == "send_message"
        assert action.action_args == {"content": "hi"}

    def test_llm_action(self):
        action = LLMAction()
        assert isinstance(action, LLMAction)

    def test_import_works(self):
        from crucible.environment import env_action
        assert hasattr(env_action, "ManualAction")
        assert hasattr(env_action, "LLMAction")
