"""iRacing in-game configuration recommendations with exact UI paths."""
from __future__ import annotations

from dataclasses import dataclass

from ..ranking import Weakness
from ..root_cause import HardwareInfo


# Said plainly on the dashboard, so nobody mistakes it for an official figure
UNVERIFIED = "General guidance, not checked against iRacing documentation"


@dataclass
class SettingRecommendation:
    setting_name: str
    ui_path: str
    recommended_value: str
    rationale: str
    source: str


def generate_settings(
    weaknesses: list[Weakness],
    hardware: HardwareInfo,
    car: str = "",
) -> list[SettingRecommendation]:
    recs: list[SettingRecommendation] = []
    keys = {w.key for w in weaknesses}

    dd = hardware.is_direct_drive

    # FFB strength — auto-set via in-car Black Box rather than guessing
    recs.append(SettingRecommendation(
        setting_name="Force Feedback Strength",
        ui_path="Black Box (F9 in-car) > Force Feedback > 'Auto' button",
        recommended_value="Use 'Auto' once per car after 1-2 hot laps; verify the bar is not flashing red",
        rationale=(
            f"Hand-tuning strength on a {hardware.wheel_torque_nm:.0f} Nm wheel risks clipping on "
            "high-grip cars. Auto sets it from the forces the car actually produced."
        ),
        source=UNVERIFIED,
    ))

    # Brake force factor — load-cell / hydraulic pedals measure force, so no curve is needed
    if hardware.is_high_quality_pedals:
        recs.append(SettingRecommendation(
            setting_name="Brake Force Factor",
            ui_path="Options > Drive > Pedals > Brake Force Factor",
            recommended_value="0 (linear); then calibrate so 100% brake = a comfortable hard press",
            rationale=(
                f"{hardware.pedals_model} measures force. At 0, each extra kg adds the same braking; "
                "higher values bend the response and are meant for pedals that measure travel."
            ),
            source="Driver61, How to Set Up Your Pedals for iRacing",
        ))

    # Damping
    recs.append(SettingRecommendation(
        setting_name="Force Feedback Damping",
        ui_path="Options > Drive > Force Feedback > Damping",
        recommended_value=(
            "Start at 0%; add 1% at a time only if the wheel shakes in your hands"
            if "steering_jitter" in keys else "0%"
        ),
        rationale=(
            "Damping calms a wheel that oscillates by itself, but it also dulls feel. "
            "It cannot fix corrections made by the driver."
        ),
        source="iRacing FFB setup guides, which commonly use 0% as the direct-drive baseline" if dd else UNVERIFIED,
    ))

    # Min Force
    recs.append(SettingRecommendation(
        setting_name="Min Force",
        ui_path="Options > Drive > Force Feedback > Min Force",
        recommended_value="0%" if dd else "Raise in small steps until light forces are felt around center",
        rationale=(
            "Direct-drive wheels reproduce small forces without help." if dd
            else "Belt and gear wheels lose small forces to friction; Min Force lifts them above it."
        ),
        source="iRacing FFB setup guides",
    ))

    # Smoothing
    recs.append(SettingRecommendation(
        setting_name="Smoothing",
        ui_path="Options > Drive > Force Feedback > Smoothing",
        recommended_value="0",
        rationale="Smoothing removes road detail along with the noise.",
        source="iRacing FFB setup guides",
    ))

    # Wheel rotation
    recs.append(SettingRecommendation(
        setting_name="Wheelbase Rotation",
        ui_path="Wheelbase software (rotation), then Options > Controls > calibrate wheel in iRacing",
        recommended_value="900° or more in the wheelbase software, then calibrate in iRacing",
        rationale=(
            "iRacing then applies each car's own steering range within that. "
            "Check that the on-screen wheel turns exactly as far as yours."
        ),
        source="Community reports, not an official iRacing page",
    ))

    return recs
