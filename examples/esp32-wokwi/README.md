# ESP32 / Wokwi Sensor Example

This example uses three virtual potentiometers as voltage, current, and power
factor sensors. Every five seconds the ESP32 sends those measured values to
`POST /api/readings`. The FastAPI backend performs all power, energy, cost, and
warning calculations.

## Setup

1. Start the FastAPI backend on port `8001`.
2. Create a circuit in the dashboard.
3. Copy its `id` from `GET http://127.0.0.1:8001/api/circuits`.
4. Replace `REPLACE_WITH_CIRCUIT_ID` in `sketch.ino`.
5. Create an ESP32 project in Wokwi.
6. Replace its `sketch.ino` and `diagram.json` with these files.
7. For access to the local FastAPI server, run and enable Wokwi's Private IoT
   Gateway. The sketch uses `host.wokwi.internal` to reach the computer.
8. Start the simulation and turn the three virtual knobs.

The free Public Gateway cannot access services on your local network. With the
Public Gateway, deploy the FastAPI backend to a public HTTPS URL and update
`API_URL`.
