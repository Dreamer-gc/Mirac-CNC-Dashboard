import { useState, useRef, useEffect, useCallback } from 'react';
import { Send, Mic, MicOff, Bot } from 'lucide-react';

// Backend handles intent routing and answer generation now

// ── Render chat message text with highlighted segments ──
function HighlightedText({ text }) {
  const parts = text.split(/%%(.+?)%%/);
  return (
    <>
      {parts.map((p, i) =>
        i % 2 === 1
          ? <span key={i} className="chat-highlight">{p}</span>
          : <span key={i}>{p}</span>
      )}
    </>
  );
}

const INITIAL_MESSAGES = [
  { id: 1, from: 'user', text: 'Check spindle speed.' },
  { id: 2, from: 'bot',  text: 'Current commanded speed is %%2,450 RPM%%. Vibration is normal.' },
];

export default function MiracChatbot({ data, onCommand, sendWSMessage, lastWSMessage }) {
  const [messages, setMessages]   = useState(INITIAL_MESSAGES);
  const [input, setInput]         = useState('');
  const [recording, setRecording] = useState(false);
  const [mediaRecorder, setMediaRecorder] = useState(null);
  const messagesEndRef = useRef(null);

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const addMessage = useCallback((from, text, meta = {}) => {
    setMessages(prev => [
      ...prev,
      { id: Date.now() + Math.random(), from, text, ...meta },
    ]);
  }, []);

  const handleSubmit = useCallback((transcript) => {
    const txt = (transcript || input).trim();
    if (!txt) return;
    setInput('');

    // If it's manual typed input, add it to chat (voice transcripts are added when backend echoes them)
    if (!transcript) {
      addMessage('user', txt);
    }

    sendWSMessage?.({ type: 'voice_input', transcript: txt });
  }, [input, addMessage, sendWSMessage]);

  // Handle incoming backend responses
  useEffect(() => {
    if (!lastWSMessage) return;
    const msg = lastWSMessage;

    if (msg.type === 'voice_transcript') {
      addMessage('user', msg.transcript);
    } else if (msg.type === 'voice_intent') {
      if (msg.classified_as === 'command' && msg.resolved_cmd) {
        addMessage('bot', `Routing as %%command%% → ${msg.resolved_cmd.toUpperCase()} (confidence ${(msg.confidence * 100).toFixed(0)}%).`, {
          intentTag: 'command',
          resolvedCmd: msg.resolved_cmd,
        });
        onCommand?.(msg.resolved_cmd);
      }
    } else if (msg.type === 'chatbot_response') {
      addMessage('bot', msg.answer, { intentTag: 'query' });
    }
  }, [lastWSMessage, addMessage, onCommand]);

  // Web Speech API replaced by Whisper backend
  const handleMic = useCallback(async () => {
    if (recording) {
      mediaRecorder?.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      const chunks = [];
      recorder.ondataavailable = e => chunks.push(e.data);
      recorder.onstop = () => {
        const blob = new Blob(chunks, { type: 'audio/webm' });
        const reader = new FileReader();
        reader.onloadend = () => {
          const b64 = reader.result.split(',')[1];
          sendWSMessage?.({ type: 'voice_audio', audio_b64: b64 });
        };
        reader.readAsDataURL(blob);
        stream.getTracks().forEach(t => t.stop());
      };
      recorder.start();
      setMediaRecorder(recorder);
      setRecording(true);
    } catch (e) {
      addMessage('bot', 'Microphone access denied or error. Please check permissions.');
    }
  }, [recording, mediaRecorder, sendWSMessage, addMessage]);

  return (
    <div className="panel-section chatbot-panel" style={{ padding: 0, flex: 1 }}>
      {/* Header */}
      <div className="chatbot-header">
        <div className="chatbot-avatar"><img src="/lightlogo1.png" alt="bot" /></div>
        <span className="chatbot-name">Mirac</span>
        <div className="chatbot-status">
          <span className="dot dot-green" />
          ONLINE
        </div>
      </div>

      {/* Messages */}
      <div className="chat-messages">
        {messages.map(msg => (
          <div key={msg.id} className={`chat-msg chat-msg-${msg.from} fade-in`}>
            {msg.from === 'bot' && (
              <div className="chat-bot-icon"><img src="/lightlogo1.png" alt="bot" /></div>
            )}
            <div className={`chat-bubble bubble-${msg.from}`}>
              <HighlightedText text={msg.text} />
              {msg.intentTag && (
                <span className={`chat-intent-tag intent-${msg.intentTag}`}>
                  {msg.intentTag}
                </span>
              )}
            </div>
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="chat-input-row">
        <div className="chat-input-wrapper">
          <input
            className="chat-input"
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleSubmit()}
            placeholder="Ask copilot..."
          />
          <button className="chat-send-btn" onClick={() => handleSubmit()} title="Send">
            <Send size={13} />
          </button>
        </div>
        <button
          className={`chat-mic-btn ${recording ? 'recording' : ''}`}
          onClick={handleMic}
          title={recording ? 'Stop recording' : 'Voice input'}
        >
          {recording ? <MicOff size={13} /> : <Mic size={13} />}
        </button>
      </div>
    </div>
  );
}
