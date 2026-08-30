import { useState, useEffect } from 'react';
import { Settings, User, Sun, Moon } from 'lucide-react';

const SPINDLE_STATE_LABEL = {
  running: 'RUNNING',
  faulted: 'FAULTED',
  warning: 'WARNING',
  idle:    'IDLE',
};

export default function Header({ machineState, data, connected, simMode }) {
  const [isDark, setIsDark] = useState(false);

  useEffect(() => {
    if (isDark) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }, [isDark]);
  const spindleRunning = machineState === 'running';
  const plcLive = data?.data_sources?.plc;

  const spindlePill = spindleRunning
    ? { cls: 'pill-green', dot: 'dot-green', text: 'SPINDLE: RUNNING' }
    : { cls: 'pill-red',   dot: 'dot-red',   text: 'SPINDLE: IDLE' };

  const feedLive = data?.axes?.z?.feed > 0 || data?.axes?.x?.feed > 0;

  return (
    <header className="header">
      {/* Brand */}
      <div className="header-brand">
        <img src="/cnc_logo.png" alt="Logo" />
        CNC Lathe Monitoring
      </div>

      <div className="header-divider" />

      {/* System Active */}
      <div className="system-active">
        <span className={`dot dot-${machineState === 'running' ? 'green' : machineState === 'faulted' ? 'red' : 'grey'}`} />
        SYSTEM {machineState === 'running' ? 'ACTIVE' : machineState.toUpperCase()}
      </div>

      <div className="header-divider" />

      {/* Status pills */}
      <div className="header-pills">
        <span className={`pill ${plcLive ? 'pill-green' : 'pill-red'}`}>
          <span className={`dot ${plcLive ? 'dot-green' : 'dot-red'}`} />
          OPC-UA: {plcLive ? 'ACTIVE' : 'OFFLINE'}
        </span>
        <span className={`pill ${feedLive ? 'pill-green' : 'pill-red'}`}>
          <span className={`dot ${feedLive ? 'dot-green' : 'dot-red'}`} />
          FEED: {feedLive ? 'LIVE' : 'IDLE'}
        </span>
        <span className={`pill ${spindlePill.cls}`}>
          <span className={`dot ${spindlePill.dot}`} />
          {spindlePill.text}
        </span>
        {simMode && (
          <span className="pill pill-orange">
            <span className="dot dot-orange" />
            SIM MODE
          </span>
        )}
      </div>

      <div className="header-spacer" />

      {/* Operator */}
      <div className="header-operator">
        <strong>OPERATOR_042</strong>
        <span>/ Shift B</span>
        <div className="avatar">Y</div>
        <button className="icon-btn" title="Toggle Theme" onClick={() => setIsDark(!isDark)}>
          {isDark ? <Moon size={14} /> : <Sun size={14} />}
        </button>
        <button className="icon-btn" title="Settings">
          <Settings size={14} />
        </button>
      </div>
    </header>
  );
}
