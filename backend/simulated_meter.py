"""Send calibrated metrology-style readings to the FastAPI backend.

This simulator models the output of a metering IC or calibrated instrument.
It does not model mains-voltage sensing hardware.
"""

from __future__ import annotations

import argparse
import math
import random
import time
from datetime import datetime, timezone

import httpx


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Simulate a calibrated energy meter device."
    )
    parser.add_argument(
        "--api-url",
        default="http://127.0.0.1:8001",
        help="FastAPI base URL",
    )
    parser.add_argument("--device-id", default="meter-001")
    parser.add_argument(
        "--calibration-id",
        default="CAL-2026-001",
    )
    parser.add_argument("--firmware-version", default="1.0.0")
    parser.add_argument(
        "--interval",
        type=float,
        default=2.0,
        help="Seconds between readings",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=60.0,
        help="Run time in seconds; use 0 to run until interrupted",
    )
    parser.add_argument("--base-current", type=float, default=8.0)
    parser.add_argument("--power-factor", type=float, default=0.98)
    parser.add_argument(
        "--simulate-missing-sequence",
        action="store_true",
    )
    parser.add_argument("--simulate-reset", action="store_true")
    parser.add_argument(
        "--simulate-low-power-factor",
        action="store_true",
    )
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    if args.interval <= 0:
        parser.error("--interval must be greater than zero")
    if args.duration < 0:
        parser.error("--duration cannot be negative")
    if args.base_current < 0:
        parser.error("--base-current cannot be negative")
    if not 0 < args.power_factor <= 1:
        parser.error("--power-factor must be greater than 0 and at most 1")
    return args


def ensure_device(
    client: httpx.Client,
    *,
    device_id: str,
    calibration_id: str,
) -> None:
    device_response = client.get(f"/api/devices/{device_id}")
    if device_response.status_code == 404:
        response = client.post(
            "/api/devices",
            json={
                "device_id": device_id,
                "display_name": f"Simulated Meter {device_id}",
                "location": "Software calibration bench",
                "cost_per_kwh": 0.18,
                "low_voltage_threshold": 114,
                "high_voltage_threshold": 126,
                "high_current_threshold": 20,
                "low_power_factor_threshold": 0.9,
                "missing_sequence_threshold": 1,
                "stale_after_seconds": 30,
            },
        )
        response.raise_for_status()
        print(f"Registered device {device_id}")
    else:
        device_response.raise_for_status()

    calibration_response = client.get(
        f"/api/calibration-profiles/{calibration_id}"
    )
    if calibration_response.status_code == 404:
        response = client.post(
            "/api/calibration-profiles",
            json={
                "calibration_id": calibration_id,
                "device_id": device_id,
                "calibration_date": datetime.now(
                    timezone.utc
                ).isoformat(),
                "voltage_gain_correction": 1.0008,
                "current_gain_correction": 0.9994,
                "phase_correction_degrees": -0.04,
                "power_gain_correction": 1.0003,
                "temperature_compensation_notes": (
                    "Simulated temperature compensation profile"
                ),
                "reference_instrument_notes": (
                    "Simulated traceable reference analyzer"
                ),
                "operator_notes": (
                    "Created automatically by simulated_meter.py"
                ),
                "active_or_retired_status": "active",
            },
        )
        response.raise_for_status()
        print(f"Created calibration {calibration_id}")
    else:
        calibration_response.raise_for_status()
        profile = calibration_response.json()
        if profile["device_id"] != device_id:
            raise RuntimeError(
                f"{calibration_id} belongs to another device"
            )


def latest_registers(
    client: httpx.Client,
    device_id: str,
) -> tuple[int, float, float]:
    response = client.get(
        "/api/meter-readings",
        params={"device_id": device_id, "limit": 1},
    )
    response.raise_for_status()
    readings = response.json()
    if not readings:
        return 0, 0.0, 0.0
    latest = readings[0]
    return (
        int(latest["sequence"]),
        float(latest["import_energy_wh"]),
        float(latest["export_energy_wh"]),
    )


