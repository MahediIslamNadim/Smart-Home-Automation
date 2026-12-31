"""Energy savings, Bangladesh residential tariff, and hardware ROI analytics."""

from .energy_roi_calculator import (
    DEFAULT_BD_SLABS,
    EnergyAuditReport,
    HardwarePowerProfile,
    RoomUsageProfile,
    TariffSlab,
    calculate_progressive_bill_bdt,
    estimate_energy_roi,
)

__all__ = [
    "DEFAULT_BD_SLABS",
    "EnergyAuditReport",
    "HardwarePowerProfile",
    "RoomUsageProfile",
    "TariffSlab",
    "calculate_progressive_bill_bdt",
    "estimate_energy_roi",
]
