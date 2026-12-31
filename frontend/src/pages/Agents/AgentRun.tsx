import {ResultView} from "../../components/ResultView";
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useParams, useNavigate } from 'react-router';
// (mock agent run removed in audit wave 2: real runs only)
import { PageHeader, StatusBadge } from '../../components/common';
import { Link } from 'react-router';
import { api, type AgentStep, type AnalysisRun, type Approval } from '../../api/client';
import { aggregateAgentStatus, isRealProjectId, traceGroup, traceToNodes } from '../../api/adapters';
import { record, stringOr } from '../../api/types';
import type { AgentNode } from '../../types';

const nodeColor = (type: string, status?: string) => {
  if (status === 'failed') return 'bg-red-600 text-white border-red-700';
  if (status === 'running') return 'bg-amber-500 text-white border-amber-600';
  if (type === 'control') return 'bg-slate-800 text-white border-slate-700';
  return 'bg-blue-primary text-white border-blue-hover';
};

function EmptyRunView() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  return (
    <div className="p-6 max-w-[800px] mx-auto">
      <div className="bg-white border border-slate-200 rounded-lg p-8 text-center">
        <h2 className="text-lg font-semibold text-slate-800 mb-2">Run not found</h2>
        <p className="text-sm text-slate-500 mb-4">
          Choose an existing run or start an agent to see its activity.
        </p>
        <button
          onClick={() => navigate(`/projects/${projectId}/agents`)}
          className="px-4 py-2 rounded-md bg-blue-primary text-white text-sm font-semibold"
        >
          Go to AI Agents
        </button>
      </div>
    </div>
  );
}

interface LiveEvent {
  event: string;
  step?: string;
  status?: string;
}

const TERMINAL = new Set(['completed', 'failed', 'cancelled']);

export default function AgentRun() {
  const { projectId, runId } = useParams();
  return <RunDetails key={projectId + "/" + runId} />;
}

