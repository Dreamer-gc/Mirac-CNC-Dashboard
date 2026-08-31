"""
backend/main.py — FastAPI Application Entry Point

WebSocket endpoint: ws://localhost:8000/ws/mirac
  - Accepts telemetry connections from the React frontend
  - Receives command and voice_input messages from the frontend
  - Broadcasts snapshot/delta/heartbeat telemetry at 10 Hz

REST endpoints:
  GET  /health     → system status
  POST /api/command → REST fallback for commands

Startup:
  uvicorn backend.main:app --reload --port 8000
"""

import asyncio
import logging
import orjson

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from pydantic import BaseModel
from typing import Optional

from .config import settings
from .opcua_client import OPCUAClient
from .broadcaster import mirac_broadcaster
from .command_handler import execute_command
from .intent_router import route_intent, intent_to_dict
from .chatbot import answer_to_ws
from .whisper_transcriber import init_whisper, transcribe_base64
from .database import db_manager

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ─── Global instances ──────────────────────────────────────────────────────────
opcua_client: Optional[OPCUAClient] = None


# ─── Lifespan (startup / shutdown) ────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    global opcua_client

    logger.info("=== Mirac CNC Backend Starting ===")
    
    # Initialize Database Connection
    await db_manager.connect()

    if settings.SIMULATE:
        logger.info("[Startup] SIMULATE=true but simulation mode has been removed.")
    else:
        # Try to connect to the real machine
        logger.info(f"[Startup] Connecting to OPC UA: {settings.MIRAC_OPCUA_URL}")
        opcua_client = OPCUAClient(settings.MIRAC_OPCUA_URL)
        mirac_broadcaster.set_opcua_client(opcua_client)

        connected = await opcua_client.connect()
        if connected:
            logger.info("[Startup] OPC UA connected — live mode active")
        else:
            logger.warning(
                "[Startup] OPC UA connection failed — falling back to simulation. "
                "Set SIMULATE=true in .env to suppress this warning."
            )

    # Pre-load Whisper model in background so first voice request is fast
    asyncio.create_task(_preload_whisper())

    logger.info(f"[Startup] WebSocket endpoint: ws://localhost:{settings.API_PORT}/ws/mirac")
    logger.info(f"[Startup] Health endpoint:    http://localhost:{settings.API_PORT}/health")

    yield  # Application runs

    # ── Shutdown ──────────────────────────────────────────────────────────────
    logger.info("=== Mirac CNC Backend Shutting Down ===")
    if opcua_client:
        await opcua_client.disconnect()
        
    # Disconnect Database
    await db_manager.disconnect()


async def _preload_whisper():
    """Load Whisper in background so it's ready for the first voice request."""
    await asyncio.sleep(2)  # let startup finish first
    try:
        await asyncio.to_thread(init_whisper, settings.WHISPER_MODEL)
    except Exception as e:
        logger.warning(f"[Whisper] Preload failed: {e}")


# ─── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="Mirac CNC Digital Twin API",
    version="2.0.0",
    description="Real-time CNC lathe monitoring and control via OPC UA + WebSocket",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Health endpoint ───────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    opcua_ok = opcua_client.connected if opcua_client else False
    return {
        "status": "ok",
        "opcua_connected": opcua_ok,
        "sim_mode": False,
        "active_ws_connections": len(mirac_broadcaster.active_connections),
        "whisper_model": settings.WHISPER_MODEL,
    }


# ─── REST command fallback ─────────────────────────────────────────────────────
class CommandRequest(BaseModel):
    cmd: str
    params: dict = {}
    start_key: str = ""


@app.post("/api/command")
async def rest_command(req: CommandRequest):
    """REST fallback for commands (WebSocket is preferred)."""
    ack_json = await execute_command(
        cmd=req.cmd,
        params=req.params,
        opcua_client=opcua_client,
        simulator=None,
        start_key=req.start_key,
        required_start_key=settings.START_KEY,
    )
    return orjson.loads(ack_json)


