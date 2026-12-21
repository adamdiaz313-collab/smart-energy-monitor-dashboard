# Smart Energy Monitor Dashboard

A full-stack monitoring-grade energy metering software prototype built with
React, Vite, TypeScript, FastAPI, Python, and SQLite.

The platform accepts calibrated electrical results from a meter device,
preserves cumulative energy registers, detects data-quality events, tracks
calibration lineage, maintains an audit log, and compares stored readings with
reference measurements.

> **Disclaimer:** This project is an educational monitoring-grade prototype.
> It is not a certified revenue-grade meter, not approved for customer billing,
> and does not replace professionally designed or certified electrical
> measurement equipment.

## Replay a meter fault

A repeated packet should leave the stored energy baseline intact. The
[metrology test](backend/tests/test_metrology.py) sends three synthetic
readings to the API using an isolated database.

| Sequence | Import register | Expected response |
| --- | ---: | --- |
| 1 | 100 Wh | Accept and establish a baseline |
| 1 again | 101 Wh | Reject with HTTP 409 and record the duplicate |
| 3 | 101.5 Wh | Accept, record the missing sequence and calculate 1.5 Wh |

The last increment is 101.5 minus 100 Wh. Using the rejected packet as a
baseline would incorrectly produce 0.5 Wh. The register difference alone
does not tell us when consumption occurred during the gap.

