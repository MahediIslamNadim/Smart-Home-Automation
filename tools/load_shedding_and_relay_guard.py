"""Relay anti-chatter / wear-life tracker and IPS load-shedding controller.

Built for Arduino UNO Smart Home Automation deployments operating on unstable
mains grids or IPS/inverter backup power (e.g. Bangladesh household loads).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class RelayChannelState:
    name: str
    is_on: bool = False
    last_switch_s: float = -1e9
    cycle_count: int = 0
    rated_cycles: int = 100_000


class RelayGuard:
    """Prevents rapid relay contact chatter and tracks mechanical wear life."""

    def __init__(self, min_dwell_s: float = 5.0, warn_remaining_pct: float = 15.0) -> None:
        if min_dwell_s < 0:
            raise ValueError("min_dwell_s must be non-negative.")
        self.min_dwell_s = min_dwell_s
        self.warn_remaining_pct = warn_remaining_pct
        self._channels: Dict[str, RelayChannelState] = {}

    def register_channel(
        self,
        name: str,
        rated_cycles: int = 100_000,
        initial_cycles: int = 0,
    ) -> None:
        if rated_cycles <= 0:
            raise ValueError("rated_cycles must be positive.")
        if initial_cycles < 0:
            raise ValueError("initial_cycles cannot be negative.")
        self._channels[name] = RelayChannelState(
            name=name,
            cycle_count=initial_cycles,
            rated_cycles=rated_cycles,
        )

    def request_state(self, name: str, desired_on: bool, now_s: float) -> Dict[str, object]:
        """Attempt to switch a relay channel, enforcing minimum dwell time."""
        if name not in self._channels:
            raise KeyError(f"Unknown relay channel: {name}")
        ch = self._channels[name]

        if ch.is_on == desired_on:
            return {"switched": False, "state": ch.is_on, "reason": "already_in_state"}

        elapsed = now_s - ch.last_switch_s
        if elapsed < self.min_dwell_s:
            return {
                "switched": False,
                "state": ch.is_on,
                "reason": "dwell_suppressed",
                "retry_after_s": round(self.min_dwell_s - elapsed, 2),
            }

        ch.is_on = desired_on
        ch.last_switch_s = now_s
        ch.cycle_count += 1
        return {"switched": True, "state": ch.is_on, "reason": "ok", "cycles": ch.cycle_count}

    def wear_report(self, name: str) -> Dict[str, object]:
        if name not in self._channels:
            raise KeyError(f"Unknown relay channel: {name}")
        ch = self._channels[name]
        remaining = max(0, ch.rated_cycles - ch.cycle_count)
        remaining_pct = round((remaining / ch.rated_cycles) * 100.0, 2)
        return {
            "channel": ch.name,
            "cycles": ch.cycle_count,
            "rated_cycles": ch.rated_cycles,
            "remaining_pct": remaining_pct,
            "needs_replacement": remaining_pct <= self.warn_remaining_pct,
        }


@dataclass(frozen=True)
class ApplianceLoad:
    """Represents a home appliance attached to a relay channel."""

    name: str
    watts: float
    priority: int  # 1 = critical (keep on during IPS), 2 = comfort, 3 = heavy/shed first


class LoadSheddingController:
    """Priority-based load shedding and IPS backup runtime estimator."""

    def __init__(self, loads: List[ApplianceLoad], brownout_voltage_v: float = 185.0) -> None:
        if brownout_voltage_v <= 0:
            raise ValueError("brownout_voltage_v must be positive.")
        self.loads = list(loads)
        self.brownout_voltage_v = brownout_voltage_v

    def select_active_loads(
        self,
        mains_voltage_v: float,
        on_ips_backup: bool,
        max_ips_watts: Optional[float] = None,
    ) -> Dict[str, object]:
        """Decide which loads stay active under normal grid, brownout, or IPS backup."""
        constrained = on_ips_backup or mains_voltage_v < self.brownout_voltage_v
        mode = "ips_backup" if on_ips_backup else ("brownout" if constrained else "normal_grid")

        if not constrained:
            active = [l.name for l in self.loads]
            total_w = round(sum(l.watts for l in self.loads), 2)
            return {"mode": mode, "active": active, "shed": [], "total_watts": total_w}

        ordered = sorted(self.loads, key=lambda l: (l.priority, l.watts))
        budget = max_ips_watts if max_ips_watts is not None else float("inf")
        active: List[str] = []
        shed: List[str] = []
        running_w = 0.0

        for load in ordered:
            if load.priority >= 3 or (running_w + load.watts) > budget:
                shed.append(load.name)
            else:
                active.append(load.name)
                running_w += load.watts

        return {
            "mode": mode,
            "active": active,
            "shed": shed,
            "total_watts": round(running_w, 2),
        }

    @staticmethod
    def estimate_ips_runtime_hours(
        battery_ah: float,
        battery_voltage_v: float,
        active_watts: float,
        usable_dod: float = 0.8,
        inverter_efficiency: float = 0.85,
    ) -> float:
        """Estimate IPS/inverter backup runtime in hours."""
        if battery_ah <= 0 or battery_voltage_v <= 0:
            raise ValueError("Battery capacity and voltage must be positive.")
        if not (0.0 < usable_dod <= 1.0) or not (0.0 < inverter_efficiency <= 1.0):
            raise ValueError("usable_dod and inverter_efficiency must be in (0, 1].")
        if active_watts <= 0:
            return float("inf")
        usable_wh = battery_ah * battery_voltage_v * usable_dod * inverter_efficiency
        return round(usable_wh / active_watts, 2)
