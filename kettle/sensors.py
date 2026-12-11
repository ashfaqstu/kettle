"""Live sensors. Every sensor produces the same thing Kettle already understands: Event(at, room, value).

  WebcamSensor   any USB / laptop camera used ONLY as a motion detector: frames are compared in memory
                 and thrown away; no image is ever stored or sent.
  GpioSensor     Raspberry Pi: PIR motion sensors and magnetic door (reed) switches on GPIO pins.

Auto-detect (kettle.sensors.detect), on any computer:
  sensors.json present -> every camera and GPIO sensor listed in it, together
  a Raspberry Pi with a camera at /dev/video0 and no sensors.json -> that camera as the Kitchen sensor
  otherwise -> nothing live (Kettle opens with the recorded CASAS home)
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from .data import DOOR, ROOT, Event

Push = Callable[[Event], None]
CONFIG = ROOT / "sensors.json"   # e.g. {"gpio": [{"pin": 17, "kind": "motion", "room": "Kitchen"}, {"pin": 27, "kind": "door"}]}


class Sensor:
    name = "sensor"

    def start(self, push: Push): ...

    def stop(self): ...


class WebcamSensor(Sensor):
    def __init__(self, room: str = "Kitchen", camera: int = 0, sensitivity: float = 0.012, every_s: float = 8.0):
        self.room, self.camera, self.sensitivity, self.every_s = room, camera, sensitivity, every_s
        self.name = f"camera {camera} as {room} motion sensor"
        self._stop = threading.Event()
        self.ok: bool | None = None
        self.error = ""
        self.last_motion: datetime | None = None

    def start(self, push: Push):
        self._stop.clear()
        threading.Thread(target=self._run, args=(push,), daemon=True, name="webcam").start()

    def _open(self):
        import cv2
        import sys
        if sys.platform.startswith("linux"):
            backends = (cv2.CAP_V4L2, 0)                 # Raspberry Pi / Linux USB webcams
        elif sys.platform == "win32":
            backends = (cv2.CAP_MSMF, cv2.CAP_DSHOW, 0)
        else:
            backends = (0,)
        for backend in backends:
            cap = cv2.VideoCapture(self.camera, backend) if backend else cv2.VideoCapture(self.camera)
            if cap.isOpened() and cap.read()[0]:
                return cap
            cap.release()
        return None

    def _run(self, push: Push):
        try:
            import cv2
        except ImportError:
            self.ok, self.error = False, "OpenCV is not installed (pip install opencv-python-headless)"
            return
        cap = self._open()
        if cap is None:
            self.ok, self.error = False, f"Camera {self.camera} could not be opened"
            return
        self.ok = True
        prev, last_push = None, 0.0
        while not self._stop.is_set():
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.2)
                continue
            g = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(frame, (160, 120)), cv2.COLOR_BGR2GRAY), (7, 7), 0)
            if prev is not None:
                moved = (cv2.absdiff(prev, g) > 22).mean()
                now = time.time()
                if moved > self.sensitivity and now - last_push >= self.every_s:
                    last_push = now
                    self.last_motion = datetime.now()
                    push(Event(self.last_motion, self.room, "ON"))
            prev = g
            del frame
            time.sleep(0.15)
        cap.release()

    def stop(self):
        self._stop.set()


class GpioSensor(Sensor):
    """Raspberry Pi GPIO via gpiozero. PIR: kind 'motion' + room. Reed switch: kind 'door' (opening = event)."""

    def __init__(self, pins: list[dict]):
        self.pins = pins
        self.name = "Raspberry Pi: " + ", ".join(
            f"GPIO{p['pin']} {p['kind']}{' in ' + p['room'] if p.get('room') else ''}" for p in pins)
        self.devices = []
        self.ok: bool | None = None
        self.error = ""

    def start(self, push: Push):
        try:
            from gpiozero import Button, MotionSensor
        except ImportError:
            self.ok, self.error = False, "gpiozero is not installed (sudo apt install python3-gpiozero)"
            return
        for p in self.pins:
            if p["kind"] == "motion":
                d = MotionSensor(p["pin"])
                d.when_motion = lambda room=p["room"]: push(Event(datetime.now(), room, "ON"))
            else:
                d = Button(p["pin"], pull_up=True)
                d.when_released = lambda: push(Event(datetime.now(), DOOR, "OPEN"))
            self.devices.append(d)
        self.ok = True

    def stop(self):
        for d in self.devices:
            d.close()


class BrowserSensor(Sensor):
    """Any phone, tablet or laptop with a browser becomes a room's motion sensor (/sensor page).
    Motion is detected on the device itself; only 'movement in <room> at <time>' is sent here."""

    def __init__(self, room: str = "Kitchen", device: str = "browser"):
        self.room = room
        self.name = f"{device} camera as {room} motion sensor"
        self.ok = True
        self.error = ""
        self.push: Push | None = None
        self.last_motion: datetime | None = None

    def start(self, push: Push):
        self.push = push

    def event(self, room: str | None = None, value: str = "ON"):
        if self.push:
            self.last_motion = datetime.now()
            self.push(Event(self.last_motion, room or self.room, value))

    def stop(self):
        self.push = None


class MultiSensor(Sensor):
    """Several sensors in one home (e.g. a USB webcam in the kitchen + a PIR in the bathroom + the door)."""

    def __init__(self, sensors: list[Sensor]):
        self.sensors = sensors
        self.name = " + ".join(s.name for s in sensors)
        self.ok: bool | None = None
        self.error = ""

    def start(self, push: Push):
        for s in self.sensors:
            s.start(push)
        bad = [s for s in self.sensors if getattr(s, "ok", None) is False]
        self.ok = len(bad) < len(self.sensors)
        self.error = "; ".join(getattr(s, "error", "") for s in bad)

    def stop(self):
        for s in self.sensors:
            s.stop()


def from_config(cfg: dict) -> Sensor | None:
    """{"camera": [{"index": 0, "room": "Kitchen"}], "gpio": [{"pin": 17, "kind": "motion", "room": "Bathroom"},
                                                          {"pin": 27, "kind": "door"}]}"""
    found: list[Sensor] = []
    for c in cfg.get("camera", []):
        found.append(WebcamSensor(room=c.get("room", "Kitchen"), camera=int(c.get("index", 0)),
                                  sensitivity=float(c.get("sensitivity", 0.012))))
    if cfg.get("gpio"):
        found.append(GpioSensor(cfg["gpio"]))
    if not found:
        return None
    return found[0] if len(found) == 1 else MultiSensor(found)


def on_raspberry_pi() -> bool:
    try:
        return "raspberry pi" in Path("/proc/device-tree/model").read_text(errors="ignore").lower()
    except OSError:
        return False


def detect() -> Sensor | None:
    """Live sensors for this computer, or None (then Kettle opens with the recorded CASAS home)."""
    if CONFIG.exists():
        return from_config(json.loads(CONFIG.read_text()))
    if on_raspberry_pi() and Path("/dev/video0").exists():
        return WebcamSensor(room="Kitchen", camera=0)
    return None
