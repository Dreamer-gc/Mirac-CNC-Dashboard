"""
backend/delta.py — WebSocket Message Builders
Ported and adapted from previous mirac_broadcaster implementation.
"""

import orjson


def build_snapshot_message(data: dict) -> str:
    """Full state snapshot — sent on first connect and after Modbus refresh."""
    return orjson.dumps({"type": "snapshot", **data}).decode("utf-8")


def build_delta_message(delta: dict) -> str:
    """Only the fields that changed since last broadcast."""
    return orjson.dumps({"type": "delta", **delta}).decode("utf-8")


def build_heartbeat_message(ts: float) -> str:
    """Keep-alive ping when nothing has changed for ~5 seconds."""
    return orjson.dumps({"type": "heartbeat", "timestamp": ts}).decode("utf-8")


def compute_delta(old: dict, new: dict, path: str = "") -> dict:
    """
    Recursively compare two dicts. Returns only the changed leaf values.
    Flat diff sufficient for the telemetry payload shape.
    """
    delta = {}
    all_keys = set(old.keys()) | set(new.keys())
    for key in all_keys:
        old_val = old.get(key)
        new_val = new.get(key)
        if isinstance(new_val, dict) and isinstance(old_val, dict):
            sub = compute_delta(old_val, new_val, path=f"{path}{key}.")
            if sub:
                delta[key] = sub
        elif new_val != old_val:
            delta[key] = new_val
    return delta
