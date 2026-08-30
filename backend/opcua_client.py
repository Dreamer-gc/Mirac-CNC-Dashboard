"""
backend/opcua_client.py — OPC UA Connection Manager
Wraps asyncua with auto-reconnect, node caching, and sync-in-thread reads.

Tags from cnc_mirac_station.py (previous version):
  ns=4;i=8   → led_red
  ns=4;i=9   → led_yellow
  ns=4;i=10  → led_green
  ns=4;i=11  → x_axis_value
  ns=4;i=12  → z_axis_value
  ns=4;i=13  → tool_number
  ns=4;i=14  → x_axis_feed
  ns=4;i=15  → z_axis_feed
  ns=4;i=16  → cycle_start   (read)
  ns=4;i=17  → cycle_stop    (read)
  ns=4;i=18  → cycle_reset   (read)
  ns=4;i=19  → tool_temp
  ns=4;i=20  → spindle_temp
  ns=4;i=21  → tool_vibration
  ns=4;i=22  → spindle_vibration
  ns=4;i=23  → pneumatic_chuck
  ns=4;i=24  → spindle_speed

Control tags (pulse True→False):
  ns=4;i=82  → cy_start_remote
  ns=4;i=93  → cy_stop_remote
  ns=4;i=104 → cy_reset_remote

Extended tags (added for dashboard — update node IDs after OPC UA browse):
  ns=4;i=25  → safety_curtain    (assumed — update if different)
  ns=4;i=26  → spindle_left      (assumed — update if different)
  ns=4;i=27  → spindle_stop      (assumed — update if different)
  ns=4;i=28  → spindle_right     (assumed — update if different)
"""

import asyncio
import logging
from typing import Callable, Optional
from asyncua import Client, Node

logger = logging.getLogger(__name__)

# ─── Tag map: name → OPC UA node ID string ────────────────────────────────────
MIRAC_DATA_TAGS: dict[str, str] = {
    # Status LEDs
    "led_red":          "ns=4;i=8",
    "led_yellow":       "ns=4;i=9",
    "led_green":        "ns=4;i=10",
    # Axes
    "x_axis_value":     "ns=4;i=11",
    "z_axis_value":     "ns=4;i=12",
    "x_axis_feed":      "ns=4;i=14",
    "z_axis_feed":      "ns=4;i=15",
    # Tool
    "tool_number":      "ns=4;i=13",
    "tool_temp":        "ns=4;i=19",
    "tool_vibration":   "ns=4;i=21",
    # Spindle
    "spindle_speed":    "ns=4;i=24",
    "spindle_temp":     "ns=4;i=20",
    "spindle_vibration":"ns=4;i=22",
    # Machine state (read-only)
    "cycle_start":      "ns=4;i=16",
    "cycle_stop":       "ns=4;i=17",
    "cycle_reset":      "ns=4;i=18",
    "pneumatic_chuck":  "ns=4;i=23",
    # Extended — assumed node IDs, update after OPC UA browse
    "safety_curtain":   "ns=4;i=25",
}

# Control tags — pulsed True for 0.5s then False
MIRAC_CONTROL_TAGS: dict[str, str] = {
    "start":         "ns=4;i=82",
    "stop":          "ns=4;i=93",
    "reset":         "ns=4;i=104",
    "spindle_left":  "ns=4;i=165",
    "spindle_stop":  "ns=4;i=168",
    "spindle_right": "ns=4;i=167",
    "jog_x_up":      "ns=4;i=151",
    "jog_x_down":    "ns=4;i=150",
    "jog_z_left":    "ns=4;i=152",
    "jog_z_right":   "ns=4;i=377",
    "rapid":         "ns=4;i=366",
    "coolant":       "ns=4;i=212",
    "lamp":          "ns=4;i=289",
    "tool_change":   "ns=4;i=149",
    "chuck":         "ns=4;i=311",
    "tailstock":     "ns=4;i=148",
}


class OPCUAClient:
    """Async OPC UA client with auto-reconnect and node caching."""

    def __init__(self, url: str):
        self.url = url
        self._client: Optional[Client] = None
        self._node_cache: dict[str, Node] = {}
        self._connected = False
        self._reconnect_callbacks: list[Callable] = []
        self._reconnect_task: Optional[asyncio.Task] = None

    @property
    def connected(self) -> bool:
        return self._connected

    def register_reconnect_callback(self, cb: Callable) -> None:
        self._reconnect_callbacks.append(cb)

    async def connect(self) -> bool:
        try:
            self._client = Client(url=self.url)
            await self._client.connect()
            self._connected = True
            self._node_cache.clear()
            logger.info(f"[OPC UA] Connected to {self.url}")
            return True
        except Exception as e:
            self._connected = False
            logger.warning(f"[OPC UA] Connection failed: {e}")
            return False

    async def disconnect(self) -> None:
        self._connected = False
        if self._client:
            try:
                await self._client.disconnect()
            except Exception:
                pass
            self._client = None
        self._node_cache.clear()
        logger.info("[OPC UA] Disconnected")

    async def ensure_connected(self) -> bool:
        """Try to connect if not already connected."""
        if self._connected and self._client:
            return True
        return await self.connect()

    async def read_all_tags(self) -> dict:
        """Read all MIRAC_DATA_TAGS in one async sweep. Returns {} if offline."""
        if not self._connected or not self._client:
            return {}

        # Build node cache on first call
        if not self._node_cache:
            try:
                for name, node_id in MIRAC_DATA_TAGS.items():
                    self._node_cache[name] = self._client.get_node(node_id)
            except Exception as e:
                logger.warning(f"[OPC UA] Failed to build node cache: {e}")
                self._node_cache.clear()
                return {}

        result: dict = {}
        fail_count = 0
        for name, node in list(self._node_cache.items()):
            try:
                val = await node.read_value()
                result[name] = val
            except Exception as e:
                logger.debug(f"[OPC UA] Tag {name} read failed: {e}")
                result[name] = None
                fail_count += 1

        # All tags failed → connection is gone
        if fail_count == len(self._node_cache) and fail_count > 0:
            logger.warning("[OPC UA] All tags failed — marking disconnected")
            self._connected = False
            self._node_cache.clear()
            for cb in self._reconnect_callbacks:
                try:
                    cb()
                except Exception:
                    pass
            # Schedule reconnect
            asyncio.create_task(self._auto_reconnect())
            return {}

        return result

    async def pulse_tag(self, control_name: str, duration: float = 0.5) -> tuple[bool, str]:
        """Write True to a control tag, wait, then write False (command pulse)."""
        if not self._connected or not self._client:
            return False, "OPC UA not connected"

        node_id = MIRAC_CONTROL_TAGS.get(control_name)
        if not node_id:
            return False, f"Unknown control tag: {control_name}"

        try:
            node = self._client.get_node(node_id)
            await node.write_value(True)
            await asyncio.sleep(duration)
            await node.write_value(False)
            logger.info(f"[OPC UA] Pulsed {control_name} ({node_id})")
            return True, f"Pulsed {control_name} successfully"
        except Exception as e:
            logger.error(f"[OPC UA] Pulse {control_name} failed: {e}")
            return False, str(e)

    async def _auto_reconnect(self) -> None:
        """Background task: retry connection every 5s until successful."""
        backoff = 5
        while not self._connected:
            await asyncio.sleep(backoff)
            logger.info(f"[OPC UA] Attempting reconnect to {self.url}...")
            success = await self.connect()
            if success:
                for cb in self._reconnect_callbacks:
                    try:
                        cb()
                    except Exception:
                        pass
                break
            backoff = min(backoff * 1.5, 60)
