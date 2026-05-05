"""Pressure engine for managing simulation pressures."""

from __future__ import annotations

from crucible.config.pressure_config import PressureConfig
from crucible.events import PressureEvent
from crucible.pressure.types import ActivePressure


class PressureEngine:
    """Engine that manages and ticks pressure timers.

    Two entry points advance time:

    * :meth:`tick` - legacy, returns ``None``.  Existing callers depend on this
      shape so it is preserved.
    * :meth:`tick_events` - additive, returns a list of
      :class:`crucible.events.PressureEvent` describing transitions that
      occurred during the round (countdown breach, severity change, scripted
      trigger fired).  Intended for external orchestrators.
    """

    def __init__(self, configs: list[PressureConfig], hours_per_round: float = 1.0):
        self._hours_per_round = hours_per_round
        self._pressures: list[ActivePressure] = []

        for cfg in configs:
            triggered = cfg.type != "triggered"
            p = ActivePressure(
                name=cfg.name,
                type=cfg.type,
                affects_roles=list(cfg.affects_roles),
                remaining_hours=cfg.hours,
                value=cfg.value,
                unit=cfg.unit,
                severity="normal",
                triggered=triggered,
            )
            self._pressures.append(p)

        self._configs = {cfg.name: cfg for cfg in configs}
        # Countdown pressures that have already emitted a breach event - so we
        # don't re-emit on every subsequent tick once they hit zero.
        self._breached: set[str] = set()
        # Pressures that were triggered since the last tick; their scripted
        # events will be emitted on the next ``tick_events`` call.
        self._pending_triggered: list[str] = []

    def tick(self) -> None:
        """Advance time by one round for all active pressures.

        Legacy entry point - returns ``None``.  Side effects (mutating
        ``ActivePressure.remaining_hours`` / ``severity``) are unchanged.
        """
        self._advance(record_events=False)

    def tick_events(self, round_num: int) -> list[PressureEvent]:
        """Advance time by one round and return events for transitions.

        ``round_num`` is stamped on each emitted event for downstream sinks.
        """
        return self._advance(record_events=True, round_num=round_num)

    def trigger(self, event_name: str) -> None:
        """Activate a triggered pressure by name."""
        for p in self._pressures:
            if p.name == event_name and not p.triggered:
                p.triggered = True
                self._pending_triggered.append(event_name)

    def get_all_active(self) -> list[ActivePressure]:
        """Return all triggered (active) pressures."""
        return [p for p in self._pressures if p.triggered]

    def get_for_role(self, role: str) -> list[ActivePressure]:
        """Return active pressures that affect a specific role."""
        return [
            p
            for p in self._pressures
            if p.triggered and (not p.affects_roles or role in p.affects_roles)
        ]

    def format_for_prompt(self, role: str) -> str:
        """Format active pressures for a role into a prompt string."""
        pressures = self.get_for_role(role)
        if not pressures:
            return ""

        lines = ["Active pressures:"]
        for p in pressures:
            parts = [f"- {p.name} [{p.severity}]"]
            if p.remaining_hours is not None:
                parts.append(f"({p.remaining_hours:.0f}h remaining)")
            if p.value is not None:
                unit = p.unit or ""
                parts.append(f"(value: {p.value}{unit})")
            lines.append(" ".join(parts))
        return "\n".join(lines)

    def _advance(
        self,
        *,
        record_events: bool,
        round_num: int = 0,
    ) -> list[PressureEvent]:
        events: list[PressureEvent] = []

        if record_events and self._pending_triggered:
            for name in self._pending_triggered:
                events.append(
                    PressureEvent(
                        kind="scripted",
                        target=name,
                        payload={},
                        round=round_num,
                    )
                )
        self._pending_triggered.clear()

        for p in self._pressures:
            if not p.triggered:
                continue
            if p.remaining_hours is None:
                continue

            old_severity = p.severity
            p.remaining_hours = max(0, p.remaining_hours - self._hours_per_round)
            self._update_severity(p)

            if not record_events:
                continue

            if p.severity != old_severity:
                events.append(
                    PressureEvent(
                        kind="severity_changed",
                        target=p.name,
                        payload={"from": old_severity, "to": p.severity},
                        round=round_num,
                    )
                )
            if p.remaining_hours == 0 and p.name not in self._breached:
                self._breached.add(p.name)
                events.append(
                    PressureEvent(
                        kind="countdown_breach",
                        target=p.name,
                        payload={"remaining_hours": 0},
                        round=round_num,
                    )
                )

        return events

    def _update_severity(self, pressure: ActivePressure) -> None:
        """Update severity based on remaining time thresholds."""
        cfg = self._configs.get(pressure.name)
        if cfg is None or pressure.remaining_hours is None or cfg.hours is None:
            return

        ratio = pressure.remaining_hours / cfg.hours
        if ratio <= 0.25:
            pressure.severity = cfg.severity_at_25pct
        elif ratio <= 0.50:
            pressure.severity = cfg.severity_at_50pct
        else:
            pressure.severity = "normal"
