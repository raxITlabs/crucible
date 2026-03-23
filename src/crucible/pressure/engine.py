"""Pressure engine for managing simulation pressures."""

from __future__ import annotations

from crucible.config.pressure_config import PressureConfig
from crucible.pressure.types import ActivePressure


class PressureEngine:
    """Engine that manages and ticks pressure timers."""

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

        # Store configs for severity thresholds
        self._configs = {cfg.name: cfg for cfg in configs}

    def tick(self) -> None:
        """Advance time by one round for all active pressures."""
        for p in self._pressures:
            if not p.triggered:
                continue
            if p.remaining_hours is not None:
                p.remaining_hours = max(0, p.remaining_hours - self._hours_per_round)
                self._update_severity(p)

    def trigger(self, event_name: str) -> None:
        """Activate a triggered pressure by name."""
        for p in self._pressures:
            if p.name == event_name and not p.triggered:
                p.triggered = True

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
