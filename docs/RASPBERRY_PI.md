# Kettle on a Raspberry Pi

Kettle runs the same on a Pi as on a laptop. On a Pi it also reads **PIR motion sensors** and
**magnetic door switches** on the GPIO pins. When it finds them at start-up, it goes live by itself.

## What you need
- A Raspberry Pi 3, 4, 5 or Zero 2 W running **64-bit** Raspberry Pi OS (Relate ships an `aarch64` wheel). Check with `uname -m`, which should print `aarch64`.
- One or more **HC-SR501 PIR** motion sensors (one per room you want Kettle to notice).
- Optional: a **magnetic reed switch** for the front door.

## Wiring

| Sensor | Pi pin |
|---|---|
| PIR **VCC** | 5V (pin 2) |
| PIR **GND** | GND (pin 6) |
| PIR **OUT** | GPIO17 (pin 11): one GPIO per PIR |
| Reed switch, one wire | GPIO27 (pin 13) |
| Reed switch, other wire | GND (pin 14) |

The reed switch uses the Pi's internal pull-up. When the door opens, the switch opens, and Kettle records `front door opened`.

## Install

```bash
sudo apt update && sudo apt install -y python3-venv python3-gpiozero git
git clone https://github.com/ashfaqstu/kettle && cd kettle
python3 -m venv --system-site-packages .venv          # system site-packages gives the venv gpiozero
.venv/bin/pip install -r requirements.txt
```

Tell Kettle which sensor is where. Create `sensors.json` in the repo folder:

```json
{"gpio": [
  {"pin": 17, "kind": "motion", "room": "Kitchen"},
  {"pin": 22, "kind": "motion", "room": "Bathroom"},
  {"pin": 27, "kind": "door"}
]}
```

Rooms: `Kitchen`, `LivingRoom`, `Bathroom`, `Bedroom`, `DiningRoom`.

## Run

```bash
.venv/bin/python -m kettle start --lan --no-browser
```

It prints the address for the family phones, e.g. `http://192.168.1.40:8780/phone/rahim`. Open
that on each phone and add it to the home screen. The badge on every screen says `LIVE · Raspberry Pi: GPIO17 motion in Kitchen, …`.

### Start on boot (systemd)

```ini
# /etc/systemd/system/kettle.service
[Unit]
Description=Kettle
After=network-online.target

[Service]
WorkingDirectory=/home/pi/kettle
ExecStart=/home/pi/kettle/.venv/bin/python -m kettle start --lan --no-browser
Restart=always
User=pi

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now kettle
```

## No Pi? Any phone or laptop is a sensor
Open `/sensor` on a spare phone or laptop and pick the room. Its camera becomes a motion sensor. Motion is
worked out on that device, frames are discarded, and only "movement in the kitchen at 10:42" reaches Kettle.
Browsers only allow the camera on `localhost` or HTTPS, so on a phone open it through an HTTPS tunnel, or use the Pi with PIR sensors instead.

## First week
Until your home has 7 days of its own, Kettle uses a starter routine learned from a real older adult's
home. In Settings, the family can also ask Kettle to check after a fixed quiet spell (1 h, 30 min, or 2 min for testing).
