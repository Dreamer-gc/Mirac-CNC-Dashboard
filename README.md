# Mirac CNC Digital Twin Dashboard

This project is a real-time digital twin and remote control dashboard for a CNC lathe. It features a React frontend dashboard and a Python FastAPI backend that communicates directly with the physical CNC machine.

## 🏗️ Architecture & How It Works

The system is split into two main pieces that communicate in real-time over a **WebSocket** connection:

### 1. Backend (Python / FastAPI)
- **Location:** `backend/` folder
- **Role:** The brains of the operation and the bridge to the physical machine.
- **Key Files:** 
  - `main.py`: The entry point that sets up the API and WebSocket server.
  - `opcua_client.py`: Connects to the physical CNC machine using the industrial OPC UA protocol.
  - `broadcaster.py`: Constantly grabs telemetry from the machine and blasts it to the frontend 10 times a second.
  - `intent_router.py` & `chatbot.py`: Processes natural language voice commands and queries (the AI Copilot).

### 2. Frontend (React / Vite)
- **Location:** `dashboard/` folder
- **Role:** The visual interface you see in your browser.
- **Key Components:** 
  - `App.jsx`: The main layout connecting the 3D viewer, sensor panels, and chat.
  - `useTelemetry.js`: The React hook that maintains the persistent WebSocket connection to the backend, listening for live data updates.

---

## 🚀 How to Start the Application

You need to run the Backend and the Frontend simultaneously. Open **two separate terminal windows**.

### Terminal 1: Start the Backend (Python)
The backend must be run from the root folder, not inside the backend folder itself.

```powershell
# 1. Navigate to the project root
cd "D:\Robofest Hackathon project\Final\Mirac-CNC-Dashboard"

# 2. Start the FastAPI server using Uvicorn
uvicorn backend.main:app --reload --port 8000
```
*The backend is now running on `http://localhost:8000` and waiting for WebSocket connections.*

### Terminal 2: Start the Frontend (Node/React)
The frontend must be run from inside the `dashboard` folder. (Note: Running `npm run dev` in the backend folder will result in an error since it's a Python folder, not a Node project).

```powershell
# 1. Navigate to the frontend directory
cd "D:\Robofest Hackathon project\Final\Mirac-CNC-Dashboard\dashboard"

# 2. Install dependencies (only required the very first time you run it)
npm install

# 3. Start the React development server
npm run dev
```
*The frontend will start (usually on `http://localhost:5173`). Open that URL in your browser, and it will automatically connect to the backend.*

---

## 🔌 How Everything is Connected (The Data Flow)

1. **Telemetry Loop:** The backend connects to the CNC machine. Every 100ms, it reads the machine's speed, temperature, and position, packages it into a JSON message, and sends it through the WebSocket to the React dashboard.
2. **Issuing Commands:** When you click "START" in the dashboard, React sends a message like `{ "type": "command", "cmd": "start" }` over the WebSocket. The backend receives this, validates it, and triggers the actual machine hardware via OPC UA.
3. **Voice AI (Chatbot):** When you type or speak to the Mirac copilot, the text goes to the backend. The `intent_router.py` decides if you are asking a question (e.g., *"Is the machine running?"*) or giving an order (e.g., *"Start the machine"*). It then either replies with live data or triggers the machine command instantly.