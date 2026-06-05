import { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { Film } from 'lucide-react';
import InputView from './components/InputView';
import MonitorView from './components/MonitorView';
import SuccessView from './components/SuccessView';

// Status labels shown in the progress tracker
const STATUS_LABELS = {
  pending:           { label: 'Initializing',       step: 0 },
  extracting:        { label: 'Researching Trends',  step: 1 },
  scripting:         { label: 'Writing Script',      step: 2 },
  generating_assets: { label: 'Generating Assets',   step: 3 },
  assembling:        { label: 'Assembling Video',    step: 4 },
  completed:         { label: 'Complete!',           step: 5 },
  failed:            { label: 'Pipeline Failed',     step: -1 },
};

function App() {
  const [view, setView]               = useState('input');
  const [mode, setMode]               = useState('autonomous');
  const [url, setUrl]                 = useState('');
  const [duration, setDuration]       = useState(60);
  const [style, setStyle]             = useState('comedic');
  const [checkpointId, setCheckpointId] = useState(null);
  const [status, setStatus]           = useState('pending');
  const [logs, setLogs]               = useState([]);
  const logsEndRef                    = useRef(null);
  const prevStatusRef                 = useRef('');
  const sseRef                        = useRef(null);

  // Auto-scroll logs
  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  // SSE listener
  useEffect(() => {
    if (!checkpointId) return;

    // Clean up any existing SSE connection
    if (sseRef.current) sseRef.current.close();

    const sse = new EventSource(`/api/v1/video/stream/${checkpointId}`);
    sseRef.current = sse;

    sse.onmessage = (e) => {
      const data = JSON.parse(e.data);
      const newStatus = data.status;

      setStatus(newStatus);

      // Log phase transitions
      if (newStatus !== prevStatusRef.current) {
        prevStatusRef.current = newStatus;
        const label = STATUS_LABELS[newStatus]?.label || newStatus.toUpperCase();
        setLogs(prev => [...prev, `→ Phase: ${label}`]);
      }

      // Log errors (deduplicated)
      if (data.errors?.length) {
        setLogs(prev => {
          const newErrs = data.errors.filter(err => !prev.includes(err));
          return newErrs.length ? [...prev, ...newErrs] : prev;
        });
      }

      // Navigation — pipeline is now fully automatic (no HITL)
      if (newStatus === 'completed') {
        sse.close();
        setView('success');
      } else if (newStatus === 'failed') {
        sse.close();
      }
    };

    sse.onerror = () => {
      console.warn('[SSE] connection error');
      sse.close();
    };

    return () => sse.close();
  }, [checkpointId]);

  const startGeneration = async () => {
    try {
      const urlList = url.split('\n').map(u => u.trim()).filter(u => u.length > 0);
      setLogs([`[SYSTEM] Initializing AVPMAS Pipeline — ${mode.toUpperCase()} mode…`]);
      const res = await axios.post('/api/v1/video/start', {
        mode,
        youtube_urls: urlList,
        target_duration_seconds: duration,
        script_style: style,
      });
      setCheckpointId(res.data.checkpoint_id);
      setStatus('pending');
      setView('monitor');
    } catch (err) {
      alert('Error starting pipeline: ' + err.message);
    }
  };

  const resetAll = () => {
    setView('input');
    setUrl('');
    setLogs([]);
    setStatus('pending');
    setCheckpointId(null);
    prevStatusRef.current = '';
    if (sseRef.current) { sseRef.current.close(); sseRef.current = null; }
  };

  return (
    <div className="min-h-screen p-6 flex flex-col items-center justify-center font-sans">

      {/* Decorative blobs */}
      <div className="fixed top-[-10%] left-[-10%] w-[40%] h-[40%] bg-purple-600/30 rounded-full blur-[120px] pointer-events-none" />
      <div className="fixed bottom-[-10%] right-[-10%] w-[40%] h-[40%] bg-blue-600/30 rounded-full blur-[120px] pointer-events-none" />

      <header className="max-w-5xl w-full mx-auto mb-12 text-center relative z-10">
        <div className="inline-flex items-center justify-center gap-3 mb-4">
          <div className="bg-gradient-to-tr from-purple-500 to-blue-500 p-3 rounded-2xl shadow-lg shadow-purple-500/20">
            <Film size={32} className="text-white" />
          </div>
          <h1 className="text-5xl font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-purple-400 to-blue-400 tracking-tight">
            AVPMAS
          </h1>
        </div>
        <p className="text-gray-400 text-lg tracking-wide font-light">
          Autonomous Video Production Multi-Agent System
        </p>
      </header>

      <main className="max-w-4xl w-full mx-auto z-10 transition-all duration-500">

        {view === 'input' && (
          <InputView
            mode={mode} setMode={setMode}
            url={url} setUrl={setUrl}
            duration={duration} setDuration={setDuration}
            style={style} setStyle={setStyle}
            startGeneration={startGeneration}
          />
        )}

        {view === 'monitor' && (
          <MonitorView
            status={status}
            logs={logs}
            logsEndRef={logsEndRef}
          />
        )}

        {view === 'success' && (
          <SuccessView
            checkpointId={checkpointId}
            resetAll={resetAll}
          />
        )}

      </main>
    </div>
  );
}

export default App;
