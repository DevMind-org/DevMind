import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router';
import { api } from '../../api/client';
import { isRealProjectId } from '../../api/adapters';
import { record, stringOr } from '../../api/types';

interface Stage {
  label: string;
  status: 'pending' | 'running' | 'done' | 'warning';
  detail?: string;
}

const initialStages: Stage[] = [
  { label: 'Repository', status: 'pending' },
  { label: 'Repository scan', status: 'pending' },
  { label: 'Code analysis', status: 'pending' },
  { label: 'Security analysis', status: 'pending' },
  { label: 'Test generation', status: 'pending' },
  { label: 'AI review', status: 'pending' },
];

interface AnalysisModalProps {
  projectName: string;
  projectId?: string;
  onClose: () => void;
}

const AGENT_TO_STAGE: Record<string, number> = {
  code_analysis: 2,
  review: 5,
  test_generation: 4,
  debug: 4,
  quality_assessment: 3,
  devops: 3,
  documentation: 5,
  report: 5,
};

export default function AnalysisModal({ projectName, projectId, onClose }: AnalysisModalProps) {
  const [stages, setStages] = useState<Stage[]>(initialStages);
  const [currentIdx, setCurrentIdx] = useState(-1);
  const [done, setDone] = useState(false);
  const [runId, setRunId] = useState<string | null>(null);
  const navigate = useNavigate();
  const socketRef = useRef<WebSocket | null>(null);
  const isReal = isRealProjectId(projectId);

  // Real mode: launch a pipeline run and drive the stages from WebSocket events.
  useEffect(() => {
    if (!isReal || !projectId) return;
    let cancelled = false;
    const mark = (idx: number, status: Stage['status'], detail?: string) => {
      setStages(prev => prev.map((s, i) => i === idx ? { ...s, status, detail: detail ?? s.detail } : s));
    };
    (async () => {
      try {
        mark(0, 'running');
        const run = await api().createRun(projectId);
        if (cancelled) return;
        setRunId(run.id);
        mark(0, 'done', `Run ${run.id.slice(0, 8)} created`);
        mark(1, 'running');
        const socket = new WebSocket(api().runEventsUrl(run.id));
        socketRef.current = socket;
        socket.onmessage = (message) => {
          let parsed: Record<string, unknown> = {};
          try { parsed = record(JSON.parse(String(message.data)) as unknown); } catch { return; }
          const event = stringOr(parsed.event, '');
          const step = typeof parsed.step === 'string' ? parsed.step : '';
          const agent = step.split('.')[0];
          const idx = AGENT_TO_STAGE[agent];
          if (event === 'step_started' && idx !== undefined) { mark(1, 'done'); mark(idx, 'running'); }
          if (event === 'step_completed' && idx !== undefined) mark(idx, 'done', step);
          if (event === 'step_failed' && idx !== undefined) mark(idx, 'warning', step);
          if (event === 'run_completed' || event === 'run_failed' || event === 'run_cancelled') {
            setStages(prev => prev.map(s => s.status === 'running' ? { ...s, status: 'done' as Stage['status'] } : s));
            setDone(true);
          }
        };
      } catch {
        if (!cancelled) { mark(0, 'warning', 'Cannot reach the API'); setDone(true); }
      }
    })();
    return () => { cancelled = true; socketRef.current?.close(); };
  }, [isReal, projectId]);

  useEffect(() => {
    if (isReal) return;
    const durations = [600, 900, 1400, 1800, 1600, 1200];
    const details = [
      'Connected — acme/ecommerce-api @ main',
      '142 files, 18,400 lines scanned',
      '3 bugs, 14 code smells, 5.2% duplication',
      '3 findings — 1 high, 2 medium',
      '21 test cases generated across 2 classes',
      'Review complete — LGTM with 2 suggestions',
    ];

    let idx = 0;
    const advance = () => {
      if (idx >= initialStages.length) { setDone(true); return; }
      setCurrentIdx(idx);
      setStages(prev => prev.map((s, i) => i === idx ? { ...s, status: 'running' } : s));
      setTimeout(() => {
        setStages(prev => prev.map((s, i) => i === idx ? { ...s, status: idx === 3 ? 'warning' : 'done', detail: details[idx] } : s));
        idx++;
        setTimeout(advance, 200);
      }, durations[idx] || 1000);
    };
    setTimeout(advance, 400);
  }, []);

  const StatusIcon = ({ status }: { status: Stage['status'] }) => {
    if (status === 'done') return (
      <span className="w-5 h-5 rounded-full bg-emerald-100 border border-emerald-300 flex items-center justify-center">
        <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#059669" strokeWidth="3"><polyline points="20 6 9 17 4 12" /></svg>
      </span>
    );
    if (status === 'warning') return (
      <span className="w-5 h-5 rounded-full bg-amber-100 border border-amber-300 flex items-center justify-center">
        <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#d97706" strokeWidth="3"><path d="M10.29 3.86L1.82 18h16.36M12 9v4M12 17h.01" /></svg>
      </span>
    );
    if (status === 'running') return (
      <span className="w-5 h-5 rounded-full bg-blue-100 border border-blue-300 flex items-center justify-center animate-spin">
        <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#0077B6" strokeWidth="3"><path d="M21 12a9 9 0 1 1-6.219-8.56" /></svg>
      </span>
    );
    return <span className="w-5 h-5 rounded-full bg-slate-100 border border-slate-200 flex-shrink-0" />;
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>
      <div
        className="bg-white rounded-xl shadow-2xl w-full max-w-md p-6"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 mb-5">
          <div className="w-9 h-9 rounded-lg bg-cyan-accent/10 flex items-center justify-center">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#00B4D8" strokeWidth="1.75">
              <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" />
            </svg>
          </div>
          <div>
            <div className="text-base font-bold text-slate-900">Analyzing {projectName}</div>
            <div className="text-xs text-slate-500">AI engineering pipeline running</div>
          </div>
        </div>

        <div className="space-y-3 mb-6">
          {stages.map((stage, i) => (
            <div key={i} className="flex items-start gap-3">
              <StatusIcon status={stage.status} />
              <div className="min-w-0 flex-1">
                <div className={`text-sm font-medium ${stage.status === 'pending' ? 'text-slate-400' : 'text-slate-800'}`}>
                  {stage.label}
                </div>
                {stage.detail && (
                  <div className="text-xs text-slate-500 mt-0.5 truncate">{stage.detail}</div>
                )}
                {stage.status === 'running' && (
                  <div className="mt-1.5 h-1 bg-slate-100 rounded-full overflow-hidden">
                    <div className="h-full bg-blue-primary rounded-full animate-progress" style={{ width: '60%' }} />
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>

        {done && runId ? (
          <button
            onClick={() => navigate(`/projects/${projectId}/agents/${runId}`)}
            className="w-full py-2.5 bg-blue-primary hover:bg-blue-hover text-white text-sm font-semibold rounded-md transition-colors"
          >
            View Results (live run)
          </button>
        ) : done ? (
          <button
            onClick={onClose}
            className="w-full py-2.5 bg-blue-primary hover:bg-blue-hover text-white text-sm font-semibold rounded-md transition-colors"
          >
            View Results
          </button>
        ) : (
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <svg className="animate-spin" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M21 12a9 9 0 1 1-6.219-8.56" /></svg>
            Analysis in progress — do not close this window
          </div>
        )}
      </div>
    </div>
  );
}
