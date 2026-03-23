"""Dynamic action method factory.

Generates async methods from :class:`ActionConfig` definitions so they can be
attached to agent or platform objects at runtime.
"""

from __future__ import annotations

import inspect
from typing import Any

from crucible.config.platform_config import ActionConfig


def build_action_method(config: ActionConfig):
    """Return an async method whose signature matches *config*.

    The generated method calls ``self.perform_action(message, action_name)``
    where *message* is a dict built from the method's keyword arguments.
    """

    param_names = [p.name for p in config.parameters]

    # Build the parameter list for the signature
    params = [inspect.Parameter("self", inspect.Parameter.POSITIONAL_OR_KEYWORD)]
    for p in config.parameters:
        params.append(
            inspect.Parameter(
                p.name,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation=str,
            )
        )

    sig = inspect.Signature(params)

    async def _action_method(self, **kwargs: Any):
        message = {
            "action": config.name,
            **kwargs,
        }
        return await self.perform_action(message, config.name)

    # If there are parameters, build a wrapper with correct positional args
    if param_names:
        # Create a wrapper that converts positional args to kwargs
        code = f"async def {config.name}(self, {', '.join(param_names)}):\n"
        code += f"    return await _inner(self, **{{{', '.join(repr(n) + ': ' + n for n in param_names)}}})\n"

        local_ns: dict[str, Any] = {"_inner": _action_method}
        exec(code, local_ns)  # noqa: S102
        method = local_ns[config.name]
    else:
        code = f"async def {config.name}(self):\n"
        code += "    return await _inner(self)\n"
        local_ns: dict[str, Any] = {"_inner": _action_method}
        exec(code, local_ns)  # noqa: S102
        method = local_ns[config.name]

    method.__name__ = config.name
    method.__qualname__ = config.name
    method.__doc__ = config.description
    method.__signature__ = sig

    return method
