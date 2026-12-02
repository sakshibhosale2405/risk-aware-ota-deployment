# Risk-Aware OTA Deployment (Virtual IoT Prototype)

- **Student Name:** Sakshi Bhosale
- **PRN:** `SCFU124062`
- **Year / Program:** 3rd Year, B.Tech CSE (Sem V)
- **Course:** SC3432

A virtual IoT prototype for **SC3432 (B.Tech CSE Sem V)** demonstrating staged Over-The-Air (OTA) firmware updates across a 10-device connected fleet (`DEV-01` to `DEV-10`) with automated health monitoring, failure-rate gating, and automatic rollback.

> **Simulation Notice:** All devices, firmware updates, and cloud logging services are **mocked/simulated** using Python 3 standard library modules only (`argparse`, `csv`, `datetime`, `json`, `os`, `random`). No real hardware, firmware flashing, AWS credentials, or network calls are used.

---

## Project Structure

```text
.
├── README.md
└── SCFU124062_sakshi/
    ├── main.py                  # Core simulation, staged rollout, and automated checks
    ├── README.md                # Lab documentation
    ├── prompt.txt               # Exact lab prompt specification
    ├── modification_note.txt    # Experiment observation template
    ├── results_normal.csv       # Event log from normal mode (CSV)
    ├── results_normal.json      # Event log from normal mode (JSON)
    ├── results_failure.csv      # Event log from failure mode (CSV)
    ├── results_failure.json     # Event log from failure mode (JSON)
    ├── output_normal_ss.png     # Terminal output screenshot (normal mode)
    └── output_failure_ss.png    # Terminal output screenshot (failure mode)
```

---

## How It Works

1. **Virtual Device Layer (`# MOCK: virtual device, no real flashing`)**  
   Models 10 virtual devices (`DEV-01` to `DEV-10`), each starting on `v1.0` with health `"OK"` and tracking `previous_version` for rollback.
2. **Edge / Fleet Manager Layer**  
   - **Step A (Pilot Rollout):** Updates pilot devices (`DEV-01` to `DEV-05`) from `v1.0` to `v2.0`.
   - **Step B (Health Check):** Computes `failure_rate = failed_pilot_devices / 5`.
   - **Step C (Threshold Gate):** Compares against `FAILURE_THRESHOLD = 0.20`:
     - If `failure_rate > 0.20`: Triggers `ROLLBACK_TRIGGERED`, restores pilot devices to `v1.0` (`OK`), and halts rollout (`DEV-06` to `DEV-10` remain untouched on `v1.0`).
     - Otherwise: Continues rollout to `DEV-06` to `DEV-10`.
3. **Cloud / Logging Layer (`# MOCK: cloud logging service`)**  
   Records every lifecycle event (`UPDATE_STARTED`, `UPDATE_OK`, `UPDATE_FAILED`, `FAILURE_RATE_CHECKED`, `ROLLBACK_TRIGGERED`, `ROLLBACK_DONE`, `ROLLOUT_CONTINUED`, `ROLLOUT_HALTED`) with timestamps and exports both CSV and JSON logs.

---

## How to Run

Requires Python 3 (no external packages needed):

```bash
cd SCFU124062_sakshi
python3 main.py --mode normal
python3 main.py --mode failure
```

---

## Output & Verification Screenshots

### Normal Mode (`--mode normal`)
- `failure_rate = 0.00` (within `0.20` threshold) → all 10 devices updated to `v2.0`.

![Normal Mode Output](SCFU124062_sakshi/output_normal_ss.png)

### Failure Mode (`--mode failure`)
- `DEV-02` and `DEV-04` fail (`failure_rate = 0.40 > 0.20`) → pilot group rolled back to `v1.0`, `DEV-06` to `DEV-10` never touched.

![Failure Mode Output](SCFU124062_sakshi/output_failure_ss.png)

