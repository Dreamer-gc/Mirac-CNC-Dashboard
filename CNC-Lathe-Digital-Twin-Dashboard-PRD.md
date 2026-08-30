# Product Requirements Document
## Live Digital Twin Dashboard — CNC Lathe (Mirac P.C. Trainer)

**Status:** Draft
**Owner:** Yash
**Last updated:** August 29, 2026

---

## 1. Overview

A web-based dashboard that displays a live, 3D digital twin of the CNC lathe (Mirac P.C. trainer unit), driven in real time by data from the machine's OPC UA server. The dashboard doubles as a control surface — operators can issue commands (start, stop, restart, and other machine functions) directly from the browser, with those commands written back to the machine over the same real-time channel.

The 3D twin is built from the Blender model of the lathe (`digital_twin.blend` — body, tool turret, control cabinet), exported for web rendering and animated using live tag values instead of pre-baked keyframes. An earlier 2D version of the digital twin design exists but is not the basis for this build — see Section 9.

## 2. Problem statement

Right now, observing and operating the lathe requires being physically present at the machine or its native HMI. There's no way to remotely monitor machine state, visualize what the machine is doing in an intuitive 3D form, or issue basic control commands from a browser.

## 3. Goals

- Provide a real-time visual representation (3D twin) of the machine's current physical state (spindle rotation, axis position, tool turret position).
- Surface key machine telemetry (spindle speed, axis coordinates, machine state, faults) in a dashboard alongside the 3D view.
- Allow authorized users to send control commands (start, stop, restart, and other exposed machine functions) from the dashboard.
- Keep the UI state always truthful to actual machine state — never show a command as "done" until the machine confirms it.
- Let users interact by voice: speak either a control command (e.g. "start the spindle") or a question about the machine (e.g. "what's the current spindle speed"), and have the system correctly route each to the right handler without the user having to specify which mode they mean.

## 4. Non-goals

- Full CNC programming / G-code editing from the dashboard.
- Replacing the machine's native safety-rated HMI or physical E-stop.
- Multi-machine fleet management (this PRD covers a single machine instance).

## 5. Users

- **Access model:** The dashboard is not publicly accessible. All users — read-only and control — must authenticate with their own **per-user access key** before the frontend is allowed to open the WebSocket connection or view telemetry. There is no anonymous or open viewing mode.
- **Start authorization:** Sending the **Start** command additionally requires a separate **shared** authorization key, held in common by authorized operators, on top of the user's own per-user key.
- **Primary:** Yash (developer/operator), for development, testing, and demonstration purposes.
- **Secondary (future):** Other students/operators who need visibility or control access, each holding a valid per-user key.

## 6. System architecture

```
Machine (OPC UA server, real machine)
   ↕ (subscribe / tag write)
Backend bridge (Python — asyncua)
   ↕ (WebSocket, JSON messages)
Frontend dashboard (browser)
   - Gauges / charts (telemetry)
   - 3D twin (Three.js, glTF exported from Blender)
   - Control panel (start / stop / restart / custom functions)
   - Mic input → Speech-to-text (faster-whisper) → transcript
                        ↓
                Intent router (backend)
                 ↙                ↘
        Control command                Chatbot query
   (validated → OPC UA, as F6–F11)   (answered from live telemetry
                                       + machine context, spoken/shown back)
```

Data flows down (machine → backend → frontend) for telemetry, and up (frontend → backend → machine) for commands, over the same WebSocket connection. Voice input is transcribed locally, then classified by the intent router before being sent onward as either a control command or a chatbot query — the two paths share the transport but are handled distinctly on arrival.

## 7. Functional requirements

### 7.1 Monitoring (read path)
| ID | Requirement |
|----|-------------|
| F1 | Dashboard connects to backend via WebSocket and receives live telemetry updates (spindle RPM, X/Z axis position, tool turret index, machine state, active faults). |
| F2 | 3D twin updates in real time: spindle mesh rotates at live RPM, compound slide moves along modeled X/Z axes, turret rotates to the active tool position. |
| F3 | Dashboard displays numeric/gauge readouts for key telemetry alongside the 3D view. |
| F4 | Machine state (idle / running / stopped / faulted / e-stopped) is visually distinct in the UI at all times. |
| F5 | Connection loss to the machine or backend is clearly indicated in the UI (not silently frozen on last-known state). |

