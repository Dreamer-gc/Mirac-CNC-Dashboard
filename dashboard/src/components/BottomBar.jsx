import { useState } from 'react';
import {
  Lightbulb, Droplets, Wrench, Circle, ArrowRight, Target, Play, Square, Code, Monitor, FastForward,
  ChevronUp, ChevronDown, ChevronLeft, ChevronRight,
  RotateCcw, StopCircle, PlayCircle, Hand, MousePointer2, Settings2, Power, XCircle
} from 'lucide-react';

const MACHINE_MODES = [
  { id: 'HAND',  label: 'HAND', icon: Hand },
  { id: 'REF',   label: 'REF. POINT', icon: Target },
  { id: 'JOG',   label: 'JOG', icon: MousePointer2 }, // Approximation for 4-way arrow
  { id: 'WHEEL', label: 'WHEEL', icon: Circle },
  { id: 'AUTO',  label: 'AUTO', icon: Play },
  { id: 'SBLK',  label: 'SINGLE BLOCK', icon: Square },
  { id: 'PROG',  label: 'PROGRAM', icon: Code }, // Approximation for >_
  { id: 'MDA',   label: 'MDA', icon: Monitor },
  { id: 'TEST',  label: 'TEST', icon: ArrowRight },
];

const AUX_ICONS = [
  { id: 'lamp',      icon: Lightbulb,  label: 'LAMP' },
  { id: 'coolant',   icon: Droplets,   label: 'COOLANT' },
  { id: 'toolchg',   icon: Wrench,     label: 'TOOL CHANGE' },
  { id: 'chuck',     icon: Settings2,  label: 'CHUCK' }, // Approximation for chuck
  { id: 'inf',       icon: Circle,     label: 'INT.' },
  { id: 'tailstock', icon: Wrench,     label: 'TAILSTOCK' },
];

const K_BUTTONS = ['K7', 'K8', 'K9', 'K10', 'K11', 'K12'];
const MULTIPLIERS = ['→ 1', '→ 10', '→ 100'];