After [backend setup](#run-the-backend), use the backend virtual environment
from the `backend` directory.

```sh
python -m pytest -q tests/test_metrology.py -k duplicate_then_gap
```

For a dashboard walkthrough, [start the simulator](#run-the-simulated-meter)
with sequence gaps enabled and compare the device history with the audit log.
These checks exercise software behavior with simulated inputs. Physical
meter accuracy requires independent measurement.

## Product Capabilities

- Metrology-style `POST /api/meter-readings` ingestion
- Persistent SQLite devices, readings, calibration profiles, warnings, audit
  records, validation tests, and validation results
- Duplicate and missing sequence detection
- Meter-reset and optional register-rollover detection
- Firmware-version and calibration-ID change detection
- Cumulative import and export energy registers
- Interval energy calculated from consecutive cumulative register values
- Configurable voltage, current, power-factor, missing-reading, and stale-data
  warning thresholds
- Active, acknowledged, and resolved warning states
- Audit trail for operational and data-quality events
- Calibration profile creation, update, activation, retirement, and protected
  deletion
- Reference-measurement validation with point-level and report-level error
  statistics
- Simulated calibrated meter CLI with controlled fault injection
- Original circuit simulator retained under the **Simulator** page

## Monitoring-Grade Architecture

```text
Calibrated meter or simulator
        |
        | HTTPS/JSON metrology results
        v
FastAPI /api/meter-readings
        |
        | validation, sequencing, register deltas,
        | warnings, audit events, calibration linkage
        v
SQLite persistent data store
        |
        | REST query APIs
        v
React operations dashboard
```

The backend stores the meter's reported values rather than attempting to
reconstruct precision measurements from slow dashboard polling.

### Raw Sensor Data vs. Calibrated Metrology Results

Raw sensor data may be ADC counts or uncorrected voltage/current samples. Those
values still require gain, offset, phase, timing, temperature, and reference
corrections.

A calibrated metrology result is the processed output of a dedicated metering
device or measurement engine:

- RMS voltage and current
- Active, reactive, and apparent power
- Power factor and frequency
- Cumulative import and export energy
- Calibration identity and firmware identity
- Monotonic sequence number and timestamp

`POST /api/readings` remains available for the educational circuit simulator.
`POST /api/meter-readings` is the monitoring-grade software path.

## Meter Reading API

```http
POST /api/meter-readings
Content-Type: application/json
```

```json
{
  "device_id": "meter-001",
  "sequence": 18402,
  "timestamp": "2026-06-13T15:00:00Z",
  "voltage_rms": 120.14,
  "current_rms": 8.241,
  "active_power_w": 956.32,
  "reactive_power_var": 181.4,
  "apparent_power_va": 973.1,
  "power_factor": 0.983,
  "frequency_hz": 59.998,
  "import_energy_wh": 481295.42,
  "export_energy_wh": 0.0,
  "calibration_id": "CAL-2026-001",
  "firmware_version": "1.0.0"
}
```

The API validates ranges, timestamp timezone, device identity, calibration
ownership, firmware format, and the consistency of active, reactive, apparent
power, and power factor. Invalid records receive a `4xx` response.

## Cumulative Energy Registers

The meter owns cumulative import and export registers in watt-hours.

```text
interval import energy =
    current import register - previous import register
```

The backend never calculates total metered energy from browser refresh
intervals. It:

1. Stores the reported cumulative register unchanged.
2. Calculates interval energy from consecutive register values.
3. Rejects duplicate or out-of-order sequence numbers.
4. Records missing sequence ranges in the audit log.
5. Detects unexpected register decreases as meter resets.
6. Supports rollover calculation when a device has `register_max_wh`
   configured.
7. Calculates interval and cumulative estimated cost from imported energy.

## Calibration Profiles

Every meter reading references the calibration profile active when the value
was produced. Profiles contain:

- Calibration ID and device ID
- Calibration date
- Voltage, current, and power gain corrections
- Phase correction in degrees
- Temperature compensation notes
- Reference instrument notes
- Operator notes
- Active or retired status

Activating a profile retires the prior active profile for that device. Profiles
referenced by readings or validation reports cannot be deleted, preserving
measurement lineage.

## Validation Reports

Reference measurements can be entered as CSV text or uploaded through the
Validation page.

Required CSV columns:

```csv
timestamp,reference_voltage_rms,reference_current_rms,reference_active_power_w,reference_energy_wh
2026-06-13T15:00:00Z,120.10,8.240,956.10,481295.20
```

The backend matches each reference timestamp to the nearest stored meter
reading within five minutes and calculates:

```text
percent error = |meter value - reference value| / |reference value| x 100
```

Reports include voltage, current, active-power, and energy error for every
point, mean error, worst-case error, and pass/fail against the selected target.

## Why ESP32 Handles Communication

An ESP32 is well suited for networking, buffering, timestamps, device
configuration, retries, and secure API communication. Its general-purpose ADC
and software timing are not substitutes for a precision metering front end.

In a real system, a dedicated calibrated meter or metering IC would calculate
the electrical quantities. The ESP32 would package those results with the
sequence number, calibration ID, firmware version, and cumulative registers,
then send them to this API.

This project intentionally does not design mains-voltage sensing hardware or a
PCB.

## Project Structure

```text
smart-energy-monitor/
|-- backend/
|   |-- app/
|   |   |-- database.py
|   |   |-- main.py
|   |   |-- metrology.py
|   |   |-- models.py
|   |   `-- services.py
|   |-- data/
|   |-- tests/
|   `-- simulated_meter.py
|-- frontend/
|   `-- src/
|       |-- components/
|       |-- hooks/
|       |-- pages/
|       |-- api.ts
|       `-- types.ts
|-- examples/
|   `-- esp32-wokwi/
`-- README.md
```

## Run the Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
```

- API: `http://127.0.0.1:8001`
- OpenAPI documentation: `http://127.0.0.1:8001/docs`
- SQLite database: `backend/data/energy_monitor.db`

The default database is preserved across backend restarts. Set
`ENERGY_MONITOR_DB` to use another SQLite path.

## Run the Frontend

In another PowerShell terminal:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open `http://127.0.0.1:5173`.

Frontend pages:

- Overview
- Devices and device detail
- Live meter readings
- Energy history
- Calibration profiles
- Audit log
- Validation reports
- Legacy circuit simulator

## Run the Simulated Meter

Start the backend, then run:

```powershell
cd backend
.\.venv\Scripts\python.exe simulated_meter.py `
  --device-id meter-001 `
  --interval 2 `
  --duration 60 `
  --base-current 8 `
  --power-factor 0.98
```

Fault-injection options:

```powershell
.\.venv\Scripts\python.exe simulated_meter.py `
  --duration 90 `
  --simulate-missing-sequence `
  --simulate-reset `
  --simulate-low-power-factor
```

Use `--duration 0` to run until `Ctrl+C`.

## Main Metrology Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/meter-readings` | Accept a calibrated meter result |
| `GET` | `/api/meter-readings` | Query preserved meter readings |
| `GET` | `/api/metrology-summary` | Dashboard meter summary |
| `GET/POST` | `/api/devices` | List or register devices |
| `GET/PUT` | `/api/devices/{device_id}` | Read or configure a device |
| `GET` | `/api/devices/overview` | Fleet overview |
| `GET/POST` | `/api/calibration-profiles` | List or create profiles |
| `GET/PUT/DELETE` | `/api/calibration-profiles/{id}` | Manage a profile |
| `GET` | `/api/audit-log` | Query audit events |
| `GET` | `/api/meter-warnings` | Query device warnings |
| `POST` | `/api/meter-warnings/{id}/acknowledge` | Acknowledge a warning |
| `GET/POST` | `/api/validation-tests` | List or create validation tests |
| `POST` | `/api/validation-tests/csv` | Create a test from CSV |
| `GET` | `/api/validation-tests/{id}` | Get a full validation report |

## Run Tests

Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend:

```powershell
cd frontend
npm.cmd run lint
npm.cmd run build
```

Backend tests cover valid submission, invalid rejection, duplicate and missing
sequences, meter resets, interval energy, calibration creation, validation
math, audit creation, persistence, electrical calculations, warning lifecycle,
simulation timing, analytics, and CSV export.

## Deploy Online With Render

This repository includes a `Dockerfile` and `render.yaml` so Render can deploy
the dashboard as one public web service. FastAPI serves both the API and the
built React frontend from the same URL.

1. Push the latest code to GitHub.
2. Go to `https://dashboard.render.com`.
3. Sign in with GitHub.
4. Click **New** > **Blueprint**.
5. Select this repository:
   `adamdiaz313-collab/smart-energy-monitor-dashboard`.
6. Render will detect `render.yaml`.
7. Click **Apply** or **Deploy Blueprint**.

After the deploy finishes, Render gives you a public URL like:

```text
https://smart-energy-monitor-dashboard.onrender.com
```

The included free Render config uses:

```text
ENERGY_MONITOR_DB=/tmp/energy_monitor.db
```

That is fine for a public portfolio demo, but the file system is ephemeral on
free web services. Data can reset when the service restarts or redeploys. For
durable hosted SQLite storage, upgrade the service to a paid instance, attach a
persistent disk such as `/var/data`, and set:

```text
ENERGY_MONITOR_DB=/var/data/energy_monitor.db
```

Local development still uses:

```text
VITE_API_URL=http://127.0.0.1:8001
```

In production, leave `VITE_API_URL` unset so the frontend calls the same public
origin that serves it.

## Safety

Never connect an ESP32, Arduino, breadboard, or general-purpose ADC directly to
mains voltage. Physical AC measurement requires proper isolation, rated sensor
hardware, protection, enclosures, qualified design, and applicable safety and
metering standards. This repository implements the software layer only.
