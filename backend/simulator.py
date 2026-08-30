"""
backend/simulator.py — Realistic CNC Lathe Telemetry Simulator

Generates time-varying fake data that mimics a running Mirac CNC lathe.
Used when SIMULATE=true in config, or when OPC UA is unreachable.
The simulator transitions through machine states (idle → running → idle)
and produces correlated sensor values (vibration rises with RPM, etc.).
"""

import math
import time
import random


class MiracSimulator:
    """Stateful simulator for Mirac CNC lathe telemetry."""

    STATES = ["idle", "running", "warning", "faulted"]

    def __init__(self):
        self._t0 = time.time()
        self._state = "idle"
        self._state_start = time.time()
        self._spindle_rpm = 0.0
        self._target_rpm = 0.0
        self._x_pos = -43.147
        self._z_pos = -24.720
        self._x_feed = 0.0
        self._z_feed = 0.0
        self._spindle_temp = 28.5
        self._tool_temp = 29.1
        self._cycle = 0  # auto-cycle counter

    def _elapsed(self) -> float:
        return time.time() - self._t0

    def _state_age(self) -> float:
        return time.time() - self._state_start

    def _transition(self):
        """Periodically auto-advance through machine states."""
        age = self._state_age()
        if self._state == "idle" and age > 8:
            self._state = "running"
            self._target_rpm = random.uniform(1800, 3600)
            self._state_start = time.time()
            self._cycle += 1
        elif self._state == "running" and age > 20:
            # Occasionally go to warning, usually back to idle
            if random.random() < 0.15:
                self._state = "warning"
            else:
                self._state = "idle"
            self._target_rpm = 0.0
            self._state_start = time.time()
        elif self._state == "warning" and age > 5:
            self._state = "idle"
            self._state_start = time.time()

    def _update_spindle(self):
        """Smooth RPM ramp toward target."""
        diff = self._target_rpm - self._spindle_rpm
        self._spindle_rpm += diff * 0.12 + random.uniform(-5, 5)
        self._spindle_rpm = max(0.0, self._spindle_rpm)

    def _update_axes(self):
        """Axes drift slowly when running."""
        if self._state == "running":
            t = self._elapsed()
            self._x_pos = -43.147 + 8.0 * math.sin(t * 0.08)
            self._z_pos = -24.720 + 15.0 * math.sin(t * 0.05 + 1.2)
            speed_factor = self._spindle_rpm / 3600.0
            self._x_feed = round(120.5 * speed_factor + random.uniform(-2, 2), 1)
            self._z_feed = round(80.0 * speed_factor + random.uniform(-2, 2), 1)
        else:
            self._x_feed = 0.0
            self._z_feed = 0.0

    def _update_temps(self):
        """Temperature rises when running."""
        if self._state == "running":
            self._spindle_temp += 0.008 * (self._spindle_rpm / 3600.0) + random.uniform(-0.01, 0.01)
            self._tool_temp += 0.005 * (self._spindle_rpm / 3600.0) + random.uniform(-0.01, 0.01)
        else:
            # Cool down slowly
            self._spindle_temp = max(28.5, self._spindle_temp - 0.003)
            self._tool_temp = max(29.1, self._tool_temp - 0.002)
        self._spindle_temp = round(min(self._spindle_temp, 85.0), 1)
        self._tool_temp = round(min(self._tool_temp, 75.0), 1)

    def snapshot(self) -> dict:
        """Generate one telemetry snapshot. Call at ~10 Hz."""
        self._transition()
        self._update_spindle()
        self._update_axes()
        self._update_temps()

        speed_factor = self._spindle_rpm / 3600.0
        spindle_vib = round(0.05 + 0.45 * speed_factor + random.uniform(-0.01, 0.01), 3)
        tool_vib = round(0.08 + 0.65 * speed_factor + random.uniform(-0.02, 0.02), 3)

        running = self._state == "running"
        warning = self._state == "warning"
        faulted = self._state == "faulted"

        return {
            "timestamp": time.time(),
            "data_sources": {
                "plc": True,
                "vibit1": True,
                "vibit2": True,
                "vibit3": False,
            },
            "status": {
                "red":             faulted,
                "yellow":          warning,
                "green":           running,
                "cycle_start":     running,
                "cycle_stop":      not running,
                "pneumatic_chuck": running,
            },
            "spindle": {
                "speed":       round(self._spindle_rpm, 1),
                "temperature": self._spindle_temp,
                "vibration":   spindle_vib,
            },
            "tool": {
                "number":      2,
                "temperature": self._tool_temp,
                "vibration":   tool_vib,
                "reboot_count": 0,
            },
            "axes": {
                "x": {
                    "value": round(self._x_pos, 3),
                    "feed":  self._x_feed,
                },
                "z": {
                    "value": round(self._z_pos, 3),
                    "feed":  self._z_feed,
                },
            },
            "energy_meter": None,
            "raw": {},
        }

    def set_state(self, state: str):
        """Allow command handler to override simulator state."""
        if state in self.STATES:
            self._state = state
            self._state_start = time.time()
            if state == "running":
                self._target_rpm = random.uniform(2000, 3200)
            else:
                self._target_rpm = 0.0
