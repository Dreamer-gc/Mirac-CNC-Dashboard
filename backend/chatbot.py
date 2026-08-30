"""
backend/chatbot.py — Telemetry-driven Chatbot Query Answerer

Answers natural-language questions about the CNC lathe using live telemetry.
Returns structured responses for the frontend WebSocket. Per PRD §7.3 F15.
"""

import logging
import orjson
from typing import Optional

logger = logging.getLogger(__name__)

# Live telemetry cache — updated by broadcaster each tick
_telemetry_cache: dict = {}


def update_telemetry_cache(data: dict) -> None:
    global _telemetry_cache
    _telemetry_cache = data


def _fmt(val, decimals: int = 1, unit: str = "") -> str:
    if val is None:
        return "---"
    try:
        return f"{round(float(val), decimals)}{unit}"
    except (TypeError, ValueError):
        return str(val)


def _machine_state(data: dict) -> str:
    status = data.get("status", {})
    if status.get("red"):
        return "FAULTED"
    if status.get("yellow"):
        return "WARNING"
    if status.get("green") or status.get("cycle_start"):
        return "RUNNING"
    return "IDLE"


def answer_query(query: str, telemetry: Optional[dict] = None) -> dict:
    """
    Generate a text answer to a machine-state query.
    Returns a dict ready to send as a chatbot_response WebSocket message.
    """
    data = telemetry or _telemetry_cache
    lower = query.lower()

    sp = data.get("spindle", {})
    tool = data.get("tool", {})
    axes = data.get("axes", {})
    energy = data.get("energy_meter") or {}
    sources = data.get("data_sources", {})

    # ── Spindle speed / RPM ──────────────────────────────────────────────────
    if any(k in lower for k in ["speed", "rpm", "spindle speed", "how fast"]):
        rpm = sp.get("speed")
        answer = f"Spindle is running at {_fmt(rpm, 0, ' RPM')}."

    # ── Feed rate ────────────────────────────────────────────────────────────
    elif "feed" in lower:
        zfeed = axes.get("z", {}).get("feed")
        xfeed = axes.get("x", {}).get("feed")
        answer = (
            f"Z-axis feed rate: {_fmt(zfeed, 1, ' mm/min')}. "
            f"X-axis feed rate: {_fmt(xfeed, 1, ' mm/min')}."
        )

    # ── Temperature ──────────────────────────────────────────────────────────
    elif any(k in lower for k in ["temp", "temperature", "hot"]):
        st = sp.get("temperature")
        tt = tool.get("temperature")
        answer = (
            f"Spindle temperature: {_fmt(st, 1, ' °C')}. "
            f"Tool temperature: {_fmt(tt, 1, ' °C')}."
        )

    # ── Vibration ────────────────────────────────────────────────────────────
    elif any(k in lower for k in ["vibration", "vib", "shaking"]):
        sv = sp.get("vibration")
        tv = tool.get("vibration")
        answer = (
            f"Spindle vibration: {_fmt(sv, 3, ' mm/s')}. "
            f"Tool vibration: {_fmt(tv, 3, ' mm/s')}."
        )

    # ── X axis ───────────────────────────────────────────────────────────────
    elif "x axis" in lower or ("x" in lower and "position" in lower):
        xv = axes.get("x", {}).get("value")
        answer = f"X axis (cross) position: {_fmt(xv, 3, ' mm')}."

    # ── Z axis ───────────────────────────────────────────────────────────────
    elif "z axis" in lower or ("z" in lower and "position" in lower):
        zv = axes.get("z", {}).get("value")
        answer = f"Z axis (longitudinal) position: {_fmt(zv, 3, ' mm')}."

    # ── Axis positions (both) ─────────────────────────────────────────────────
    elif "position" in lower or "axis" in lower or "coordinate" in lower:
        xv = axes.get("x", {}).get("value")
        zv = axes.get("z", {}).get("value")
        answer = (
            f"X axis: {_fmt(xv, 3, ' mm')}, "
            f"Z axis: {_fmt(zv, 3, ' mm')}."
        )

    # ── Tool ─────────────────────────────────────────────────────────────────
    elif "tool" in lower:
        tn = tool.get("number")
        tt = tool.get("temperature")
        answer = (
            f"Active tool: T{tn if tn is not None else '--'}. "
            f"Tool temperature: {_fmt(tt, 1, ' °C')}."
        )

    # ── Machine state / status ───────────────────────────────────────────────
    elif any(k in lower for k in ["state", "status", "running", "what is", "how is"]):
        state = _machine_state(data)
        plc = "connected" if sources.get("plc") else "disconnected"
        answer = f"Machine is currently {state}. PLC is {plc}."

    # ── Energy / power ───────────────────────────────────────────────────────
    elif any(k in lower for k in ["energy", "power", "kwh", "electricity"]):
        if energy:
            pw = energy.get("power")
            kwh = energy.get("kwh")
            answer = f"Power consumption: {_fmt(pw, 1, ' W')}. Total energy: {_fmt(kwh, 2, ' kWh')}."
        else:
            answer = "Energy meter data is not available."

    # ── General overview / hello / help ─────────────────────────────────────
    elif any(k in lower for k in ["hello", "hi", "help", "what can", "overview"]):
        state = _machine_state(data)
        rpm = sp.get("speed")
        answer = (
            f"Hi! Machine is {state}. "
            f"Spindle: {_fmt(rpm, 0, ' RPM')}. "
            "I can answer questions about spindle speed, feed rates, axis positions, "
            "temperatures, vibration, tool info, and machine state."
        )

    # ── Fallback ─────────────────────────────────────────────────────────────
    else:
        answer = (
            "I can answer questions about spindle speed, feed rate, axis positions, "
            "temperature, vibration, tool info, energy consumption, and machine status. "
            "Try asking one of those!"
        )

    return {
        "type": "chatbot_response",
        "query": query,
        "answer": answer,
    }


def answer_to_ws(query: str, telemetry: Optional[dict] = None) -> str:
    """Return the chatbot_response as a JSON string for WebSocket send."""
    return orjson.dumps(answer_query(query, telemetry)).decode("utf-8")
