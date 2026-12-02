import argparse
import csv
from datetime import datetime
import json
import os
import random

# Fixed seed so any future simulation randomness stays repeatable
random.seed(42)

FAILURE_THRESHOLD = 0.20
INITIAL_VERSION = "v1.0"
TARGET_VERSION = "v2.0"
PILOT_COUNT = 5
CSV_COLUMNS = [
    "timestamp", "run_mode", "device_id", "event",
    "old_version", "new_version", "health", "failure_rate",
]


# ============================================================================
# 1. Virtual Device Layer
# MOCK: virtual device, no real flashing
# ============================================================================
class Device:
    """Represents a simulated IoT device with firmware and health state."""

    def __init__(self, device_id, firmware_version=INITIAL_VERSION):
        self.device_id = device_id
        self.firmware_version = firmware_version
        self.health = "OK"
        self.previous_version = firmware_version


def simulate_update(device, target_version, force_fail=False):
    """Apply a simulated firmware update and set resulting health state."""
    device.previous_version = device.firmware_version
    device.firmware_version = target_version
    device.health = "FAILED" if force_fail else "OK"


# ============================================================================
# 2. Edge / Fleet Manager Layer
# ============================================================================
def _update_group(devices, target_version, failed_ids, run_mode, logs, failure_rate=""):
    """Update each device in a group and log start and outcome events."""
    for dev in devices:
        old_ver = dev.firmware_version
        log_event(logs, run_mode, dev.device_id, "UPDATE_STARTED",
                  old_ver, target_version, dev.health, failure_rate)
        simulate_update(dev, target_version, force_fail=(dev.device_id in failed_ids))
        outcome = "UPDATE_FAILED" if dev.health == "FAILED" else "UPDATE_OK"
        log_event(logs, run_mode, dev.device_id, outcome,
                  old_ver, dev.firmware_version, dev.health, failure_rate)


def update_pilot_group(pilot_devices, target_version, failed_ids, run_mode, logs):
    """Step A: Roll out the target firmware to the pilot group."""
    _update_group(pilot_devices, target_version, failed_ids, run_mode, logs)


def calculate_failure_rate(pilot_devices):
    """Step B: Compute failure_rate = failed_pilot_devices / 5."""
    failed_count = sum(1 for dev in pilot_devices if dev.health == "FAILED")
    return failed_count / len(pilot_devices)


def rollback_pilot_group(pilot_devices, run_mode, failure_rate, logs):
    """Restore pilot devices to their previous version and halt the rollout."""
    log_event(logs, run_mode, "PILOT_GROUP", "ROLLBACK_TRIGGERED",
              TARGET_VERSION, INITIAL_VERSION, "FAILED", failure_rate)
    for dev in pilot_devices:
        old_ver = dev.firmware_version
        dev.firmware_version = dev.previous_version
        dev.health = "OK"
        log_event(logs, run_mode, dev.device_id, "ROLLBACK_DONE",
                  old_ver, dev.firmware_version, dev.health, failure_rate)
    log_event(logs, run_mode, "REMAINING_GROUP", "ROLLOUT_HALTED",
              INITIAL_VERSION, INITIAL_VERSION, "OK", failure_rate)


def update_remaining_group(remaining_devices, target_version, run_mode, failure_rate, logs):
    """Continue rollout to DEV-06..DEV-10 when pilot failure rate is safe."""
    log_event(logs, run_mode, "REMAINING_GROUP", "ROLLOUT_CONTINUED",
              INITIAL_VERSION, target_version, "OK", failure_rate)
    _update_group(remaining_devices, target_version, set(), run_mode, logs, failure_rate)


# ============================================================================
# 3. Cloud / Logging Layer
# MOCK: cloud logging service
# ============================================================================
def log_event(logs, run_mode, device_id, event, old_ver, new_ver, health, failure_rate=""):
    """Append an OTA lifecycle event with a timestamp to the in-memory log."""
    logs.append({
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "run_mode": run_mode,
        "device_id": device_id,
        "event": event,
        "old_version": old_ver,
        "new_version": new_ver,
        "health": health,
        "failure_rate": failure_rate,
    })


