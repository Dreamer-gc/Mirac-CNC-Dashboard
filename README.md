# ⚙️ Mirac CNC Digital Twin & Control Dashboard

A modern, real-time industrial digital twin and remote monitoring dashboard for the **Mirac CNC Lathe**. Built for industrial IoT monitoring, live 3D visualization, OPC UA hardware integration, and voice-assisted machine operation.

---

## 📑 Table of Contents
1. [Overview & Architecture](#-overview--architecture)
2. [How It Works (System Workflow)](#-how-it-works-system-workflow)
3. [Key Modules & File Context Links](#-key-modules--file-context-links)
4. [Prerequisites & Requirements](#-prerequisites--requirements)
5. [Getting Started (Step-by-Step Setup)](#-getting-started-step-by-step-setup)
6. [Hardware & OPC UA Tag Integration](#-hardware--opc-ua-tag-integration)
7. [Voice AI & Intent Router Flow](#-voice-ai--intent-router-flow)
8. [Git Repository Guide](#-git-repository-guide)

---

## 🏗️ Overview & Architecture

The system consists of two primary layers that communicate over a high-performance, low-latency **WebSocket** connection:

```mermaid
graph TD
    A[Mirac CNC Lathe / PLC] <-->|OPC UA Protocol<br>TCP :4840| B[Python FastAPI Backend]
    B <-->|WebSocket @ 10Hz<br>JSON Snapshot / Delta| C[React 3D Twin Dashboard]
    D[Operator Voice / Audio] -->|Base64 WebM Audio| B
    B -->|Whisper Transcription & Intent Routing| C
```

1. **Backend (Python / FastAPI / OPC UA)**
   - Connects to the physical CNC machine via the industrial **OPC UA** protocol (`asyncua`).
   - Polls high-frequency sensor readings (spindle speed, vibration, temperature, axis positions).
   - Broadcasts real-time JSON telemetry snapshots and diff-compressed deltas at **10 Hz** (100ms interval).
   - Validates safety constraints and triggers machine control tags (Start, Stop, Reset, Jog, Coolant, Lamp).
   - Processes operator voice commands via **OpenAI Whisper** and a safety-focused intent classifier.

2. **Frontend (React 18 / Three.js / Vite)**
   - Renders an interactive **3D Digital Twin** with real-time axis coordinates, spindle rotation, and fault states.
   - Provides an industrial CNC control deck (Machine Modes, Aux Controls, Jog pad, Cycle Start/Stop).
   - Features **Mirac AI Copilot** for natural-language telemetry querying and voice dispatch.
   - Includes seamless **Dark / Light theme toggling** matching the industrial UI design specification.

---

## 🔄 How It Works (System Workflow)

### 1. Telemetry Ingestion & Streaming Loop
- On startup, [`opcua_client.py`](backend/opcua_client.py) establishes an asynchronous TCP connection with the machine PLC (`opc.tcp://10.10.14.102:4840`).
- Every 100ms, the client reads machine tags: Spindle RPM, X/Z axis positions, feed rate, and vibration/temperature sensors.
- [`delta.py`](backend/delta.py) computes changes since the last tick.
- [`broadcaster.py`](backend/broadcaster.py) streams full `snapshot` or `delta` payloads across all active WebSockets.
- [`useTelemetry.js`](dashboard/src/hooks/useTelemetry.js) in React automatically reconciles changes into the frontend state tree.

### 2. Remote Command & Safety Interlocks
- When a user presses a control button in [`BottomBar.jsx`](dashboard/src/components/BottomBar.jsx) or [`RightPanel.jsx`](dashboard/src/components/RightPanel.jsx), a WebSocket payload is dispatched (`{ "type": "command", "cmd": "start" }`).
- [`command_handler.py`](backend/command_handler.py) validates the command against current state:
  - Prevents starting if the machine is already running or faulted.
  - Checks the optional authorization key (`START_KEY`).
- Once validated, the backend pulses the corresponding OPC UA boolean tag for `0.5s` and returns a `command_ack`.

### 3. Voice AI & Telemetry Query Workflow
- Operators can press the microphone in [`MiracChatbot.jsx`](dashboard/src/components/MiracChatbot.jsx) to record audio.
- Audio is sent as base64 to [`whisper_transcriber.py`](backend/whisper_transcriber.py) for server-side speech recognition.
- [`intent_router.py`](backend/intent_router.py) uses word-boundary regexes to classify the query as either a:
  - **Command:** (e.g., *"start the machine"*, *"spindle stop"*) $\rightarrow$ Routed directly to the command validator.
  - **Query:** (e.g., *"what is the spindle speed?"*, *"is the machine running?"*) $\rightarrow$ Handled by [`chatbot.py`](backend/chatbot.py) using the latest cached live telemetry.

---

## 📂 Key Modules & File Context Links

### 🐍 Backend (`/backend`)
| File | Description |
| :--- | :--- |
| [`backend/main.py`](backend/main.py) | Application entry point; initializes FastAPI, WebSocket routes (`/ws/mirac`), and health checks. |
| [`backend/opcua_client.py`](backend/opcua_client.py) | Async OPC UA client; manages tag subscriptions, polling loops, and pulse writes. |
| [`backend/broadcaster.py`](backend/broadcaster.py) | 10Hz WebSocket broadcaster managing active client connections and streaming. |
| [`backend/command_handler.py`](backend/command_handler.py) | Validates and executes CNC commands (Start, Stop, Reset, Spindle, Jog, Coolant). |
| [`backend/chatbot.py`](backend/chatbot.py) | Generates natural language responses for queries using live telemetry data. |
| [`backend/intent_router.py`](backend/intent_router.py) | Regex intent router classifying voice inputs into commands vs status queries. |
| [`backend/whisper_transcriber.py`](backend/whisper_transcriber.py) | Audio processor transcribing base64 audio with OpenAI Whisper. |
| [`backend/simulator.py`](backend/simulator.py) | Synthetic telemetry generator used when running without a physical machine (`SIMULATE=true`). |
| [`backend/config.py`](backend/config.py) | Pydantic configuration loader for environment variables and authorization keys. |

### ⚛️ Frontend (`/dashboard`)
| File | Description |
| :--- | :--- |
| [`dashboard/src/App.jsx`](dashboard/src/App.jsx) | Main dashboard component orchestrating layout panels and global telemetry state. |
| [`dashboard/src/hooks/useTelemetry.js`](dashboard/src/hooks/useTelemetry.js) | React hook managing WebSocket connections, auto-reconnect, and delta merging. |
| [`dashboard/src/components/Header.jsx`](dashboard/src/components/Header.jsx) | Header bar with connection pills, operator info, and Dark/Light mode toggle. |
| [`dashboard/src/components/TwinViewer.jsx`](dashboard/src/components/TwinViewer.jsx) | Three.js / React Three Fiber interactive 3D digital twin viewport. |
| [`dashboard/src/components/MiracChatbot.jsx`](dashboard/src/components/MiracChatbot.jsx) | AI Copilot conversational UI with Whisper voice recording and answer highlights. |
| [`dashboard/src/components/RightPanel.jsx`](dashboard/src/components/RightPanel.jsx) | Real-time X/Z axis positions, feed rate gauges, and Remote Start/Stop modal. |
| [`dashboard/src/components/BottomBar.jsx`](dashboard/src/components/BottomBar.jsx) | CNC control deck: Machine modes, Aux buttons (Lamp/Coolant), 4-way Jog pad. |
| [`dashboard/src/index.css`](dashboard/src/index.css) | Complete design token system with full Dark/Light theme variable support. |

---

## 📦 Prerequisites & Requirements

- **Python:** 3.10, 3.11, 3.12, or 3.14
- **Node.js:** v18.0+ & npm
- **OPC UA Server:** Mirac CNC Lathe PLC running at `opc.tcp://10.10.14.102:4840` (or `SIMULATE=true` in `.env`)

---

## 🚀 Getting Started (Step-by-Step Setup)

> **Important:** Run the Backend and Frontend in **two separate terminal windows**.

### 1. Start the Backend (Terminal 1)

Make sure your terminal is inside the **`Mirac-CNC-Dashboard`** root directory:

```powershell
# 1. Navigate to the project root
cd "d:\Robofest Hackathon project\Final\Mirac-CNC-Dashboard"

# 2. Install dependencies (first time only)
pip install -r backend/requirements.txt
pip install websockets "uvicorn[standard]"

# 3. Start the FastAPI server
uvicorn backend.main:app --reload --port 8000
```
*Backend is live at:* `http://localhost:8000` *(WebSocket endpoint: `ws://localhost:8000/ws/mirac`)*

---

### 2. Start the Frontend (Terminal 2)

Open a second terminal and navigate to the **`dashboard`** directory:

```powershell
# 1. Navigate to the frontend directory
cd "d:\Robofest Hackathon project\Final\Mirac-CNC-Dashboard\dashboard"

# 2. Install Node dependencies (first time only)
npm install

# 3. Start the Vite React development server
npm run dev
```
*Frontend will open at:* `http://localhost:5173`

---

## 🏷️ Hardware & OPC UA Tag Integration

The system maps directly to the Mirac CNC lathe's internal tags (Namespace index `ns=4`):

- **Read Telemetry Tags:**
  - `Spindle_Speed`, `Spindle_Temperature`, `Spindle_Vibration`
  - `Tool_Number`, `Tool_Temperature`, `Tool_Vibration`
  - `Axis_X_Position`, `Axis_X_Feed`, `Axis_Z_Position`, `Axis_Z_Feed`
  - `Machine_Status_Red`, `Machine_Status_Yellow`, `Machine_Status_Green`
- **Control Write Tags (0.5s Pulses):**
  - `Control_Start`, `Control_Stop`, `Control_Reset`
  - `Control_Jog_X_Up`, `Control_Jog_X_Down`, `Control_Jog_Z_Left`, `Control_Jog_Z_Right`
  - `Control_Lamp`, `Control_Coolant`, `Control_Chuck`, `Control_Tailstock`

*(Refer to [`MIRAC_Tag_List.pdf`](MIRAC_Tag_List.pdf) and [`PRD`](CNC-Lathe-Digital-Twin-Dashboard-PRD.md) for complete hardware node IDs).*

---

## 🔒 Authorization Keys

By default, `START_KEY` is not set (`""`), allowing any confirmation input in the Start modal.
To lock down machine start authorization, create a `backend/.env` file:
```env
START_KEY=MIRAC_SECRET_2026
```

---

## 🐙 Git Repository Guide

The `.git` repository is located inside the **`Mirac-CNC-Dashboard`** folder. 

When pushing your commits to GitHub or your remote origin, make sure to run `git push` inside this directory:

```powershell
cd "d:\Robofest Hackathon project\Final\Mirac-CNC-Dashboard"
git push origin main
```