### 7.2 Control (write path)
| ID | Requirement |
|----|-------------|
| F6 | Dashboard exposes control actions: Start, Stop, Restart, and any additional functions the machine's OPC UA server exposes (e.g. jog, tool change, home axes). |
| F7 | Each control action is sent as a discrete command message over the WebSocket and translated by the backend into a write to the corresponding OPC UA tag. |
| F8 | Backend validates commands against current machine state before forwarding (e.g. reject "Start" if already running). |
| F9 | UI reflects command as "pending" until the machine's actual state tag confirms the change — never optimistically marks a command as complete. |
| F10 | Emergency stop (if exposed via OPC UA) is a single, immediate, no-confirmation action, visually separated from other controls. |
| F11 | Start/Restart require a confirmation step (e.g. hold-to-confirm) before sending. |
| F19 | The Start command additionally requires the user to supply the separate shared Start authorization key; the backend rejects the command if this key is missing or invalid, independent of the user's own per-user login key. |

### 7.3 Voice input & chatbot (intent-routed)
| ID | Requirement |
|----|-------------|
| F12 | Dashboard captures microphone audio and transcribes it to text using live speech-to-text (faster-whisper, GPU-accelerated). |
| F13 | Every transcript is passed to an intent router before any action is taken — the system must classify it as either a **control command** or a **chatbot query** on its own; the user never manually toggles a "command mode" vs. "ask mode." The router is implemented as a small local rules/keyword layer over the fixed set of machine commands, not an LLM-based classifier. |
| F14 | Transcripts classified as control commands are mapped to one of the existing defined actions (F6) and go through the same validation, confirmation, and pending/confirmed flow as button-triggered commands (F8, F9, F11) — voice does not bypass safety gating. |
| F15 | Transcripts classified as chatbot queries are answered using current machine telemetry and static machine/process knowledge (e.g. "what's the spindle doing", "what does this fault code mean"), and answered via text and/or spoken response. The chatbot may hold general conversation, but any query touching Start or machine control is handled by dedicated machine-specific logic rather than open-ended conversational response. |
| F16 | If the router's classification confidence is low, or the transcript is ambiguous between command and query, the system asks for clarification rather than guessing — it never silently executes a control action it isn't confident about. |
| F17 | The user can see the live transcript and the router's classification (command vs. question) before/as a command executes, so misheard or misclassified input is visible and can be cancelled. |
| F18 | Voice-triggered control commands that fall under F10/F11 (e-stop, start/restart) keep the same safety gating as button-triggered ones — voice does not get a shortcut around confirmation for non-e-stop actions. |

### 7.4 Non-functional requirements
| ID | Requirement |
|----|-------------|
| N1 | Telemetry update latency (machine change → UI update) under ~200ms on local network. |
| N2 | Command round-trip (button press → machine acknowledges) is logged and visible to the user (timestamped). |
| N3 | All connections — read-only and control — require a valid per-user access key before the WebSocket connection is accepted; there is no open/anonymous access. The Start command additionally requires the separate shared Start authorization key (F19). |
| N4 | Every command sent is logged with timestamp and (if multi-user) user identity. |
| N5 | Dashboard degrades gracefully on connection loss — no stale state presented as current. |
| N6 | Speech-to-text runs on GPU (faster-whisper, CUDA) for low-latency transcription rather than a slower CPU or round-trip-to-cloud path. |
| N7 | Voice commands are logged the same way as button commands (N4), including the original transcript, for auditability. |

## 8. Command message schema (draft)

**Frontend → Backend**
```json
{ "type": "command", "cmd": "start", "params": {}, "start_key": "<shared authorization key, required only for cmd: start>" }
```

**Backend → Frontend (state update)**
```json
{
  "type": "telemetry",
  "state": "running",
  "spindle_rpm": 1200,
  "axis": { "x": 12.4, "z": -3.1 },
  "tool_index": 2,
  "faults": []
}
```

**Backend → Frontend (command acknowledgment)**
```json
{ "type": "command_ack", "cmd": "start", "status": "pending" | "confirmed" | "rejected", "reason": "..." }
```

**Frontend → Backend (voice transcript)**
```json
{ "type": "voice_input", "transcript": "start the spindle", "audio_duration_ms": 1400 }
```

**Backend → Frontend (routed intent)**
```json
{
  "type": "voice_intent",
  "transcript": "start the spindle",
  "classified_as": "command" | "query" | "ambiguous",
  "resolved_cmd": "start",
  "confidence": 0.93
}
```