def main() -> None:
    args = parse_args()
    rng = random.Random(args.seed)
    with httpx.Client(
        base_url=args.api_url.rstrip("/"),
        timeout=10,
    ) as client:
        ensure_device(
            client,
            device_id=args.device_id,
            calibration_id=args.calibration_id,
        )
        sequence, import_energy_wh, export_energy_wh = latest_registers(
            client,
            args.device_id,
        )

        started = time.monotonic()
        sample_index = 0
        gap_injected = False
        reset_injected = False
        print(
            f"Streaming {args.device_id} every {args.interval:g}s. "
            "Press Ctrl+C to stop."
        )

        try:
            while args.duration == 0 or (
                time.monotonic() - started < args.duration
            ):
                elapsed = time.monotonic() - started
                sequence += 1
                if (
                    args.simulate_missing_sequence
                    and not gap_injected
                    and elapsed >= max(args.duration * 0.35, args.interval)
                ):
                    sequence += 1
                    gap_injected = True
                    print("Injected one missing sequence number")

                voltage = (
                    120.0
                    + 0.65 * math.sin(sample_index / 8)
                    + rng.gauss(0, 0.035)
                )
                current = max(
                    0.02,
                    args.base_current
                    + args.base_current
                    * 0.18
                    * math.sin(sample_index / 5)
                    + rng.gauss(0, 0.015),
                )
                power_factor = min(
                    0.999,
                    max(
                        0.2,
                        args.power_factor
                        + 0.008 * math.sin(sample_index / 11)
                        + rng.gauss(0, 0.001),
                    ),
                )
                if (
                    args.simulate_low_power_factor
                    and sample_index > 0
                    and sample_index % 12 in {0, 1, 2}
                ):
                    power_factor = 0.78

                apparent_power_va = voltage * current
                active_power_w = apparent_power_va * power_factor
                reactive_power_var = math.sqrt(
                    max(apparent_power_va**2 - active_power_w**2, 0)
                )
                import_energy_wh += (
                    max(active_power_w, 0) * args.interval / 3600
                )

                if (
                    args.simulate_reset
                    and not reset_injected
                    and elapsed >= max(args.duration * 0.65, args.interval * 2)
                ):
                    import_energy_wh = 0.0
                    export_energy_wh = 0.0
                    reset_injected = True
                    print("Injected a cumulative register reset")

                payload = {
                    "device_id": args.device_id,
                    "sequence": sequence,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "voltage_rms": round(voltage, 5),
                    "current_rms": round(current, 6),
                    "active_power_w": round(active_power_w, 5),
                    "reactive_power_var": round(reactive_power_var, 5),
                    "apparent_power_va": round(apparent_power_va, 5),
                    "power_factor": round(power_factor, 6),
                    "frequency_hz": round(
                        60.0
                        + 0.012 * math.sin(sample_index / 9)
                        + rng.gauss(0, 0.0015),
                        5,
                    ),
                    "import_energy_wh": round(import_energy_wh, 6),
                    "export_energy_wh": round(export_energy_wh, 6),
                    "calibration_id": args.calibration_id,
                    "firmware_version": args.firmware_version,
                }
                response = client.post("/api/meter-readings", json=payload)
                if response.is_success:
                    stored = response.json()
                    print(
                        f"seq={sequence} "
                        f"V={voltage:.2f} "
                        f"A={current:.3f} "
                        f"P={active_power_w:.1f}W "
                        f"PF={power_factor:.3f} "
                        f"dE={stored['interval_import_energy_wh']:.4f}Wh"
                    )
                else:
                    print(
                        f"Rejected sequence {sequence}: "
                        f"{response.status_code} {response.text}"
                    )

                sample_index += 1
                time.sleep(args.interval)
        except KeyboardInterrupt:
            print("\nSimulator stopped")


if __name__ == "__main__":
    main()
