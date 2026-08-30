"""
backend/broadcaster.py — WebSocket Broadcast Loop

Reads OPC UA telemetry at 10 Hz (or generates simulated data) and
broadcasts snapshot/delta/heartbeat messages to all connected clients.
Ported and simplified from previous mirac_broadcaster.py.
"""

import asyncio
import copy
import logging
import time
from typing import Set

from fastapi import WebSocket

from .delta import build_snapshot_message, build_delta_message, build_heartbeat_message, compute_delta
from .command_handler import update_telemetry_cache as cmd_update_cache
from .chatbot import update_telemetry_cache as chat_update_cache

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL = 50  # ticks (~5s at 10 Hz)


class MiracBroadcaster:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self.is_broadcasting = False
        self.broadcast_task = None
        self._last_payload: dict = {}
        self._heartbeat_tick: int = 0
        self._opcua_client = None
        self._simulator = None

    def set_opcua_client(self, client) -> None:
        self._opcua_client = client

    def set_simulator(self, sim) -> None:
        self._simulator = sim

    async def connect(self, websocket: WebSocket) -> None:
        try:
            await websocket.accept()
            await asyncio.sleep(0.05)  # let ASGI complete the 101 upgrade
            self.active_connections.add(websocket)
            logger.info(f"[WS] Client connected. Total: {len(self.active_connections)}")

            # Send last known state immediately so new client isn't blank
            if self._last_payload:
                try:
                    await websocket.send_text(build_snapshot_message(self._last_payload))
                except Exception as e:
                    logger.warning(f"[WS] Could not send initial snapshot: {e}")

            # Start broadcast loop on first connection
            if not self.is_broadcasting:
                self.is_broadcasting = True
                self.broadcast_task = asyncio.create_task(self._broadcast_loop())
        except Exception as e:
            logger.error(f"[WS] Connect error: {e}")
            self.active_connections.discard(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.active_connections.discard(websocket)
        logger.info(f"[WS] Client disconnected. Total: {len(self.active_connections)}")
        if not self.active_connections and self.is_broadcasting:
            self.is_broadcasting = False
            if self.broadcast_task:
                self.broadcast_task.cancel()

    async def _read_telemetry(self) -> dict | None:
        """
        Read one telemetry snapshot. Uses OPC UA if connected, simulator otherwise.
        Automatically falls through to sim if OPC UA is disconnected.
        """
        # Try OPC UA first
        if self._opcua_client and self._opcua_client.connected:
            try:
                raw = await self._opcua_client.read_all_tags()
                if raw:
                    return self._build_payload_from_plc(raw)
            except Exception as e:
                logger.warning(f"[Broadcaster] OPC UA read error: {e}")

        # Fall back to returning an offline state (simulation removed)
        return {
            "timestamp": time.time(),
            "data_sources": {
                "plc": False,
                "vibit1": False,
                "vibit2": False,
                "vibit3": False,
            },
            "status": {
                "red": False,
                "yellow": False,
                "green": False,
                "cycle_start": False,
                "cycle_stop": False,
                "pneumatic_chuck": False,
            },
            "spindle": {
                "speed": 0.0,
                "temperature": 0.0,
                "vibration": 0.0,
            },
            "tool": {
                "number": 1,
                "temperature": 0.0,
                "vibration": 0.0,
                "reboot_count": 0,
            },
            "axes": {
                "x": { "value": 0.0, "feed": 0.0 },
                "z": { "value": 0.0, "feed": 0.0 },
            },
            "energy_meter": None,
            "raw": {},
            "_simulated": False
        }

    def _build_payload_from_plc(self, raw: dict) -> dict:
        """Transform flat OPC UA tag dict → structured dashboard payload."""
        def _f(val, default=None):
            if val is None:
                return default
            try:
                return float(val)
            except (TypeError, ValueError):
                return default

        def _b(val):
            return bool(val) if val is not None else False

        spindle_vib = _f(raw.get("spindle_vibration"), 0.0)
        tool_vib = _f(raw.get("tool_vibration"), 0.0)
        green = _b(raw.get("led_green"))
        red = _b(raw.get("led_red"))
        yellow = _b(raw.get("led_yellow"))

        return {
            "timestamp": time.time(),
            "data_sources": {
                "plc":    True,
                "vibit1": True,
                "vibit2": True,
                "vibit3": False,
            },
            "status": {
                "red":             red,
                "yellow":          yellow,
                "green":           green,
                "cycle_start":     _b(raw.get("cycle_start")),
                "cycle_stop":      _b(raw.get("cycle_stop")),
                "pneumatic_chuck": _b(raw.get("pneumatic_chuck")),
            },
            "spindle": {
                "speed":       _f(raw.get("spindle_speed"), 0.0),
                "temperature": _f(raw.get("spindle_temp"), 0.0),
                "vibration":   spindle_vib,
            },
            "tool": {
                "number":      int(raw.get("tool_number") or 1),
                "temperature": _f(raw.get("tool_temp"), 0.0),
                "vibration":   tool_vib,
                "reboot_count": 0,
            },
            "axes": {
                "x": {
                    "value": _f(raw.get("x_axis_value"), 0.0),
                    "feed":  _f(raw.get("x_axis_feed"), 0.0),
                },
                "z": {
                    "value": _f(raw.get("z_axis_value"), 0.0),
                    "feed":  _f(raw.get("z_axis_feed"), 0.0),
                },
            },
            "energy_meter": None,
            "raw": {},
        }

    async def _broadcast_loop(self) -> None:
        logger.info("[Broadcaster] Broadcast loop started")
        try:
            while self.is_broadcasting and self.active_connections:
                data = await self._read_telemetry()

                if data:
                    # Update caches for command validator and chatbot
                    cmd_update_cache(data)
                    chat_update_cache(data)

                    self._heartbeat_tick += 1
                    is_first = not self._last_payload

                    if is_first:
                        message = build_snapshot_message(data)
                        self._last_payload = copy.deepcopy(data)
                        self._heartbeat_tick = 0
                    else:
                        delta = compute_delta(self._last_payload, data)
                        if delta:
                            delta["timestamp"] = data["timestamp"]
                            message = build_delta_message(delta)
                            self._last_payload = copy.deepcopy(data)
                            self._heartbeat_tick = 0
                        elif self._heartbeat_tick >= HEARTBEAT_INTERVAL:
                            message = build_heartbeat_message(data["timestamp"])
                            self._heartbeat_tick = 0
                        else:
                            await asyncio.sleep(0.1)
                            continue

                    dead: Set[WebSocket] = set()
                    for ws in self.active_connections:
                        try:
                            await ws.send_text(message)
                        except Exception as e:
                            logger.warning(f"[WS] Send failed: {e}")
                            dead.add(ws)
                    for ws in dead:
                        self.disconnect(ws)

                await asyncio.sleep(0.1)  # 10 Hz

        except asyncio.CancelledError:
            logger.info("[Broadcaster] Loop cancelled")
        except Exception as e:
            logger.error(f"[Broadcaster] Loop error: {e}")
        finally:
            self.is_broadcasting = False
            logger.info("[Broadcaster] Broadcast loop stopped")

    def get_last_telemetry(self) -> dict:
        return self._last_payload


# Global singleton
mirac_broadcaster = MiracBroadcaster()
