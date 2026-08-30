import { Suspense, useCallback } from 'react';
import { useTelemetry } from './hooks/useTelemetry';
import Header      from './components/Header';
import TwinViewer  from './components/TwinViewer';
import RightPanel  from './components/RightPanel';
import BottomBar   from './components/BottomBar';
import MiracChatbot from './components/MiracChatbot';

// ── Left panel inline (small self-contained sections) ──
function SensorCard({ title, badge, badgeClass, vibration, temperature }) {
  return (
    <div className="panel-section">
      <div className="section-header">
        <span className="section-title"><span className={`dot ${badgeClass.replace('badge', 'dot')}`} /> {title}</span>
        <span className={`badge ${badgeClass}`}>{badge}</span>
      </div>
      <div className="sensor-grid">
        <div className="sensor-item">
          <div className="sensor-item-label">Vibration</div>
          <div className="sensor-item-value">
            {vibration != null ? vibration.toFixed(2) : '---'}
            <span style={{ fontSize: 10, color: 'var(--color-text-muted)', marginLeft: 3 }}>mm/s</span>
          </div>
        </div>
        <div className="sensor-item">
          <div className="sensor-item-label">Temp</div>
          <div className="sensor-item-value">
            {temperature != null ? temperature.toFixed(1) : '---'}
            <span style={{ fontSize: 10, color: 'var(--color-text-muted)', marginLeft: 3 }}>C</span>
          </div>
        </div>
      </div>
    </div>
  );
}

function MachineStatus({ status, plcLive }) {
  const { red = false, yellow = false, green = false } = status || {};
  return (
    <div className="panel-section">
      <div className="section-header">
        <span className="section-title"><span className={`dot dot-${plcLive ? 'green' : 'grey'}`} /> Machine Status</span>
        <span className={`badge ${plcLive ? 'badge-green' : 'badge-grey'}`}>
          {plcLive ? 'PLC LIVE' : 'PLC OFFLINE'}
        </span>
      </div>
      <div className="status-circles">
        {[
          { label: 'RED',    cls: red    ? 'red-on'    : 'red-off'    },
          { label: 'YEL',    cls: yellow ? 'yellow-on' : 'yellow-off' },
          { label: 'GREEN',  cls: green  ? 'green-on'  : 'green-off'  },
        ].map(({ label, cls }) => (
          <div key={label} className="status-circle-wrap">
            <div className={`status-circle ${cls}`} />
            <span className="circle-label">{label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Main App ──
export default function App() {
  const { data, connected, simMode, machineState, cmdLog, sendCommand, sendWSMessage, lastWSMessage } = useTelemetry();

  const spindleRunning = machineState === 'running';
  const spindleBadge = spindleRunning
    ? { text: 'RUNNING', cls: 'badge-green' }
    : { text: 'IDLE',    cls: 'badge-red' };

  const toolActive = data?.tool?.vibration > 0.1;
  const toolBadge = toolActive
    ? { text: 'ACTIVE', cls: 'badge-green' }
    : { text: 'IDLE',   cls: 'badge-grey' };

  // Handle voice command routed from chatbot
  const handleChatbotCommand = useCallback((cmd) => {
    if (cmd === 'start') {
      // Voice start still goes through confirmation via alert (UI modal not accessible here)
      // Just log it — the chatbot message already shows classification
    } else {
      sendCommand(cmd);
    }
  }, [sendCommand]);

  return (
    <div className="app">
      {/* ── Header ── */}
      <Header
        machineState={machineState}
        data={data}
        connected={connected}
        simMode={simMode}
      />

      {/* ── Main Content ── */}
      <div className="main-content">
        <div className="top-row">
          {/* Left Panel */}
          <div className="left-panel card">
            <MachineStatus
              status={data?.status}
              plcLive={data?.data_sources?.plc}
            />
            <SensorCard
              title="Spindle Sensor"
              badge={spindleBadge.text}
              badgeClass={spindleBadge.cls}
              vibration={data?.spindle?.vibration}
              temperature={data?.spindle?.temperature}
            />
            <SensorCard
              title="Tool Sensor"
              badge={toolBadge.text}
              badgeClass={toolBadge.cls}
              vibration={data?.tool?.vibration}
              temperature={data?.tool?.temperature}
            />
            <MiracChatbot
              data={data}
              onCommand={handleChatbotCommand}
              sendWSMessage={sendWSMessage}
              lastWSMessage={lastWSMessage}
            />
          </div>

          {/* Center — 3D Twin */}
          <div className="center-panel card">
            <Suspense fallback={
              <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center',
                            background: 'var(--color-surface)', color: 'var(--color-text-muted)', fontSize: 12 }}>
                Loading 3D model…
              </div>
            }>
              <TwinViewer
                data={data}
                machineState={machineState}
                connected={connected}
              />
            </Suspense>
          </div>

          {/* Right Panel */}
          <div className="right-panel card">
            <RightPanel
              data={data}
              machineState={machineState}
              sendCommand={sendCommand}
              cmdLog={cmdLog}
            />
          </div>
        </div>

        {/* ── Bottom Bar ── */}
        <BottomBar
          data={data}
          sendCommand={sendCommand}
          machineState={machineState}
        />
      </div>
    </div>
  );
}