function RunDetails() {
  const { projectId, runId } = useParams();
  const navigate = useNavigate();
  const isReal = isRealProjectId(runId);

  const [run, setRun] = useState<AnalysisRun | null>(null);
  const [steps, setSteps] = useState<AgentStep[]>([]);
  const [events, setEvents] = useState<LiveEvent[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [disconnected, setDisconnected] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);

  const loadAll = useCallback(async () => {
    if (!runId) return;
    const client = api();
    try {
      const [runData, trace, pending] = await Promise.all([
        client.getRun(runId),
        client.getTrace(runId).catch(() => [] as AgentStep[]),
        client.listApprovals().catch(() => [] as Approval[]),
      ]);
      if (runData.project_id !== projectId) throw new Error("Run not found in this project.");
      setRun(runData);
      setSteps(trace);
      setApprovals(pending.filter((a) => a.run_id === runId));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Cannot reach the API — is the backend running on http://localhost:8000?');
    }
  }, [projectId, runId]);

  const isTerminal = !!run && TERMINAL.has(run.status);
  const streamActive = isReal && !!run && !isTerminal;
  useEffect(() => {
    if (!isReal || isTerminal) return;
    void loadAll();
    const timer = window.setInterval(() => { void loadAll(); }, 5000);
    return () => window.clearInterval(timer);
  }, [isReal, loadAll, isTerminal]);

  // Wait for the authorized GET. Pending → running must not reopen a connecting socket.
  useEffect(() => {
    if (!streamActive || !runId) return;
    const socket = new WebSocket(api().runEventsUrl(runId));
    socketRef.current = socket;
    socket.onclose = () => {
      setDisconnected(true);
      void loadAll();
    };
    socket.onmessage = (message) => {
      let parsed: Record<string, unknown> = {};
      try {
        parsed = record(JSON.parse(String(message.data)) as unknown);
      } catch {
        parsed = {};
      }
      const event = {
        event: stringOr(parsed.event, 'message'),
        step: typeof parsed.step === 'string' ? parsed.step : undefined,
        status: typeof parsed.status === 'string' ? parsed.status : undefined,
      };
      setEvents((prev) => [...prev.slice(-200), event]);
      if (event.event === 'run_completed' || event.event === 'run_failed' || event.event === 'run_cancelled' || event.event === 'approval_required') {
        void loadAll();
      }
    };
    return () => {
      socket.onclose = null;
      socket.onmessage = null;
      if (socket.readyState === WebSocket.CONNECTING) socket.onopen = () => socket.close();
      else socket.close();
      socketRef.current = null;
    };
  }, [streamActive, runId, loadAll]);

  const nodes = useMemo<AgentNode[]>(() => {
    const base = traceToNodes(steps);
    const byAgent = new Map(base.map((n) => [n.id.replace('node-', ''), { ...n }]));
    const liveStatuses = new Map<string, Map<string, string>>();
    for (const entry of events) {
      const agent = entry.step && traceGroup(entry.step);
      if (!agent) continue;
      let node = byAgent.get(agent);
      if (!node) {
        node = { id: `node-${agent}`, name: agent, type: 'agent', status: 'ready', children: [] };
        byAgent.set(agent, node);
      }
      const live = liveStatuses.get(agent) ?? new Map<string, string>();
      if (entry.step && entry.status) live.set(entry.step, entry.status);
      liveStatuses.set(agent, live);
      // Honest aggregation: a later completed finish must not hide a failed sub-step.
      if (entry.event === 'approval_required') node.status = 'running';
      else if (live.size > 0) node.status = aggregateAgentStatus([...live.values()]);
    }
    // Persisted trace wins when present (it is the source of truth after reload).
    for (const node of base) {
      const current = byAgent.get(node.id.replace('node-', ''));
      if (current) current.status = node.status;
    }
    return [...byAgent.values()];
  }, [steps, events]);

  const selectedNode = nodes.find(node => node.id === selectedId);
  const stepsByAgent = useMemo(() => {
    const grouped = new Map<string, AgentStep[]>();
    for (const step of steps) {
      const agent = traceGroup(step.agent);
      const list = grouped.get(agent) ?? [];
      list.push(step);
      grouped.set(agent, list);
    }
    return grouped;
  }, [steps]);

  if (!isReal) return <EmptyRunView />;

  const report = record(run?.report ?? null);
  const usage = Array.isArray(report.step_usage) ? (report.step_usage as Record<string, unknown>[]) : [];
  const totalTokens = usage.reduce(
    (sum, u) => sum + Number(u.prompt_tokens ?? 0) + Number(u.completion_tokens ?? 0),
    0,
  );
  const totalLatencyMs = steps.reduce((sum, s) => sum + (s.latency_ms ?? 0), 0);
  const pendingApproval = approvals[0];

  const producer = run?.target_agent ?? record(run?.report?.invocation).agent;
  async function act(fn: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title={`Agent Run #${runId?.slice(0, 8)}`}
        badge={run ? <StatusBadge status={report.status === "partial" ? "partial" : run.status} size="md" /> : undefined}
        subtitle={run ? `${run.target_agent?.replace(/_/g, ' ') ?? 'Full run'} · ${run.prompt_option ?? 'default'} · ${new Date(run.created_at).toLocaleString()}` : 'Loading run…'}
        actions={
          run && !isTerminal ? (
            <button
              disabled={busy}
              onClick={() => void act(() => api().cancelRun(runId as string))}
              className="px-3 py-1.5 rounded-md bg-red-600 text-white text-sm font-semibold disabled:opacity-60"
            >
              Cancel run
            </button>
          ) : undefined
        }
      />

      {disconnected && !isTerminal && !error && <p role="status" className="text-sm mb-3 text-amber-800">Live connection closed. Refreshing from the API every five seconds.</p>}
      {run && <div className="flex flex-wrap items-center gap-3 text-sm mb-4">
        {Object.entries(run.source_run_ids ?? {}).map(([agent, id]) =>
          <Link className="text-blue-primary hover:underline" key={agent} to={`/projects/${projectId}/agents/${id}`}>
            Input from {agent.replace(/_/g, ' ')} · #{id.slice(0,8)}
          </Link>)}
        {report.source === 'fixture' && <span className="text-amber-800">Demo data · sample project files</span>}
        {report.status === 'partial' && <span className="text-amber-800">Partial report</span>}
        {run.status === 'completed' && <>
          <Link className="text-blue-primary hover:underline" to={`/projects/${projectId}/repository?run=${run.id}`}>Open report</Link>
          {producer === 'code_analysis' && <Link className="bg-blue-primary px-3 py-2 text-white rounded-lg" to={`/projects/${projectId}/agents?agent=test_generation&source=code_analysis&run=${run.id}`}>Use this analysis for tests</Link>}
        </>}
      </div>}

      {error && (
        <div role="alert" className="mb-4 px-3 py-2 rounded-md bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {run?.status === 'approval_required' && pendingApproval && (
        <div role="alert" className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-4">
          <p className="text-sm font-semibold text-amber-800">Approval required: {pendingApproval.action}</p>
          <ResultView value={pendingApproval.payload}/>
          <div className="flex gap-2 mt-3">
            <button
              disabled={busy}
              onClick={() => void act(() => api().approve(pendingApproval.id))}
              className="px-3 py-1.5 rounded-md bg-emerald-600 text-white text-sm font-semibold disabled:opacity-60"
            >
              Approve &amp; resume
            </button>
            <button
              disabled={busy}
              onClick={() => void act(() => api().reject(pendingApproval.id))}
              className="px-3 py-1.5 rounded-md bg-white border border-red-300 text-red-700 text-sm font-semibold disabled:opacity-60"
            >
              Reject (cancels run)
            </button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        {[
          { label: 'Total Tokens', value: totalTokens ? totalTokens.toLocaleString() : '—' },
          { label: 'Persisted Steps', value: steps.length },
          { label: 'Live Events', value: events.length },
          { label: 'Status', value: run?.status ?? '…' },
        ].map((m) => (
          <div key={m.label} className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-xs text-slate-500">{m.label}</div>
            <div className="text-sm font-bold text-slate-800 mt-0.5 truncate">{m.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">LangGraph Execution (live)</h3>
          <div className="flex flex-col items-center gap-0">
            <div className="px-4 py-1.5 rounded-full bg-slate-800 text-white text-xs font-bold mb-2">START</div>
            <div className="w-px h-4 bg-slate-300" />
            {nodes.length === 0 && <p className="text-xs text-slate-400 py-4">Waiting for the first step…</p>}
            {nodes.map((node, i) => (
              <div key={node.id} className="flex flex-col items-center w-full">
                <button
                  onClick={() => setSelectedId(selectedId === node.id ? null : node.id)}
                  className={`w-full max-w-52 text-center px-3 py-2.5 rounded-lg border text-xs font-semibold transition-all ${nodeColor(node.type, node.status)} ${selectedNode?.id === node.id ? 'ring-2 ring-offset-2 ring-blue-primary shadow-md' : 'hover:shadow-sm'}`}
                >
                  <div>{node.name}</div>
                  <div className="flex items-center justify-center gap-1.5 mt-1 opacity-80">
                    <span>{node.status}</span>
                    {node.model && <span>· {node.model}</span>}
                  </div>
                </button>
                {i < nodes.length - 1 && <div className="w-px h-4 bg-slate-300" />}
              </div>
            ))}
            <div className="w-px h-4 bg-slate-300" />
            <div className="px-4 py-1.5 rounded-full bg-slate-800 text-white text-xs font-bold">END</div>
          </div>
        </div>

        <div className="lg:col-span-2 space-y-4">
          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <h3 className="text-sm font-semibold text-slate-700 mb-4">Execution Timeline</h3>
            <div className="space-y-3 max-h-72 overflow-y-auto">
              {events.length === 0 && <p className="text-xs text-slate-400">No live events yet (polling still refreshes this run).</p>}
              {events.map((entry, i) => (
                <div key={i} className="flex items-center gap-3 text-sm">
                  <span className="text-slate-700 flex-1 font-mono text-xs">
                    {entry.event}{entry.step ? ` · ${entry.step}` : ''}{entry.status ? ` · ${entry.status}` : ''}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {selectedNode && (
            <div className="bg-white border border-slate-200 rounded-lg p-5">
              <h3 className="text-base font-bold text-slate-900">{selectedNode.name}</h3>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-3 text-xs">
                {selectedNode.model && <div><div className="text-slate-400">Model</div><div className="font-semibold text-slate-800 mt-0.5">{selectedNode.model}</div></div>}
                {!!selectedNode.inputTokens && <div><div className="text-slate-400">Input tokens</div><div className="font-semibold text-slate-800 mt-0.5">{selectedNode.inputTokens.toLocaleString()}</div></div>}
                {!!selectedNode.outputTokens && <div><div className="text-slate-400">Output tokens</div><div className="font-semibold text-slate-800 mt-0.5">{selectedNode.outputTokens.toLocaleString()}</div></div>}
                {!!selectedNode.latency && <div><div className="text-slate-400">Latency</div><div className="font-semibold text-slate-800 mt-0.5">{selectedNode.latency.toFixed(1)}s</div></div>}
              </div>
              {(stepsByAgent.get(selectedNode.name) ?? []).length > 0 && (
                <div className="mt-4">
                  <div className="text-xs font-semibold text-slate-600 mb-1">Persisted sub-steps</div>
                  <ul className="space-y-1 text-xs font-mono">
                    {(stepsByAgent.get(selectedNode.name) ?? []).map((step) => (
                      <li key={step.id} className={step.status === 'failed' ? 'text-red-600 font-semibold' : 'text-slate-600'}>
                        {step.agent} · {step.status}
                        {step.latency_ms != null ? ` · ${(step.latency_ms / 1000).toFixed(1)}s` : ''}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {isTerminal && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 flex flex-wrap gap-2">
              {(!producer || producer === "code_analysis") && Object.keys(record(run?.report?.analysis)).length > 0 && (
                <button onClick={() => navigate(`/projects/${projectId}/analysis?run=${runId}`)} className="px-3 py-1.5 rounded-md bg-blue-primary text-white text-sm font-semibold">View Analysis</button>
              )}
              {(!producer || producer === "test_generation") && Object.keys(record(run?.report?.tests)).length > 0 && (
                <button onClick={() => navigate(`/projects/${projectId}/tests/${runId}`)} className="px-3 py-1.5 rounded-md border border-slate-300 text-sm font-semibold text-slate-700">View Tests</button>
              )}
              {(!producer || producer === "review") && Object.keys(record(run?.report?.review)).length > 0 && (
                <button onClick={() => navigate(`/projects/${projectId}/review?run=${runId}`)} className="px-3 py-1.5 rounded-md border border-slate-300 text-sm font-semibold text-slate-700">View Review</button>
              )}
              <span className="text-xs text-slate-400 self-center">Recorded step time {steps.some(s => s.latency_ms != null) ? (totalLatencyMs / 1000).toFixed(1) + "s" : "unavailable"}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