**Backend → Frontend (chatbot answer)**
```json
{ "type": "chatbot_response", "query": "what's the spindle doing", "answer": "Spindle is running at 1200 RPM." }
```

## 9. Design

The visual design previously produced (layout, control panel styling, gauge treatments) was built around the earlier 2D twin and is no longer complete on its own — it needs to be reworked so the design is whole again with the 3D twin in place of the old 2D one. Use the reference images already shared for this (the schematic parts layout and the Blender viewport screenshots) as the basis for how the 3D twin should look and sit within the dashboard, rather than treating the design as separately finished.

The website is to be built with Stitch.

An earlier 2D version of the digital twin design exists and should **not** be used as the basis for the 3D twin. The 3D twin is to be built from the current Blender model (`digital_twin.blend`) instead, exported to glTF/GLB per the existing pipeline (Section 6).

## 10. Milestones (proposed)

The backend bridge (Milestone 1) must be built and working before frontend/dashboard integration begins — the frontend depends on a live telemetry stream to build against, so it isn't started until the backend can actually connect to the machine and publish data.

1. **Backend bridge** — OPC UA client connects to the real machine, subscribes to telemetry tags, exposes WebSocket telemetry stream.
2. **Read-only dashboard** — Frontend renders gauges + 3D twin (glTF from Blender) driven by live telemetry, no controls yet.
3. **Command layer** — Add Start/Stop/Restart buttons, backend validation + OPC UA tag writes, shared Start key check (F19), pending/confirmed state handling.
4. **Safety & polish** — Confirmation flows, E-stop handling, connection-loss states, command logging.
5. **Voice & chatbot** — Integrate faster-whisper for live transcription, build the intent router (command vs. query classification), wire routed commands into the existing F6–F11 command flow, and answer query-classified transcripts using live telemetry.
6. **Design integration** — Apply the finished visual design to the working functional dashboard.

## 11. Existing reference materials

The following prior work exists and should be used as a reference when building the new version — not started from scratch:

- **Previous OPC UA control files:** existing code showing how the 2D digital twin was connected to and controlled the machine, including working implementations of Start, Stop, and Restart. Use this as the reference for how the OPC UA tag writes (F6–F7) and command flow should work in the new dashboard.
- **Previous website version:** an earlier version of the dashboard website itself (built for the 2D twin). Use this as a reference for structure/approach where relevant, while building the new 3D-twin version described in this PRD.

### GitHub repository (previous version)

- **Repo:** `[https://github.com/V33R-5H4H/CoEDM-smart-manufacturing-control/]`
- Contains the previous 2D-twin website and the OPC UA control files (Start/Stop/Restart) referenced above.

## 12. Design decisions

- **Control interface:** The Mirac P.C.'s OPC UA server exposes control functions as writable **tags**, not callable methods. F6–F7 are implemented as tag writes rather than method calls.
- **Target environment:** Development and operation target the **real machine**, not a simulator.
- **Access keys:** Access keys are issued **per user** for general dashboard login/access. The **Start** command additionally requires a separate **shared** authorization key (on top of the user's own key) before it will be sent — this is a second, deliberately shared factor specific to starting the machine, distinct from per-user identity.
- **Intent classification (F13):** Voice intent is classified with a **small local rules/keyword layer**, not an LLM-based classifier — more predictable and auditable for a fixed, safety-relevant command set.
- **Chatbot scope (F15):** The chatbot can hold general conversation, but anything touching the **Start** command (or machine control more broadly) is handled by dedicated, machine-specific logic rather than open-ended conversational response.

## 13. Risks

- **Safety:** Any write-capable dashboard introduces risk of unintended machine actuation — mitigated by state validation (F8), confirmation steps (F11), and keeping E-stop authoritative at the machine/native-HMI level regardless of dashboard state.
- **State drift:** If the backend's model of machine state falls out of sync with the real machine, the UI could mislead the operator — mitigated by always deriving displayed state from live tags, never from command intent (F9).
- **Misclassified voice intent:** A question misheard or misclassified as a command (or vice versa) is the main new risk voice input introduces — mitigated by visible transcript + classification before execution (F17), confidence-gated clarification instead of guessing (F16), and voice commands going through the same validation/confirmation path as manual ones (F14, F18).
