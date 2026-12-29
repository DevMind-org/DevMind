import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import type { Agent } from '../../types';
// Audit wave 2: local static agent sheets (names/descriptions only, no fake metrics, data/mock/agents.ts untouched)
import { api, type AnalysisRun, type TargetAgent } from '../../api/client';
import { record } from '../../api/types';
import { isRealProjectId } from '../../api/adapters';
import { PageHeader, StatusBadge } from '../../components/common';

export default function Agents() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const isReal = isRealProjectId(projectId);
  const [contextId, setContextId] = useState("");
  const [prompts, setPrompts] = useState<Partial<Record<TargetAgent,Record<string,string>>>>({});
  const [choices, setChoices] = useState<Record<string,string>>({});

  const [startError, setStartError] = useState<string | null>(null);
  const [realRuns, setRealRuns] = useState<AnalysisRun[]>([]);
  const [targetBusy, setTargetBusy] = useState<string | null>(null);

  const TARGET_BY_AGENT: Record<string, TargetAgent> = {
    'code-analysis': 'code_analysis',
    'test-generation': 'test_generation',
    'debugging': 'debug',
    'code-review': 'review',
    'documentation': 'documentation',
    'devops': 'devops',
  };

  const agents: Agent[] = [
    { id: 'code-analysis', projectId: projectId ?? '', name: 'Code Analysis Agent', description: 'Analyzes source code and repository structure to identify quality issues.', status: 'ready', model: 'backend SLM', lastRun: '—', toolCalls: 0, avgLatency: 0, totalRuns: realRuns.length },
    { id: 'test-generation', projectId: projectId ?? '', name: 'Test Generation Agent', description: 'Generates tests and runs them in the Docker sandbox (pytest).', status: 'ready', model: 'backend SLM', lastRun: '—', toolCalls: 0, avgLatency: 0, totalRuns: realRuns.length },
    { id: 'debugging', projectId: projectId ?? '', name: 'Debugging Agent', description: 'Analyzes failing tests and suggests targeted fixes (verified in sandbox).', status: 'ready', model: 'backend SLM', lastRun: '—', toolCalls: 0, avgLatency: 0, totalRuns: realRuns.length },
    { id: 'code-review', projectId: projectId ?? '', name: 'Code Review Agent', description: 'Reviews findings, correctness, security and maintainability.', status: 'ready', model: 'backend SLM', lastRun: '—', toolCalls: 0, avgLatency: 0, totalRuns: realRuns.length },
    { id: 'documentation', projectId: projectId ?? '', name: 'Documentation Agent', description: 'Generates README sections, docstring and API notes.', status: 'ready', model: 'backend SLM', lastRun: '—', toolCalls: 0, avgLatency: 0, totalRuns: realRuns.length },
    { id: 'devops', projectId: projectId ?? '', name: 'DevOps Agent', description: 'Assesses CI/CD, Dockerfile and deployment readiness.', status: 'ready', model: 'backend SLM', lastRun: '—', toolCalls: 0, avgLatency: 0, totalRuns: realRuns.length },
  ];

  useEffect(() => {
    if (!isReal) return;
    let cancelled = false;
    api().promptOptions().then(p=>{if (!cancelled) setPrompts(p);}).catch(e=>{if (!cancelled) setStartError(String(e));});
    api()
      .listRuns(projectId)
      .then((runs) => { if (!cancelled) setRealRuns(runs); })
      .catch(() => { if (!cancelled) setRealRuns([]); });
    return () => { cancelled = true; };
  }, [isReal, projectId]);

  const startTargetedRun = async (agentId: string) => {
    if (!projectId) return;
    const target = TARGET_BY_AGENT[agentId];
    if (!target) return;
    setTargetBusy(agentId);
    setStartError(null);
    try {
      const run = await api().createRun(projectId, target, choices[target] || "default", contextId || null);
      navigate(`/projects/${projectId}/agents/${run.id}`);
    } catch (err) {
      setStartError(err instanceof Error ? err.message : 'Cannot reach the API — is the backend running on http://localhost:8000?');
      setTargetBusy(null);
    }
  };

  const modelColor = (model: string) => {
    if (model.includes('Qwen-Fine')) return 'bg-blue-primary/10 text-blue-primary border border-blue-primary/20';
    if (model.includes('Phi')) return 'bg-purple-50 text-purple-700 border border-purple-200';
    return 'bg-slate-100 text-slate-600 border border-slate-200';
  };

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="AI Agents"
        subtitle="Engineering agents, their status, and recent execution history"
      />

      {isReal && (
        <div className="bg-white border border-blue-primary/30 rounded-lg p-5 mb-6 flex items-center justify-between gap-4 flex-wrap">
          <div>
            <label>Previous report to use
              <select className="block border p-2 rounded" value={contextId} onChange={e=>setContextId(e.target.value)}>
                <option value="">Project source only</option>
                {realRuns.filter(r=>r.status==="completed" && r.report).map(r=><option key={r.id} value={r.id}>
                  {String(record(r.report?.invocation).agent || "Report")} · {r.id.slice(0,8)} · {new Date(r.created_at).toLocaleString()}
                </option>)}
              </select>
            </label>
            {startError && <p role="alert" className="text-red-600">{startError}</p>}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 mb-6">
        {agents.map(agent => {
          const target = TARGET_BY_AGENT[agent.id];
          const runs = realRuns.filter(run => record(run.report?.invocation).agent === target);
          const lastRun = runs[0];
          return (
          <div key={agent.id} className="bg-white border border-slate-200 rounded-lg p-5 hover:border-blue-primary/30 hover:shadow-sm transition-all">
            <div className="flex items-start justify-between mb-3">
              <div className="w-9 h-9 rounded-lg bg-navy/5 border border-navy/10 flex items-center justify-center">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#03045E" strokeWidth="1.75">
                  <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" />
                </svg>
              </div>
              <StatusBadge status={agent.status} />
            </div>
            <h3 className="text-sm font-bold text-slate-900 mb-1">{agent.name}</h3>
            <p className="text-xs text-slate-500 leading-relaxed mb-4">{agent.description}</p>
            <div className="grid grid-cols-2 gap-2 text-xs mb-4">
              <div>
                <div className="text-slate-400">Model</div>
                <span className={`inline-flex mt-0.5 px-2 py-0.5 rounded text-xs font-medium ${modelColor(agent.model)}`}>{agent.model}</span>
              </div>
              <div>
                <div className="text-slate-400">Last run</div>
                <div className="text-slate-700 font-medium mt-0.5">{lastRun ? new Date(lastRun.created_at).toLocaleString() : agent.lastRun}</div>
              </div>
              <div>
                <div className="text-slate-400">Avg latency</div>
                <div className="text-slate-700 font-medium mt-0.5">{agent.avgLatency}s</div>
              </div>
              <div>
                <div className="text-slate-400">Total runs</div>
                <div className="text-slate-700 font-medium mt-0.5">{runs.length}</div>
              </div>
            </div>
            <div className="space-y-2">
              <button
                disabled={!lastRun}
                onClick={() => lastRun && navigate(`/projects/${projectId}/agents/${lastRun.id}`)}
                className="w-full text-xs py-2 border border-blue-primary/30 text-blue-primary rounded-md hover:bg-blue-50 transition-colors font-medium"
              >
                {lastRun ? 'View Last Execution →' : 'No previous execution'}
              </button>
              {isReal && <><label className="block text-xs">Prompt
                <select className="w-full border rounded p-2" value={choices[TARGET_BY_AGENT[agent.id]] || "default"} onChange={e=>setChoices(c=>({...c,[TARGET_BY_AGENT[agent.id]]:e.target.value}))}>
                  {Object.entries(prompts[TARGET_BY_AGENT[agent.id]] || {}).map(([id,label])=><option key={id} value={id}>{label}</option>)}
                </select>
              </label><button disabled={!!targetBusy || !prompts[TARGET_BY_AGENT[agent.id]]} onClick={()=>void startTargetedRun(agent.id)}
                className="w-full rounded bg-blue-primary py-2 text-white disabled:opacity-50">
                {targetBusy===agent.id?"Starting…":"Run "+agent.name}</button></>}
            </div>
          </div>
        );})}
      </div>

      {/* Recent runs table */}
      <div className="bg-white border border-slate-200 rounded-lg p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-slate-800">Recent Agent Runs</h2>
          <button onClick={() => navigate('/llmops')} className="text-xs text-blue-primary hover:underline">View all in LLMOps →</button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-slate-400 border-b border-slate-100">
                <th className="text-left pb-2 font-medium">Run ID</th>
                <th className="text-left pb-2 font-medium">Agent</th>
                <th className="text-left pb-2 font-medium">Model</th>
                <th className="text-right pb-2 font-medium">Tokens</th>
                <th className="text-right pb-2 font-medium">Latency</th>
                <th className="text-right pb-2 font-medium">Tool Calls</th>
                <th className="text-right pb-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-50">
            {isReal ? (
              realRuns.length > 0 ? (
              realRuns.map(run => (
                <tr key={run.id} className="hover:bg-slate-50 transition-colors">
                  <td className="py-2.5">
                    <button onClick={() => navigate(`/projects/${projectId}/agents/${run.id}`)} className="font-mono text-blue-primary hover:underline">
                      #{run.id.slice(0, 8)}
                    </button>
                  </td>
                  <td className="py-2.5 text-slate-700">{String(record(run.report?.invocation).agent || "Earlier run")}</td>
                  <td className="py-2.5"><span className="px-1.5 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200">backend SLM</span></td>
                  <td className="py-2.5 text-right font-mono text-slate-600">—</td>
                  <td className="py-2.5 text-right font-mono text-slate-600">—</td>
                  <td className="py-2.5 text-right text-slate-600">—</td>
                  <td className="py-2.5 text-right"><StatusBadge status={run.status} /></td>
                </tr>
              ))
              ) : (
                <tr><td colSpan={7} className="py-4 text-center text-slate-400">No runs yet for this project — choose an agent above.</td></tr>
              )
            ) : (
              <>
              {[
                { id: 'run-9281', agent: 'Code Analysis Agent', model: 'Qwen-Finetuned-v3', tokens: '3,774', latency: '2.83s', toolCalls: 6, status: 'completed' },
                { id: 'run-9280', agent: 'Test Generation Agent', model: 'Qwen-Finetuned-v3', tokens: '6,267', latency: '4.21s', toolCalls: 8, status: 'completed' },
                { id: 'run-9279', agent: 'Debugging Agent', model: 'Phi-Finetuned-v2', tokens: '3,000', latency: '1.94s', toolCalls: 5, status: 'completed' },
                { id: 'run-9278', agent: 'Code Review Agent', model: 'Qwen-Finetuned-v3', tokens: '5,314', latency: '3.87s', toolCalls: 7, status: 'completed' },
                { id: 'run-9277', agent: 'Test Generation Agent', model: 'Phi-Finetuned-v2', tokens: '4,310', latency: '2.61s', toolCalls: 5, status: 'failed' },
              ].map(run => (
                <tr key={run.id} className="hover:bg-slate-50 transition-colors">
                  <td className="py-2.5">
                    <button
                      onClick={() => navigate(`/projects/${projectId}/agents/${run.id}`)}
                      className="font-mono text-blue-primary hover:underline"
                    >
                      #{run.id}
                    </button>
                  </td>
                  <td className="py-2.5 text-slate-700">{run.agent}</td>
                  <td className="py-2.5">
                    <span className={`px-1.5 py-0.5 rounded text-xs font-medium ${modelColor(run.model)}`}>{run.model}</span>
                  </td>
                  <td className="py-2.5 text-right font-mono text-slate-600">{run.tokens}</td>
                  <td className="py-2.5 text-right font-mono text-slate-600">{run.latency}</td>
                  <td className="py-2.5 text-right text-slate-600">{run.toolCalls}</td>
                  <td className="py-2.5 text-right"><StatusBadge status={run.status} /></td>
                </tr>
              ))}
              </>
            )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
