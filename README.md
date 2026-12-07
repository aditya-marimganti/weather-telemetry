# Encrypted Telemetry Data Collection from Weather Sensors

Simulated weather sensors (clients) send encrypted readings over TCP to a
weather station (server). The server decrypts, checks, displays and saves each
reading, then returns an encrypted acknowledgment (ACK).

## Files

| File | Purpose |
|---|---|
| `common.py` | Message framing, encryption and logging, used by both sides |
| `generate_key.py` | Creates the shared secret key |
| `server.py` | Weather station server |
| `sensor.py` | Simulated sensors |
| `requirements.txt` | Python packages to install |
| `readings.csv` | Saved readings (created when the server runs) |

## Setup

Needs Python 3.8 or newer. Open a terminal in this folder:

    pip install -r requirements.txt
    python generate_key.py

## Run

    Terminal 1:  python server.py
    Terminal 2:  python sensor.py

Press Ctrl+C to stop either one.

## Demonstrations

Stop both programs before starting each demo.

| Demo | Server | Sensor | Expected result |
|---|---|---|---|
| Normal, 3 sensors at once | `python server.py` | `python sensor.py` | `OK` |
| Server failure | Start it, stop it for 20 s, start it again | `python sensor.py` | Readings wait, then all arrive |
| Message loss | `python server.py --drop-ack` | `python sensor.py --sensors 1` | Timeout, resend, `DUPLICATE` |
| Storm | `python server.py` | `python sensor.py --test storm` | `ALERT` |
| Faulty sensor | `python server.py` | `python sensor.py --test faulty` | `REJECTED` |
| Wrong key | `python server.py` | `python sensor.py --key wrong.key` | `SECURITY ... refused` |

For the wrong-key demo, first run `python generate_key.py wrong.key`.

## Two computers

1. Copy `secret.key` to the second computer, for example by USB drive.
2. Server: `python server.py --host 0.0.0.0`
3. Sensors: `python sensor.py --host <server IP address>`

Both must be on the same network, and the server's firewall must allow Python.

## ACK statuses

| Status | Meaning | Saved? |
|---|---|---|
| `OK` | Normal reading | Yes |
| `ALERT` | Wind above 60 km/h | Yes |
| `REJECTED` | Impossible value, so the sensor is faulty | No |
| `DUPLICATE` | Already received | No (saved the first time) |

## Note for Windows

Close `readings.csv` in Excel while the server runs. Excel locks the file, so
the server cannot save. No ACK is sent, and the sensors resend once it is closed.

## Limitations and future work

- All sensors share one key. Separate keys would stop one stolen sensor from
  exposing the others.
- The key is copied by hand. RSA or TLS could exchange it automatically.
- Waiting readings are held in memory, so they are lost if the sensor program
  stops.
- Readings are simulated. Real hardware could replace `make_reading()`.