# ─── WebSocket endpoint ────────────────────────────────────────────────────────
@app.websocket("/ws/mirac")
async def websocket_endpoint(ws: WebSocket):
    """
    Main WebSocket endpoint for the dashboard.

    Accepted message types from frontend:
      { "type": "command",     "cmd": "start", "params": {}, "start_key": "" }
      { "type": "voice_input", "transcript": "...", "audio_duration_ms": 1400 }
      { "type": "voice_audio", "audio_b64": "<base64 WAV/WebM>" }  ← Whisper path
      { "type": "ping" }

    Sent by backend:
      { "type": "snapshot" | "delta" | "heartbeat", ... }
      { "type": "command_ack",       "cmd", "status", "reason" }
      { "type": "voice_intent",      "classified_as", "resolved_cmd", "confidence" }
      { "type": "chatbot_response",  "query", "answer" }
    """
    # Optional API key check
    if settings.API_KEY:
        key = ws.query_params.get("key", "")
        if key != settings.API_KEY:
            await ws.close(code=4001, reason="Unauthorized")
            return

    await mirac_broadcaster.connect(ws)

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = orjson.loads(raw)
            except Exception:
                logger.warning(f"[WS] Invalid JSON from client: {raw[:120]}")
                continue

            msg_type = msg.get("type")

            # ── Ping / keepalive ──────────────────────────────────────────────
            if msg_type == "ping":
                await ws.send_text(orjson.dumps({"type": "pong"}).decode())

            # ── Control command ───────────────────────────────────────────────
            elif msg_type == "command":
                cmd = msg.get("cmd", "")
                ack = await execute_command(
                    cmd=cmd,
                    params=msg.get("params", {}),
                    opcua_client=opcua_client,
                    simulator=None,
                    start_key=msg.get("start_key", ""),
                    required_start_key=settings.START_KEY,
                )
                await ws.send_text(ack)
                logger.info(f"[WS] Command '{cmd}' → {ack[:80]}")

            # ── Voice transcript (already transcribed by browser Web Speech API) ─
            elif msg_type == "voice_input":
                transcript = msg.get("transcript", "").strip()
                if not transcript:
                    continue

                logger.info(f"[WS] Voice transcript: '{transcript}'")

                # Classify intent
                intent = route_intent(transcript)
                await ws.send_text(orjson.dumps(intent_to_dict(intent)).decode())

                if intent.classified_as == "command" and intent.resolved_cmd:
                    # Route as command — same validation flow as button presses
                    ack = await execute_command(
                        cmd=intent.resolved_cmd,
                        params={},
                        opcua_client=opcua_client,
                        simulator=None,
                        start_key="",  # voice commands require explicit key via UI
                        required_start_key=settings.START_KEY,
                    )
                    await ws.send_text(ack)

                elif intent.classified_as == "query":
                    # Answer using live telemetry
                    telemetry = mirac_broadcaster.get_last_telemetry()
                    resp = answer_to_ws(transcript, telemetry)
                    await ws.send_text(resp)

                else:
                    # Ambiguous — ask for clarification
                    resp = orjson.dumps({
                        "type": "chatbot_response",
                        "query": transcript,
                        "answer": (
                            "I'm not sure if you want to issue a command or ask a question. "
                            "Could you be more specific? "
                            "(e.g. 'start the machine' or 'what is the spindle speed?')"
                        ),
                    }).decode()
                    await ws.send_text(resp)

            # ── Voice audio (raw audio → Whisper server-side transcription) ───
            elif msg_type == "voice_audio":
                audio_b64 = msg.get("audio_b64", "")
                if not audio_b64:
                    continue

                # Transcribe in background thread (Whisper is CPU/GPU bound)
                transcript = await asyncio.to_thread(transcribe_base64, audio_b64)

                if transcript:
                    # Re-inject as voice_input for routing
                    intent = route_intent(transcript)
                    await ws.send_text(orjson.dumps({
                        "type": "voice_transcript",
                        "transcript": transcript,
                    }).decode())
                    await ws.send_text(orjson.dumps(intent_to_dict(intent)).decode())

                    if intent.classified_as == "query":
                        telemetry = mirac_broadcaster.get_last_telemetry()
                        await ws.send_text(answer_to_ws(transcript, telemetry))
                else:
                    await ws.send_text(orjson.dumps({
                        "type": "chatbot_response",
                        "query": "",
                        "answer": "Sorry, I couldn't transcribe that. Please try again or type your question.",
                    }).decode())

            else:
                logger.debug(f"[WS] Unknown message type: {msg_type}")

    except WebSocketDisconnect:
        logger.info("[WS] Client disconnected normally")
    except Exception as e:
        logger.error(f"[WS] Unexpected error: {e}")
    finally:
        mirac_broadcaster.disconnect(ws)
