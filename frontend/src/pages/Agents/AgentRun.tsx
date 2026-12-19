import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import { mockAgentRun } from '../../data/mock/agents';
import { PageHeader, StatusBadge } from '../../components/common';
import DemoBadge from '../../components/DemoBadge';
import { api, type AgentStep, type AnalysisRun, type Approval } from '../../api/client';
import { isRealProjectId, traceToNodes } from '../../api/adapters';
import { record, stringOr } from '../../api/types';
import type { AgentNode } from '../../types';

const nodeColor = (type: string) =>
  type === 'control'
    ? 'bg-slate-800 text-white border-slate-700'
    : 'bg-blue-primary text-white border-blue-hover';

function MockAgentRunView() {
  const run = mockAgentRun;
  const [selectedNode, setSelectedNode] = useState<AgentNode | null>(null);
  const pipelineNodes = run.nodes.filter((n) => n.type !== 'control');

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title={`Agent Run #${run.id}`}
        badge={<StatusBadge status={run.status} size="md" />}
        subtitle={`${run.agentType} · ${run.timestamp}`}
      />
      <DemoBadge isReal={false} />
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6 mt-3">
        {[
          { label: 'Total Tokens', value: (run.inputTokens + run.outputTokens).toLocaleString() },
          { label: 'Total Latency', value: `${run.latency}s` },
          { label: 'Tool Calls', value: run.toolCalls },
          { label: 'Model', value: run.model },
        ].map((m) => (
          <div key={m.label} className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-xs text-slate-500">{m.label}</div>
            <div className="text-sm font-bold text-slate-800 mt-0.5">{m.value}</div>
          </div>
        ))}
      </div>
      <div className="bg-white border border-slate-200 rounded-lg p-5">
        <h3 className="text-sm font-semibold text-slate-700 mb-4">Execution Timeline (demo)</h3>
        <div className="space-y-3">
          {pipelineNodes.map((node) => (
            <button
              key={node.id}
              onClick={() => setSelectedNode(selectedNode?.id === node.id ? null : node)}
              className="w-full flex items-center gap-3 text-sm text-left"
            >
              <span className="text-slate-700 flex-1">{node.name}</span>
              {node.latency && <span className="text-xs text-slate-400 font-mono">{node.latency}s</span>}
              <StatusBadge status={node.status} />
            </button>
          ))}
        </div>
        {selectedNode?.output && (
          <p className="mt-4 text-xs font-mono bg-emerald-50 border border-emerald-200 rounded p-3 whitespace-pre-wrap">
            {selectedNode.output}
          </p>
        )}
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
  const navigate = useNavigate();
  const isReal = isRealProjectId(runId);

  const [run, setRun] = useState<AnalysisRun | null>(null);
  const [steps, setSteps] = useState<AgentStep[]>([]);
  const [events, setEvents] = useState<LiveEvent[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [selectedNode, setSelectedNode] = useState<AgentNode | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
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
      setRun(runData);
      setSteps(trace);
      setApprovals(pending.filter((a) => a.run_id === runId));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Cannot reach the API — is the backend running on http://localhost:8000?');
    }
  }, [runId]);

  useEffect(() => {
    if (!isReal) return;
    void loadAll();
    const timer = window.setInterval(() => { void loadAll(); }, 5000);
    return () => window.clearInterval(timer);
  }, [isReal, loadAll, run?.status]);

  useEffect(() => {
    if (!isReal || !runId) return;
    const socket = new WebSocket(api().runEventsUrl(runId));
    socketRef.current = socket;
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
      socket.close();
      socketRef.current = null;
    };
  }, [isReal, runId, loadAll]);

  const nodes = useMemo<AgentNode[]>(() => {
    const base = traceToNodes(steps);
    const byAgent = new Map(base.map((n) => [n.id.replace('node-', ''), n]));
    for (const entry of events) {
      const agent = entry.step?.split('.')[0];
      if (!agent) continue;
      let node = byAgent.get(agent);
      if (!node) {
        node = { id: `node-${agent}`, name: agent, type: 'agent', status: 'ready', children: [] };
        byAgent.set(agent, node);
      }
      if (entry.status === 'running') node.status = 'running';
      else if (entry.status === 'completed') node.status = 'completed';
      else if (entry.status === 'failed') node.status = 'failed';
      else if (entry.event === 'approval_required') node.status = 'running';
    }
    return [...byAgent.values()];
  }, [steps, events]);

  if (!isReal) return <MockAgentRunView />;

  const report = record(run?.report ?? null);
  const usage = Array.isArray(report.step_usage) ? (report.step_usage as Record<string, unknown>[]) : [];
  const totalTokens = usage.reduce(
    (sum, u) => sum + Number(u.prompt_tokens ?? 0) + Number(u.completion_tokens ?? 0),
    0,
  );
  const totalLatencyMs = steps.reduce((sum, s) => sum + (s.latency_ms ?? 0), 0);
  const isTerminal = !!run && TERMINAL.has(run.status);
  const pendingApproval = approvals[0];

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
        badge={run ? <StatusBadge status={run.status === 'approval_required' ? 'running' : run.status} size="md" /> : undefined}
        subtitle={run ? `Full pipeline · created ${run.created_at}` : 'Loading run…'}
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

      {error && (
        <div role="alert" className="mb-4 px-3 py-2 rounded-md bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {run?.status === 'approval_required' && pendingApproval && (
        <div role="alert" className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-4">
          <p className="text-sm font-semibold text-amber-800">Approval required: {pendingApproval.action}</p>
          <p className="text-xs text-amber-700 mt-1 font-mono">{JSON.stringify(pendingApproval.payload)}</p>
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
                  onClick={() => setSelectedNode(selectedNode?.id === node.id ? null : node)}
                  className={`w-full max-w-52 text-center px-3 py-2.5 rounded-lg border text-xs font-semibold transition-all ${nodeColor(node.type)} ${selectedNode?.id === node.id ? 'ring-2 ring-offset-2 ring-blue-primary shadow-md' : 'hover:shadow-sm'}`}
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
            </div>
          )}

          {isTerminal && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 flex flex-wrap gap-2">
              <button onClick={() => navigate(`/projects/${projectId}/analysis`)} className="px-3 py-1.5 rounded-md bg-blue-primary text-white text-sm font-semibold">View Analysis</button>
              <button onClick={() => navigate(`/projects/${projectId}/tests`)} className="px-3 py-1.5 rounded-md border border-slate-300 text-sm font-semibold text-slate-700">View Tests</button>
              <button onClick={() => navigate(`/projects/${projectId}/review`)} className="px-3 py-1.5 rounded-md border border-slate-300 text-sm font-semibold text-slate-700">View Review</button>
              <span className="text-xs text-slate-400 self-center">Trace latency persisted: {(totalLatencyMs / 1000).toFixed(1)}s</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
