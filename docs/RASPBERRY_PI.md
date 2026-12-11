# Kettle on a Raspberry Pi

The Pi sits in Mum's home on the Wi-Fi and runs Kettle. It senses with **a USB webcam** (as a motion
detector only), **PIR motion sensors**, a **door switch**, or any mix of them. The family's phones open
Kettle from the Pi over the same Wi-Fi.

```
 USB webcam ──┐                       ┌─ Rahim's phone   http://<pi>:8780/phone/rahim
 PIR (GPIO) ──┼── Raspberry Pi ── Wi-Fi ── Nadia's phone   http://<pi>:8780/phone/nadia
 door (GPIO) ─┘   (Kettle + Relate)   └─ Mum's phone/tablet http://<pi>:8780/phone/mum
```

## 1. The Pi
- Raspberry Pi 3, 4, 5 or Zero 2 W with **64-bit** Raspberry Pi OS. `uname -m` must print `aarch64`, because Relate ships an `aarch64` wheel.
- Connect it to the home Wi-Fi when flashing (Raspberry Pi Imager → *Edit settings* → Wi-Fi, and enable SSH). Or later: `sudo raspi-config` → *System* → *Wireless LAN*.
- Find its address with `hostname -I` (e.g. `192.168.0.120`). Ask the router for a fixed IP so the phones' links don't change.

## 2. Install Kettle

```bash
sudo apt update && sudo apt install -y python3-venv python3-gpiozero git
git clone https://github.com/ashfaqstu/kettle && cd kettle
python3 -m venv --system-site-packages .venv          # system site-packages gives the venv gpiozero
.venv/bin/pip install -r requirements.txt              # includes OpenCV for the webcam
```

## 3. Tell Kettle where each sensor is: `sensors.json`

**A USB webcam only** (plug it into the Pi and point it at the kitchen):

```json
{"camera": [{"index": 0, "room": "Kitchen"}]}
```

Check the camera is seen with `ls /dev/video*`. With no `sensors.json` at all, a Pi with `/dev/video0` uses it as the Kitchen sensor automatically.

**A webcam plus GPIO sensors:**

```json
{"camera": [{"index": 0, "room": "Kitchen"}],
 "gpio":   [{"pin": 17, "kind": "motion", "room": "Bathroom"},
            {"pin": 27, "kind": "door"}]}
```

- Rooms: `Kitchen`, `LivingRoom`, `Bathroom`, `Bedroom`, `DiningRoom`.
- `"sensitivity"` (default `0.012`, the share of the picture that must change) can be added to a camera if a curtain or the TV triggers it.

**What the webcam does:** it compares tiny 160×120 grey frames in memory, about six times a second, and throws them away. Only "movement in the kitchen at 10:42" reaches Kettle, at most once every 8 seconds. Nothing is recorded, saved or sent. Point it at the kettle, not at the bed or the bathroom.

**GPIO wiring:**

| Sensor | Pi pin |
|---|---|
| PIR VCC / GND / OUT | 5V (pin 2) / GND (pin 6) / GPIO17 (pin 11) |
| Door reed switch | GPIO27 (pin 13) and GND (pin 14). The internal pull-up is used; opening the door = event |

## 4. Run

```bash
.venv/bin/python -m kettle start --lan --no-browser
```

It prints, for example:

```
Family phones on the same Wi-Fi: http://192.168.0.120:8780/phone/rahim
```

- Open that on each phone (`/phone/rahim`, `/phone/nadia`, `/phone/sara`; Mum: `/phone/mum`) and choose *Add to Home Screen*.
- Every screen shows the badge `LIVE · camera 0 as Kitchen motion sensor + Raspberry Pi: GPIO17 …`.

**Start on boot:**

```ini
# /etc/systemd/system/kettle.service
[Unit]
Description=Kettle
After=network-online.target
Wants=network-online.target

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
journalctl -u kettle -f        # watch it
```

## 5. When the family isn't on the home Wi-Fi
Sara lives in another city. Install [Tailscale](https://tailscale.com) on the Pi and on the family's phones. Each phone then reaches `http://<pi-tailscale-name>:8780/phone/sara` from anywhere, with no port opened on the router.

## 6. The first week
- Until the home has 7 complete days of its own, Kettle uses a starter routine learned from a real older adult's home (CASAS). After that it learns from this home's own days, which are stored in Relate on the Pi.
- For testing, a family member can set *Settings → When to check on Mum → 2 min* and *Wait 1 min per step*.

## Without a Pi
Any laptop can be the hub in the same way: create `sensors.json` with `{"camera": [{"index": 0, "room": "Kitchen"}]}` and run `python -m kettle start --lan`. Or open `/sensor` in a browser and pick the room.
