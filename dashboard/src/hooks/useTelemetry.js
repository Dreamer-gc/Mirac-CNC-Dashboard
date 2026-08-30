import { useState, useEffect, useRef, useCallback } from 'react';

// WebSocket URL — point this at your FastAPI backend
const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws/mirac';
const RECONNECT_INTERVAL_MS = 3000;
const SIMULATION_INTERVAL_MS = 250;

// ───────── Initial Empty State ─────────
function getEmptyState() {
  return {
    timestamp: Date.now() / 1000,
    data_sources: { plc: false, vibit1: false, vibit2: false, vibit3: false },
    status: {
      red: false, yellow: false, green: false,
      cycle_start: false, cycle_stop: false, pneumatic_chuck: false,
    },
    spindle: { speed: 0, temperature: 0, vibration: 0 },
    tool: { number: 1, temperature: 0, vibration: 0, reboot_count: 0 },
    axes: { x: { value: 0, feed: 0 }, z: { value: 0, feed: 0 } },
    energy_meter: null,
    _simulated: false,
  };
}

// ───────── Deep merge for delta messages ─────────
function deepMerge(base, delta) {
  const result = { ...base };
  for (const key of Object.keys(delta)) {
    if (delta[key] !== null && typeof delta[key] === 'object' && !Array.isArray(delta[key])
        && typeof base[key] === 'object' && base[key] !== null) {
      result[key] = deepMerge(base[key], delta[key]);
    } else {
      result[key] = delta[key];
    }
  }
  return result;
}

// ───────── Main hook ─────────
export function useTelemetry() {
  const [data, setData]               = useState(getEmptyState());
  const [connected, setConnected]     = useState(false);
  const [simMode, setSimMode]         = useState(false);
  const [cmdLog, setCmdLog]           = useState([]);
  const [lastWSMessage, setLastWSMessage] = useState(null);

  const wsRef           = useRef(null);
  const reconnectRef    = useRef(null);
  const dataRef         = useRef(data);

  dataRef.current    = data;

  // ── WebSocket connection ──
  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;
    try {
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        setSimMode(false);
      };

      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.type === 'snapshot') {
            setData(msg.data || msg);
          } else if (msg.type === 'delta') {
            setData(prev => deepMerge(prev, msg.data || msg));
          } else if (msg.type === 'heartbeat') {
            // keep-alive — no state change needed
          } else if (msg.type === 'command_ack') {
            setCmdLog(prev => {
              const updated = prev.map(e =>
                e.cmd === msg.cmd && e.status === 'pending'
                  ? { ...e, status: msg.status, reason: msg.reason }
                  : e
              );
              return updated;
            });
          } else if (msg.type === 'voice_intent' || msg.type === 'voice_transcript' || msg.type === 'chatbot_response') {
            setLastWSMessage(msg);
          }
        } catch (_) {}
      };

      ws.onclose = () => {
        setConnected(false);
        setSimMode(false);
        reconnectRef.current = setTimeout(connect, RECONNECT_INTERVAL_MS);
      };

      ws.onerror = () => {
        ws.close();
      };

    } catch (_) {
      setSimMode(false);
      reconnectRef.current = setTimeout(connect, RECONNECT_INTERVAL_MS);
    }
  }, []);

  // ── Init ──
  useEffect(() => {
    connect();

    return () => {
      clearTimeout(reconnectRef.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  // ── Send command ──
  const sendCommand = useCallback((cmd, params = {}, extraFields = {}) => {
    const entry = {
      id: Date.now(),
      cmd,
      status: 'pending',
      ts: new Date().toISOString(),
      params,
      ...extraFields,
    };

    setCmdLog(prev => [entry, ...prev].slice(0, 20));

    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'command',
        cmd,
        params,
        ...extraFields,
      }));
    } else {
      // Simulation: auto-confirm after 800ms
      setTimeout(() => {
        setCmdLog(prev =>
          prev.map(e => e.id === entry.id ? { ...e, status: 'confirmed' } : e)
        );
      }, 800);
    }

    return entry.id;
  }, []);

  // ── Send generic WS message (e.g. for voice) ──
  const sendWSMessage = useCallback((payload) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
    }
  }, []);

  // ── Derived machine state ──
  const machineState = (() => {
    if (!data?.status) return 'idle';
    const { red, yellow, green } = data.status;
    if (red)    return 'faulted';
    if (green)  return 'running';
    if (yellow) return 'warning';
    return 'idle';
  })();

  return {
    data,
    connected,
    simMode,
    machineState,
    cmdLog,
    sendCommand,
    sendWSMessage,
    lastWSMessage,
  };
}
