#!/usr/bin/env python3
"""Energy Savings, Bangladesh Residential Tariff & Hardware ROI Calculator.

Models how much electricity (kWh), money (BDT), and CO2 emissions the
Arduino Uno Smart-Home-Automation system (PIR smart lighting + LM35/TIP122
PWM fan control) saves compared to leaving lights and fans running manually,
and computes the payback period for the hardware BOM.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import math
import sys
from typing import Sequence


@dataclass(frozen=True)
class TariffSlab:
    """Progressive electricity billing tier (upper_kwh=None means unlimited)."""

    upper_kwh: float | None
    rate_bdt: float


# Representative Bangladesh residential (LT-A) progressive tariff slabs (BDT/kWh)
DEFAULT_BD_SLABS: tuple[TariffSlab, ...] = (
    TariffSlab(upper_kwh=75.0, rate_bdt=5.26),
    TariffSlab(upper_kwh=200.0, rate_bdt=7.20),
    TariffSlab(upper_kwh=300.0, rate_bdt=7.59),
    TariffSlab(upper_kwh=400.0, rate_bdt=8.02),
    TariffSlab(upper_kwh=600.0, rate_bdt=12.67),
    TariffSlab(upper_kwh=None, rate_bdt=14.61),
)


@dataclass(frozen=True)
class HardwarePowerProfile:
    """Power draw of controlled loads, Arduino standby overhead, and BOM cost."""

    light_load_watts: float = 18.0       # e.g., 2x 9W LED bulbs controlled via relay/MOSFET
    fan_max_watts: float = 65.0          # e.g., standard ceiling/table fan or DC fan equivalent
    controller_idle_watts: float = 0.25  # Arduino Uno + HC-SR501 + LM35 (~50 mA @ 5V)
    bom_cost_bdt: float = 1450.0         # Approximate local BOM cost in BDT
    grid_co2_kg_per_kwh: float = 0.58    # Grid emission factor (kg CO2 / kWh)

    def __post_init__(self) -> None:
        if self.light_load_watts < 0 or self.fan_max_watts < 0:
            raise ValueError("Load wattages must be non-negative")
        if self.controller_idle_watts < 0:
            raise ValueError("controller_idle_watts must be non-negative")
        if self.bom_cost_bdt < 0:
            raise ValueError("bom_cost_bdt must be non-negative")
        if self.grid_co2_kg_per_kwh < 0:
            raise ValueError("grid_co2_kg_per_kwh must be non-negative")


@dataclass(frozen=True)
class RoomUsageProfile:
    """Daily room occupancy and thermal profile comparing manual vs. automated use."""

    manual_light_hours_per_day: float = 10.0
    occupied_light_hours_per_day: float = 5.5
    manual_fan_hours_per_day: float = 14.0
    hot_hours_per_day: float = 9.0
    average_pwm_duty_when_hot: float = 0.68  # 0.0..1.0 average PWM duty factor
    baseline_household_kwh_per_month: float = 150.0
    days_per_month: float = 30.0

    def __post_init__(self) -> None:
        for name in (
            "manual_light_hours_per_day",
            "occupied_light_hours_per_day",
            "manual_fan_hours_per_day",
            "hot_hours_per_day",
        ):
            val = getattr(self, name)
            if not (0.0 <= val <= 24.0):
                raise ValueError(f"{name} must be in [0, 24], got {val}")
        if not (0.0 <= self.average_pwm_duty_when_hot <= 1.0):
            raise ValueError("average_pwm_duty_when_hot must be in [0, 1]")
        if self.baseline_household_kwh_per_month < 0:
            raise ValueError("baseline_household_kwh_per_month must be non-negative")
        if self.days_per_month <= 0:
            raise ValueError("days_per_month must be positive")


@dataclass(frozen=True)
class EnergyAuditReport:
    """Monthly and annual energy, cost, CO2, and payback summary."""

    manual_monthly_kwh: float
    smart_monthly_kwh: float
    controller_overhead_kwh: float
    net_saved_monthly_kwh: float
    net_saved_annual_kwh: float
    monthly_savings_bdt: float
    annual_savings_bdt: float
    annual_co2_saved_kg: float
    payback_months: float | None
    efficiency_gain_percent: float


def calculate_progressive_bill_bdt(
    kwh: float, slabs: Sequence[TariffSlab] = DEFAULT_BD_SLABS
) -> float:
    """Compute electricity bill in BDT across progressive residential slabs."""
    if kwh < 0:
        raise ValueError("kwh must be non-negative")
    if not slabs:
        raise ValueError("slabs must not be empty")

    remaining = kwh
    lower = 0.0
    total = 0.0

    for slab in slabs:
        if remaining <= 0:
            break
        if slab.rate_bdt < 0:
            raise ValueError("Tariff rate must be non-negative")
        if slab.upper_kwh is None:
            units = remaining
        else:
            if slab.upper_kwh <= lower:
                raise ValueError("Tariff slab upper bounds must be strictly increasing")
            band = slab.upper_kwh - lower
            units = min(remaining, band)
            lower = slab.upper_kwh
        total += units * slab.rate_bdt
        remaining -= units

    return round(total, 2)


def estimate_energy_roi(
    hardware: HardwarePowerProfile | None = None,
    usage: RoomUsageProfile | None = None,
    slabs: Sequence[TariffSlab] = DEFAULT_BD_SLABS,
) -> EnergyAuditReport:
    """Compute net kWh savings, marginal BDT bill reduction, CO2 impact, and payback."""
    hw = hardware or HardwarePowerProfile()
    us = usage or RoomUsageProfile()

    manual_daily_wh = (
        hw.light_load_watts * us.manual_light_hours_per_day
        + hw.fan_max_watts * us.manual_fan_hours_per_day
    )
    smart_loads_daily_wh = (
        hw.light_load_watts * us.occupied_light_hours_per_day
        + hw.fan_max_watts * us.hot_hours_per_day * us.average_pwm_duty_when_hot
    )
    controller_daily_wh = hw.controller_idle_watts * 24.0

    manual_monthly_kwh = (manual_daily_wh * us.days_per_month) / 1000.0
    controller_monthly_kwh = (controller_daily_wh * us.days_per_month) / 1000.0
    smart_monthly_kwh = (
        (smart_loads_daily_wh + controller_daily_wh) * us.days_per_month
    ) / 1000.0

    net_saved_monthly_kwh = manual_monthly_kwh - smart_monthly_kwh
    net_saved_annual_kwh = net_saved_monthly_kwh * 12.0

    # Compute marginal savings on top of baseline household consumption
    bill_without_smart = calculate_progressive_bill_bdt(
        us.baseline_household_kwh_per_month + manual_monthly_kwh, slabs
    )
    bill_with_smart = calculate_progressive_bill_bdt(
        us.baseline_household_kwh_per_month + smart_monthly_kwh, slabs
    )
    monthly_savings_bdt = round(bill_without_smart - bill_with_smart, 2)
    annual_savings_bdt = round(monthly_savings_bdt * 12.0, 2)

    annual_co2_saved_kg = round(net_saved_annual_kwh * hw.grid_co2_kg_per_kwh, 2)
    if monthly_savings_bdt > 0 and hw.bom_cost_bdt > 0:
        payback_months: float | None = round(hw.bom_cost_bdt / monthly_savings_bdt, 1)
    elif hw.bom_cost_bdt == 0:
        payback_months = 0.0
    else:
        payback_months = None

    if manual_monthly_kwh > 0:
        efficiency_gain = round((net_saved_monthly_kwh / manual_monthly_kwh) * 100.0, 2)
    else:
        efficiency_gain = 0.0

    return EnergyAuditReport(
        manual_monthly_kwh=round(manual_monthly_kwh, 3),
        smart_monthly_kwh=round(smart_monthly_kwh, 3),
        controller_overhead_kwh=round(controller_monthly_kwh, 3),
        net_saved_monthly_kwh=round(net_saved_monthly_kwh, 3),
        net_saved_annual_kwh=round(net_saved_annual_kwh, 3),
        monthly_savings_bdt=monthly_savings_bdt,
        annual_savings_bdt=annual_savings_bdt,
        annual_co2_saved_kg=annual_co2_saved_kg,
        payback_months=payback_months,
        efficiency_gain_percent=efficiency_gain,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Estimate Smart-Home-Automation energy savings, BDT bill impact & ROI."
    )
    parser.add_argument("--light-watts", type=float, default=18.0)
    parser.add_argument("--fan-watts", type=float, default=65.0)
    parser.add_argument("--bom-bdt", type=float, default=1450.0)
    parser.add_argument("--baseline-kwh", type=float, default=150.0)
    parser.add_argument("--json", action="store_true", help="Output report as JSON")
    args = parser.parse_args(argv)

    hw = HardwarePowerProfile(
        light_load_watts=args.light_watts,
        fan_max_watts=args.fan_watts,
        bom_cost_bdt=args.bom_bdt,
    )
    usage = RoomUsageProfile(baseline_household_kwh_per_month=args.baseline_kwh)
    report = estimate_energy_roi(hw, usage)

    if args.json:
        print(json.dumps(asdict(report), indent=2))
    else:
        payback = (
            f"{report.payback_months} months"
            if report.payback_months is not None and not math.isinf(report.payback_months)
            else "N/A"
        )
        print(
            f"Net Saved: {report.net_saved_monthly_kwh:.2f} kWh/mo "
            f"({report.efficiency_gain_percent:.1f}% reduction) | "
            f"Savings: {report.monthly_savings_bdt:.2f} BDT/mo "
            f"({report.annual_savings_bdt:.2f} BDT/yr) | "
            f"CO2: {report.annual_co2_saved_kg:.2f} kg/yr | "
            f"BOM Payback: {payback}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