def save_results(logs, run_mode):
    """Write the in-memory event log to mode-specific CSV and JSON files."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(base_dir, f"results_{run_mode}.csv")
    json_path = os.path.join(base_dir, f"results_{run_mode}.json")

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(logs)

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(logs, f, indent=2)
    return csv_path, json_path


# ============================================================================
# 4. Test Runner, Verification, and Main
# ============================================================================
def print_fleet_table(devices):
    """Display final device state in a clean terminal table."""
    print("\nFinal Fleet Status:")
    print(f"{'Device ID':<10} | {'Version':<8} | {'Health':<8}")
    print("-" * 32)
    for dev in devices:
        print(f"{dev.device_id:<10} | {dev.firmware_version:<8} | {dev.health:<8}")


def run_check(label, condition):
    """Print PASS/FAIL and assert the condition holds."""
    status = "PASS" if condition else "FAIL"
    print(f"{status}: {label}")
    assert condition, f"Verification failed: {label}"


def verify_results(devices, logs, run_mode):
    """Run automated mode-specific assertions on final fleet and logs."""
    print("\nAutomated Verification:")
    events = [entry["event"] for entry in logs]
    if run_mode == "failure":
        pilot_ok = all(d.firmware_version == INITIAL_VERSION and d.health == "OK" for d in devices[:PILOT_COUNT])
        rest_ids = {d.device_id for d in devices[PILOT_COUNT:]}
        rest_untouched = (
            all(d.firmware_version == INITIAL_VERSION for d in devices[PILOT_COUNT:])
            and not any(e["device_id"] in rest_ids and e["event"] == "UPDATE_STARTED" for e in logs)
        )
        run_check("pilot rolled back to v1.0", pilot_ok)
        run_check("DEV-06..DEV-10 stayed on v1.0 with no UPDATE_STARTED event", rest_untouched)
        run_check("ROLLBACK_TRIGGERED exists in the log", "ROLLBACK_TRIGGERED" in events)
    else:
        all_updated = all(d.firmware_version == TARGET_VERSION and d.health == "OK" for d in devices)
        no_rollback = "ROLLBACK_TRIGGERED" not in events and "ROLLBACK_DONE" not in events
        run_check("all 10 devices updated to v2.0", all_updated)
        run_check("no rollback event logged", no_rollback)


def run_simulation(run_mode):
    """Execute staged OTA deployment for the selected mode ('normal' or 'failure')."""
    devices = [Device(f"DEV-{i:02d}") for i in range(1, 11)]
    pilot, remaining = devices[:PILOT_COUNT], devices[PILOT_COUNT:]
    failed_ids = {"DEV-02", "DEV-04"} if run_mode == "failure" else set()
    logs = []

    print(f"=== Running OTA Simulation (mode: {run_mode}) ===")
    update_pilot_group(pilot, TARGET_VERSION, failed_ids, run_mode, logs)
    failure_rate = calculate_failure_rate(pilot)
    log_event(logs, run_mode, "PILOT_GROUP", "FAILURE_RATE_CHECKED",
              INITIAL_VERSION, TARGET_VERSION, "INFO", failure_rate)
    print(f"Pilot failure rate: {failure_rate:.2f} (threshold: {FAILURE_THRESHOLD:.2f})")

    if failure_rate > FAILURE_THRESHOLD:
        print("Threshold exceeded! Rolling back pilot group and halting rollout.")
        rollback_pilot_group(pilot, run_mode, failure_rate, logs)
    else:
        print("Threshold within limit. Continuing rollout to DEV-06..DEV-10.")
        update_remaining_group(remaining, TARGET_VERSION, run_mode, failure_rate, logs)

    print_fleet_table(devices)
    verify_results(devices, logs, run_mode)
    csv_path, json_path = save_results(logs, run_mode)
    print(f"\nSaved logs to: {os.path.basename(csv_path)}, {os.path.basename(json_path)}")


def main():
    parser = argparse.ArgumentParser(description="Risk-aware OTA deployment simulator")
    parser.add_argument("--mode", choices=["normal", "failure"], required=True,
                        help="Simulation mode: 'normal' or 'failure'")
    args = parser.parse_args()
    run_simulation(args.mode)


if __name__ == "__main__":
    main()
