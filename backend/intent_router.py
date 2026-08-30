"""
backend/intent_router.py — Keyword-based Voice Intent Classifier

Classifies a voice transcript as either a CNC 'command', a 'query',
or 'ambiguous'. Uses a local rule/keyword layer (not an LLM) per PRD §7.3 F13.
Predictable and auditable for a fixed, safety-relevant command set.
"""

from dataclasses import dataclass
import re
from typing import Optional

# ─── Command keyword groups ────────────────────────────────────────────────────
COMMAND_KEYWORDS: dict[str, list[str]] = {
    "start":         ["start", "begin", "run", "power on", "launch", "go", "cycle start"],
    "stop":          ["stop", "halt", "pause", "end", "kill", "abort", "emergency"],
    "reset":         ["reset", "reboot", "restart", "clear fault", "cycle reset"],
    "spindle_left":  ["spindle left", "rotate left", "left rotation"],
    "spindle_stop":  ["spindle stop", "stop spindle", "halt spindle"],
    "spindle_right": ["spindle right", "rotate right", "right rotation"],
    "jog_x_pos":     ["jog x positive", "x plus", "move x up"],
    "jog_x_neg":     ["jog x negative", "x minus", "move x down"],
    "jog_z_pos":     ["jog z positive", "z plus", "move z forward"],
    "jog_z_neg":     ["jog z negative", "z minus", "move z back"],
}

# ─── Query keyword groups ─────────────────────────────────────────────────────
QUERY_KEYWORDS: list[str] = [
    "speed", "rpm", "spindle", "temperature", "temp", "vibration", "vib",
    "feed", "feed rate", "position", "axis", "x axis", "z axis",
    "status", "state", "tool", "running", "what", "how", "current",
    "show", "tell", "how fast", "how hot", "energy", "power", "kwh",
    "alarm", "fault", "error",
]


@dataclass
class Intent:
    classified_as: str    # "command" | "query" | "ambiguous"
    resolved_cmd: Optional[str]  # e.g. "start" if classified as command
    confidence: float
    transcript: str


def route_intent(transcript: str) -> Intent:
    """
    Classify a voice transcript.
    Returns an Intent with classified_as, resolved_cmd, and confidence.
    """
    lower = transcript.lower().strip()

    # 1. Try to match a command keyword
    best_cmd: Optional[str] = None
    best_score = 0.0
    for cmd, keywords in COMMAND_KEYWORDS.items():
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw)}\b", lower):
                # Longer match = higher confidence
                score = len(kw) / max(len(lower), 1)
                score = min(score + 0.6, 0.95)  # floor confidence at 0.6 for any hit
                if score > best_score:
                    best_score = score
                    best_cmd = cmd

    if best_cmd and best_score >= 0.6:
        return Intent(
            classified_as="command",
            resolved_cmd=best_cmd,
            confidence=round(best_score, 2),
            transcript=transcript,
        )

    # 2. Try to match a query keyword
    query_hits = sum(1 for kw in QUERY_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", lower))
    if query_hits > 0:
        confidence = min(0.6 + 0.08 * query_hits, 0.92)
        return Intent(
            classified_as="query",
            resolved_cmd=None,
            confidence=round(confidence, 2),
            transcript=transcript,
        )

    # 3. Ambiguous — ask for clarification
    return Intent(
        classified_as="ambiguous",
        resolved_cmd=None,
        confidence=0.3,
        transcript=transcript,
    )


def intent_to_dict(intent: Intent) -> dict:
    return {
        "type": "voice_intent",
        "transcript":    intent.transcript,
        "classified_as": intent.classified_as,
        "resolved_cmd":  intent.resolved_cmd,
        "confidence":    intent.confidence,
    }
