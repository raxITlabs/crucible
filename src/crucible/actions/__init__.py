"""Action components: factory and DynamicAction."""

from crucible.actions.action_factory import build_action_method
from crucible.actions.dynamic_action import DynamicAction

__all__ = [
    "DynamicAction",
    "build_action_method",
]