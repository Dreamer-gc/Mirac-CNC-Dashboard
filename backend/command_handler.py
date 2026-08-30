"""
backend/command_handler.py — Command Validation & OPC UA Tag Writes

Validates CNC commands against the current machine state, then pulses
the correct OPC UA control tag. Returns a command_ack message for the
WebSocket. Mirrors the command flow from PRD §7.2 (F6–F11).
"""

import logging
import orjson
from typing import Optional

logger = logging.getLogger(__name__)

# Current machine state inferred from telemetry (updated by broadcaster)
_current_telemetry: dict = {}


def update_telemetry_cache(data: dict) -> None:
    """Called by broadcaster each tick so validator has fresh state."""
    global _current_telemetry
    _current_telemetry = data


def _machine_state(data: Optional[dict] = None) -> str:
    """Derive human-readable state from status flags."""
    d = data or _current_telemetry
    status = d.get("status", {})
    if status.get("red"):
        return "faulted"
    if status.get("yellow"):
        return "warning"
    if status.get("green") or status.get("cycle_start"):
        return "running"
    return "idle"


def validate_command(cmd: str, start_key: str = "", required_start_key: str = "") -> tuple[bool, str]:
    """
    Check whether a command is permissible given current machine state.
    Returns (ok, reason_string).
    """
    state = _machine_state()

    if cmd == "start":
        # Require the shared Start key if one is configured
        if required_start_key and start_key != required_start_key:
            return False, "Invalid or missing Start authorization key"
        if state == "running":
            return False, "Machine is already running"
        if state == "faulted":
            return False, "Cannot start — machine is in fault state. Reset first."

    elif cmd == "stop":
        if state == "idle":
            return False, "Machine is not running"

    elif cmd == "reset":
        pass  # Always allowed

    elif cmd in ("spindle_left", "spindle_stop", "spindle_right"):
        pass  # Always allowed

    elif cmd == "jog":
        pass  # Always allowed

    elif cmd in ("lamp", "coolant", "tool_change", "chuck", "tailstock", "rapid"):
        pass  # Auxiliary commands always allowed

    else:
        return False, f"Unknown command: {cmd}"

    return True, "ok"


def build_ack(cmd: str, status: str, reason: str = "") -> str:
    """Build a command_ack WebSocket message."""
    return orjson.dumps({
        "type": "command_ack",
        "cmd": cmd,
        "status": status,   # "pending" | "confirmed" | "rejected"
        "reason": reason,
    }).decode("utf-8")


async def execute_command(
    cmd: str,
    params: dict,
    opcua_client,
    simulator=None,
    start_key: str = "",
    required_start_key: str = "",
) -> str:
    """
    Validate, then execute a command. Returns the command_ack JSON string.
    opcua_client: OPCUAClient instance (or None in sim mode)
    simulator: MiracSimulator instance (or None in live mode)
    """
    ok, reason = validate_command(cmd, start_key, required_start_key)
    if not ok:
        logger.warning(f"[CMD] Rejected '{cmd}': {reason}")
        return build_ack(cmd, "rejected", reason)

    # Map command → control tag name (matches MIRAC_CONTROL_TAGS in opcua_client.py)
    control_map = {
        "start":         "start",
        "stop":          "stop",
        "reset":         "reset",
        "spindle_left":  "spindle_left",
        "spindle_stop":  "spindle_stop",
        "spindle_right": "spindle_right",
        "rapid":         "rapid",
        "lamp":          "lamp",
        "coolant":       "coolant",
        "tool_change":   "tool_change",
        "chuck":         "chuck",
        "tailstock":     "tailstock",
    }

    logger.info(f"[CMD] Executing '{cmd}' (params={params})")

    if simulator is not None:
        # Simulation mode — just update simulator state
        if cmd == "start":
            simulator.set_state("running")
        elif cmd == "stop":
            simulator.set_state("idle")
        elif cmd == "reset":
            simulator.set_state("idle")
        return build_ack(cmd, "confirmed", "Simulated")

    # Live OPC UA mode
    if cmd == "jog":
        ax = params.get("axis")
        dr = params.get("direction")
        if ax == "x" and dr == "+": control_name = "jog_x_up"
        elif ax == "x" and dr == "-": control_name = "jog_x_down"
        elif ax == "z" and dr == "+": control_name = "jog_z_right"
        elif ax == "z" and dr == "-": control_name = "jog_z_left"
        else: control_name = None
    else:
        control_name = control_map.get(cmd)

    if control_name and opcua_client:
        success, msg = await opcua_client.pulse_tag(control_name, duration=0.5)
        if success:
            return build_ack(cmd, "confirmed", msg)
        else:
            return build_ack(cmd, "rejected", msg)

    return build_ack(cmd, "rejected", "No OPC UA client available")
