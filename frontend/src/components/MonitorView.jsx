import React from 'react';
import { Activity, Zap, CheckCircle, AlertCircle, Loader2, TerminalSquare } from 'lucide-react';

const STEPS = [
  { key: 'extracting',        label: 'Research'  },
  { key: 'scripting',         label: 'Script'    },
  { key: 'generating_assets', label: 'Assets'    },
  { key: 'assembling',        label: 'Assembly'  },
  { key: 'completed',         label: 'Done'      },
];

const STATUS_ORDER = {
  pending:           0,
  extracting:        1,
  scripting:         2,
  generating_assets: 3,
  assembling:        4,
  completed:         5,
  failed:            -1,
};

const MonitorView = ({ status, logs, logsEndRef }) => {
  const currentStep = STATUS_ORDER[status] ?? 0;
  const failed = status === 'failed';

  return (
    <div className="glass-panel rounded-3xl p-10 animate-fade-in-up space-y-8">

      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Activity className="text-blue-400" size={28} />
          <h2 className="text-3xl font-semibold text-white tracking-tight">Agent Telemetry</h2>
        </div>
        {failed ? (
          <div className="flex items-center gap-2 bg-red-500/20 text-red-300 px-4 py-2 rounded-full border border-red-500/30">
            <AlertCircle size={16} />
            <span className="text-sm font-medium uppercase tracking-wide">Pipeline Failed</span>
          </div>
        ) : (
          <div className="flex items-center gap-2 bg-blue-500/20 text-blue-300 px-4 py-2 rounded-full border border-blue-500/30">
            <Loader2 className="animate-spin" size={16} />
            <span className="text-sm font-medium uppercase tracking-wide">
              {status === 'completed' ? 'Complete' : 'Processing'}
            </span>
          </div>
        )}
      </div>

      {/* Pipeline progress bar */}
      <div className="w-full">
        <div className="flex items-center justify-between mb-3">
          {STEPS.map((step, idx) => {
            const stepNum   = idx + 1;
            const isDone    = currentStep > stepNum;
            const isActive  = currentStep === stepNum || (status === 'completed' && idx === STEPS.length - 1);
            const isFailed  = failed;

            return (
              <React.Fragment key={step.key}>
                <div className="flex flex-col items-center gap-1 min-w-[60px]">
                  <div className={`
                    w-9 h-9 rounded-full flex items-center justify-center border-2 transition-all duration-500
                    ${isDone   ? 'bg-green-500 border-green-500 text-white' : ''}
                    ${isActive && !failed ? 'bg-blue-500/30 border-blue-400 text-blue-300 animate-pulse' : ''}
                    ${isFailed && isActive ? 'bg-red-500/30 border-red-400 text-red-300' : ''}
                    ${!isDone && !isActive ? 'bg-white/5 border-white/20 text-gray-500' : ''}
                  `}>
                    {isDone ? <CheckCircle size={18} /> : <span className="text-xs font-bold">{stepNum}</span>}
                  </div>
                  <span className={`text-[11px] font-medium tracking-wide
                    ${isDone ? 'text-green-400' : isActive && !failed ? 'text-blue-300' : 'text-gray-500'}`}>
                    {step.label}
                  </span>
                </div>
                {idx < STEPS.length - 1 && (
                  <div className={`flex-1 h-0.5 mx-1 rounded-full transition-all duration-700
                    ${isDone ? 'bg-green-500' : 'bg-white/10'}`} />
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* Log console */}
      <div className="bg-black/60 rounded-2xl p-6 border border-white/10 font-mono text-sm h-72 overflow-y-auto shadow-inner relative">
        <div className="absolute top-4 right-4 text-gray-600">
          <TerminalSquare size={18} />
        </div>
        {logs.length === 0 ? (
          <div className="text-gray-500 flex items-center h-full justify-center gap-2">
            <Zap size={16} className="animate-pulse" />
            Awaiting agent connections…
          </div>
        ) : (
          <div className="space-y-1.5">
            {logs.map((line, i) => {
              const isError = line.toLowerCase().includes('error') || line.toLowerCase().includes('failed');
              const isPhase = line.startsWith('→ Phase:');
              return (
                <div key={i} className={`
                  animate-fade-in-up flex gap-2
                  ${isError ? 'text-red-400' : isPhase ? 'text-purple-300 font-semibold' : 'text-green-400'}
                `}>
                  <span className="text-gray-600 shrink-0">{new Date().toLocaleTimeString()}</span>
                  <span>{line}</span>
                </div>
              );
            })}
            <div ref={logsEndRef} />
          </div>
        )}
      </div>

      {/* Footer hint */}
      <p className="text-center text-gray-500 text-sm">
        {failed
          ? '⚠️ Pipeline encountered an error. Check logs above.'
          : '🤖 Agents are autonomously generating your video — no input needed.'}
      </p>
    </div>
  );
};

export default MonitorView;