export default function BottomBar({ data, sendCommand, machineState }) {
  const [activeMode, setActiveMode]     = useState('JOG');
  const [activeAux, setActiveAux]       = useState({});
  const [activeMulti, setActiveMulti]   = useState('x100');

  const toggleAux = (id) => {
    setActiveAux(prev => ({ ...prev, [id]: !prev[id] }));
    // If the backend supports it, send the command
    if (['lamp', 'coolant', 'toolchg', 'chuck', 'tailstock'].includes(id)) {
      // mapping toolchg -> tool_change for backend consistency
      const cmdId = id === 'toolchg' ? 'tool_change' : id;
      sendCommand(cmdId);
    }
  };

  const handleJog = (axis, direction) => {
    const mult = activeMulti === 'x1' ? 1 : activeMulti === 'x10' ? 10 : 100;
    sendCommand('jog', { axis, direction, step: mult });
  };

  const handleRapid = () => {
    sendCommand('rapid');
  };

  const handleSpindle = (cmd) => sendCommand(cmd);

  return (
    <div className="bottom-row">
      {/* ── Machine Mode ── */}
      <div className="bottom-panel card">
        <div className="bottom-panel-title">Machine Mode</div>
        <div className="mode-grid">
          {MACHINE_MODES.map(m => {
            const Icon = m.icon;
            return (
              <button
                key={m.id}
                id={`mode-${m.id}`}
                className={`mode-btn ${activeMode === m.id ? 'active' : ''}`}
                onClick={() => setActiveMode(m.id)}
              >
                <Icon size={16} strokeWidth={1.5} />
                <span>{m.label}</span>
              </button>
            );
          })}
        </div>
        <div className="mode-bottom-row">
          <div className="mode-btn-small">M01</div>
          <div className="mode-btn-small">ROV</div>
        </div>
      </div>

      {/* ── Auxiliary Control ── */}
      <div className="bottom-panel card">
        <div className="bottom-panel-title">Auxiliary Control</div>
        <div className="aux-icons-row">
          {AUX_ICONS.map(({ id, icon: Icon, label }) => (
            <button
              key={id}
              id={`aux-${id}`}
              className={`aux-btn ${activeAux[id] ? 'active' : ''}`}
              onClick={() => toggleAux(id)}
            >
              <Icon size={16} strokeWidth={1.5} />
              <span>{label}</span>
            </button>
          ))}
        </div>
        <div className="aux-k-row">
          {K_BUTTONS.map(k => (
            <button
              key={k}
              id={`aux-${k}`}
              className={`aux-btn k-btn ${activeAux[k] ? 'active' : ''}`}
              onClick={() => toggleAux(k)}
            >
              {k}
            </button>
          ))}
        </div>
      </div>

      {/* ── Axis Jog ── */}
      <div className="bottom-panel card">
        <div className="bottom-panel-title">Axis Jog</div>
        <div className="jog-layout">
          {/* Cross grid: 3×3 */}
          <div className="jog-cross">
            {/* Row 1 */}
            <div className="jog-btn empty" />
            <button className="jog-btn" id="jog-x-pos" onClick={() => handleJog('x', '+')}>
              <ChevronUp size={16} strokeWidth={1.5} />
              <span>X</span>
            </button>
            <div className="jog-btn empty" />
            {/* Row 2 */}
            <button className="jog-btn" id="jog-z-neg" onClick={() => handleJog('z', '-')}>
              <ChevronLeft size={16} strokeWidth={1.5} />
              <span>Z</span>
            </button>
            <button className="jog-btn rapid" id="jog-rapid" onClick={handleRapid}>
              <FastForward size={14} strokeWidth={1.5} />
              RAPID
            </button>
            <button className="jog-btn" id="jog-z-pos" onClick={() => handleJog('z', '+')}>
              <ChevronRight size={16} strokeWidth={1.5} />
              <span>Z</span>
            </button>
            {/* Row 3 */}
            <div className="jog-btn empty" />
            <button className="jog-btn" id="jog-x-neg" onClick={() => handleJog('x', '-')}>
              <ChevronDown size={16} strokeWidth={1.5} />
              <span>X</span>
            </button>
            <div className="jog-btn empty" />
          </div>

          {/* Multipliers */}
          <div className="jog-multipliers">
            {MULTIPLIERS.map(m => (
              <button
                key={m}
                id={`mult-${m}`}
                className={`mult-btn ${activeMulti === m ? 'active' : ''}`}
                onClick={() => setActiveMulti(m)}
              >
                {m}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* ── Spindle & Cycle ── */}
      <div className="bottom-panel card">
        <div className="spindle-header">
          <div className="bottom-panel-title">Spindle &amp; Cycle</div>
          <div className="spindle-ready">
            <span className="dot dot-green" />
            READY
          </div>
        </div>
        <div className="spindle-grid">
          {/* Row 1 */}
          <button className="spindle-btn" id="sp-left"  onClick={() => handleSpindle('spindle_left')}>
            <RotateCcw size={16} strokeWidth={1.5} />
            <span>SPINDLE LEFT</span>
          </button>
          <button className="spindle-btn stop-btn" id="sp-stop" onClick={() => handleSpindle('spindle_stop')}>
            <Square size={16} strokeWidth={1.5} />
            <span>SPINDLE STOP</span>
          </button>
          <button className="spindle-btn" id="sp-right" onClick={() => handleSpindle('spindle_right')}>
            <RotateCcw size={16} strokeWidth={1.5} style={{transform: 'scaleX(-1)'}} />
            <span>SPINDLE RIGHT</span>
          </button>
          {/* Row 2 */}
          <button className="spindle-btn" id="sp-reset" onClick={() => handleSpindle('reset')}>
            <Power size={16} strokeWidth={1.5} />
            <span>RESET</span>
          </button>
          <button className="spindle-btn stop-btn" id="cyc-stop" onClick={() => handleSpindle('cycle_stop')}>
            <XCircle size={16} strokeWidth={1.5} />
            <span>CYCLE STOP</span>
          </button>
          <button className="spindle-btn cyc-start" id="cyc-start" onClick={() => handleSpindle('cycle_start')}>
            <Play size={16} strokeWidth={1.5} />
            <span>CYCLE START</span>
          </button>
        </div>
      </div>
    </div>
  );
}
