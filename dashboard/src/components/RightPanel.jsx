import { useState } from 'react';
import { Play, Square, RotateCcw } from 'lucide-react';

// ── Format axis value with fixed decimals ──
function fmt(v, d = 3) {
  if (v == null || isNaN(v)) return '---';
  const s = Math.abs(v).toFixed(d);
  return (v < 0 ? '−' : '+') + s;
}

// ── Confirm Start Modal ──
function StartConfirmModal({ onConfirm, onCancel }) {
  const [key, setKey] = useState('');

  return (
    <div className="modal-overlay">
      <div className="modal-box">
        <div className="modal-title">⚠ Confirm START Command</div>
        <div className="modal-desc">
          Starting the CNC machine requires the shared Start authorization key.
          This action will initiate the machine cycle.
        </div>
        <input
          className="modal-input"
          type="password"
          placeholder="Enter Start authorization key…"
          value={key}
          onChange={e => setKey(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && key && onConfirm(key)}
          autoFocus
        />
        <div className="modal-actions">
          <button className="modal-btn modal-btn-cancel" onClick={onCancel}>Cancel</button>
          <button
            className="modal-btn modal-btn-confirm"
            onClick={() => onConfirm(key)}
            disabled={!key}
          >
            Confirm START
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Confirm Restart Modal (hold-to-confirm) ──
function RestartConfirmModal({ onConfirm, onCancel }) {
  const [held, setHeld] = useState(false);
  const [progress, setProgress] = useState(0);
  const intervalRef = { current: null };

  const startHold = () => {
    intervalRef.current = setInterval(() => {
      setProgress(p => {
        if (p >= 100) {
          clearInterval(intervalRef.current);
          onConfirm();
          return 100;
        }
        return p + 5;
      });
    }, 80);
  };
  const endHold = () => {
    clearInterval(intervalRef.current);
    if (progress < 100) setProgress(0);
  };

  return (
    <div className="modal-overlay">
      <div className="modal-box">
        <div className="modal-title">⚠ Confirm RESTART</div>
        <div className="modal-desc">
          Hold the button below for 2 seconds to confirm machine restart.
        </div>
        <div style={{ marginBottom: 16 }}>
          <div className="progress-bar-track" style={{ height: 8, marginBottom: 8 }}>
            <div className="progress-bar-fill" style={{ width: `${progress}%`, background: progress === 100 ? '#16a34a' : '#d97706' }} />
          </div>
          <button
            className="modal-btn modal-btn-confirm"
            style={{ width: '100%', padding: 12, background: progress > 0 ? '#d97706' : '', borderColor: progress > 0 ? '#d97706' : '' }}
            onMouseDown={startHold}
            onMouseUp={endHold}
            onMouseLeave={endHold}
            onTouchStart={startHold}
            onTouchEnd={endHold}
          >
            {progress === 100 ? '✓ Confirmed' : 'Hold to Restart…'}
          </button>
        </div>
        <div className="modal-actions">
          <button className="modal-btn modal-btn-cancel" onClick={onCancel}>Cancel</button>
        </div>
      </div>
    </div>
  );
}

// ── Right Panel ──
export default function RightPanel({ data, machineState, sendCommand, cmdLog }) {
  const [startModal, setStartModal]     = useState(false);
  const [restartModal, setRestartModal] = useState(false);
  const [pendingCmd, setPendingCmd]     = useState(null);

  const z = data?.axes?.z ?? {};
  const x = data?.axes?.x ?? {};
  const feedRate = Math.max(Math.abs(z.feed ?? 0), Math.abs(x.feed ?? 0));
  const feedMax = 300;

  const handleStart = () => {
    if (machineState === 'running') return;
    setStartModal(true);
  };

  const handleStartConfirm = (startKey) => {
    setStartModal(false);
    setPendingCmd('start');
    sendCommand('start', {}, { start_key: startKey });
    setTimeout(() => setPendingCmd(null), 3000);
  };

  const handleStop = () => {
    setPendingCmd('stop');
    sendCommand('stop');
    setTimeout(() => setPendingCmd(null), 2000);
  };

  const handleReset = () => {
    setRestartModal(true);
  };

  const handleRestartConfirm = () => {
    setRestartModal(false);
    setPendingCmd('restart');
    sendCommand('restart');
    setTimeout(() => setPendingCmd(null), 3000);
  };

  return (
    <div className="right-panel">
      {/* ── Z Axis ── */}
      <div className="axis-card">
        <div className="axis-card-header">
          <span className="axis-label axis-label-z">Z</span>
          <span className="axis-sub">LONGITUDINAL</span>
        </div>
        <div className="axis-display">
          <div className="axis-row-label">RAW POS</div>
          <div className="axis-value axis-value-z">
            {fmt(z.value)}
            <span className="axis-unit">mm</span>
          </div>
        </div>
        <div className="axis-smoothed-row">
          <span className="axis-smoothed-label">SMOOTHED</span>
          <span className="axis-smoothed-value">{fmt(z.value)} mm</span>
        </div>
      </div>

      {/* ── X Axis ── */}
      <div className="axis-card">
        <div className="axis-card-header">
          <span className="axis-label axis-label-x">X</span>
          <span className="axis-sub">CROSS</span>
        </div>
        <div className="axis-display">
          <div className="axis-row-label">RAW POS</div>
          <div className="axis-value axis-value-x">
            {fmt(x.value)}
            <span className="axis-unit" style={{ color: 'var(--color-orange)' }}>mm</span>
          </div>
        </div>
      </div>

      {/* ── Feed Rate ── */}
      <div className="feedrate-card">
        <div className="feedrate-header">
          <span className="feedrate-title">Feed Rate</span>
          <span style={{ fontSize: 10, color: 'var(--color-text-subtle)' }}>mm/min</span>
        </div>
        <div className="feedrate-value-row">
          <span className="feedrate-value">{feedRate.toFixed(1)}</span>
          <span className="feedrate-unit">mm/min</span>
        </div>
        <div className="progress-bar-track">
          <div
            className="progress-bar-fill"
            style={{ width: `${Math.min(100, (feedRate / feedMax) * 100)}%` }}
          />
        </div>
        <div className="progress-labels">
          <span>0</span>
          <span>{feedMax}</span>
        </div>
      </div>

      {/* ── Remote CNC Control ── */}
      <div className="remote-card">
        <div className="remote-title">Remote CNC Control</div>
        <div className="remote-buttons">
          <button
            id="btn-start"
            className={`ctrl-btn ctrl-btn-start ${pendingCmd === 'start' ? 'ctrl-btn-pending' : ''}`}
            onClick={handleStart}
            disabled={machineState === 'running'}
            title="Start machine cycle"
          >
            <Play size={16} />
            START
          </button>
          <button
            id="btn-stop"
            className={`ctrl-btn ctrl-btn-stop ${pendingCmd === 'stop' ? 'ctrl-btn-pending' : ''}`}
            onClick={handleStop}
            title="Stop machine"
          >
            <Square size={16} />
            STOP
          </button>
          <button
            id="btn-reset"
            className={`ctrl-btn ctrl-btn-reset ${pendingCmd === 'restart' ? 'ctrl-btn-pending' : ''}`}
            onClick={handleReset}
            title="Reset / Restart"
          >
            <RotateCcw size={16} />
            RESET
          </button>
        </div>
      </div>

      {/* ── Command Log ── */}
      {cmdLog.length > 0 && (
        <div style={{ padding: '8px 12px', borderTop: '1px solid var(--color-border)' }}>
          <div className="section-title" style={{ marginBottom: 6 }}>Command Log</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
            {cmdLog.slice(0, 5).map(e => (
              <div key={e.id} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 10 }}>
                <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--color-text-subtle)', fontSize: 9 }}>
                  {new Date(e.ts).toLocaleTimeString()}
                </span>
                <span style={{ fontWeight: 700, textTransform: 'uppercase', flex: 1 }}>{e.cmd}</span>
                <span className={`cmd-log-status-${e.status}`} style={{ fontWeight: 600, fontSize: 9 }}>
                  {e.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Modals */}
      {startModal   && <StartConfirmModal   onConfirm={handleStartConfirm} onCancel={() => setStartModal(false)} />}
      {restartModal && <RestartConfirmModal onConfirm={handleRestartConfirm} onCancel={() => setRestartModal(false)} />}
    </div>
  );
}
