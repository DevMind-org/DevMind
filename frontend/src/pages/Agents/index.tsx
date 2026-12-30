import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import type { Agent } from '../../types';
// Audit wave 2: local static agent sheets (names/descriptions only, no fake metrics, data/mock/agents.ts untouched)
import { api, type AnalysisRun, type TargetAgent } from '../../api/client';
import { record, numberOr } from '../../api/types';
import { isRealProjectId } from '../../api/adapters';
import { PageHeader, StatusBadge } from '../../components/common';

export default function Agents() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const isReal = isRealProjectId(projectId);
  const [starting, setStarting] = useState(false);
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

  const latestReport = realRuns.find((r) => r.status === 'completed' && r.report);
  const latestTests = latestReport ? record(record(latestReport.report).tests) : {};
  const latestFailed = numberOr(latestTests.failed, 0);
  const latestFailing = Array.isArray(latestTests.failing_test_names) ? latestTests.failing_test_names.length : 0;
  const debugEnabled = latestFailed > 0 || latestFailing > 0;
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
      const run = await api().createRun(projectId, target);
      navigate(`/projects/${projectId}/agents/${run.id}`);
    } catch (err) {
      setStartError(err instanceof Error ? err.message : 'Cannot reach the API — is the backend running on http://localhost:8000?');
      setTargetBusy(null);
    }
  };

  const startRun = async () => {
    if (!projectId) return;
    setStarting(true);
    setStartError(null);
    try {
      const run = await api().createRun(projectId);
      navigate(`/projects/${projectId}/agents/${run.id}`);
    } catch (err) {
      setStartError(err instanceof Error ? err.message : 'Cannot reach the API — is the backend running on http://localhost:8000?');
    } finally {
      setStarting(false);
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
            <h3 className="text-sm font-semibold text-slate-800">Run the real pipeline</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Launches the full orchestrator (analysis → review → tests → debug → DevOps → docs) on your backend with the local SLM.
            </p>
            {startError && <p className="text-xs text-red-600 mt-1" role="alert">{startError}</p>}
          </div>
          <button
            onClick={startRun}
            disabled={starting}
            className="px-4 py-2 rounded-md bg-blue-primary hover:bg-blue-hover text-white text-sm font-semibold disabled:opacity-60"
          >
            {starting ? 'Starting…' : '▶ Run Full Pipeline'}
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 mb-6">
        {agents.map(agent => (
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
                <div className="text-slate-700 font-medium mt-0.5">{agent.lastRun}</div>
              </div>
              <div>
                <div className="text-slate-400">Avg latency</div>
                <div className="text-slate-700 font-medium mt-0.5">{agent.avgLatency}s</div>
              </div>
              <div>
                <div className="text-slate-400">Total runs</div>
                <div className="text-slate-700 font-medium mt-0.5">{agent.totalRuns}</div>
              </div>
            </div>
            <div className="space-y-2">
              <button
                onClick={() => { if (realRuns[0]) navigate(`/projects/${projectId}/agents/${realRuns[0].id}`); }}
                className="w-full text-xs py-2 border border-blue-primary/30 text-blue-primary rounded-md hover:bg-blue-50 transition-colors font-medium"
              >
                {realRuns[0] ? 'View Last Execution →' : 'No runs yet — use Run Full Pipeline above'}
              </button>
              {isReal && (
                agent.id === 'debugging' ? (
                  <button
                    disabled={!debugEnabled || targetBusy === agent.id}
                    title={debugEnabled ? 'Run only the Debug agent (reuses latest test failures)' : 'No failing tests in the latest report — nothing to debug'}
                    onClick={() => void startTargetedRun(agent.id)}
                    className="w-full text-xs py-2 rounded-md bg-blue-primary hover:bg-blue-hover text-white transition-colors font-medium disabled:opacity-40 disabled:cursor-not-allowed"
                  >
                    {targetBusy === agent.id ? 'Starting…' : debugEnabled ? '▶ Run Debug only' : 'Debug disabled — no failed tests'}
                  </button>
                ) : (
                  <button
                    disabled={targetBusy === agent.id}
                    onClick={() => void startTargetedRun(agent.id)}
                    className="w-full text-xs py-2 rounded-md bg-blue-primary hover:bg-blue-hover text-white transition-colors font-medium disabled:opacity-60"
                  >
                    {targetBusy === agent.id ? 'Starting…' : `▶ Run ${agent.name.replace(' Agent', '')} only`}
                  </button>
                )
              )}
            </div>
          </div>
        ))}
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
                  <td className="py-2.5 text-slate-700">Full Pipeline</td>
                  <td className="py-2.5"><span className="px-1.5 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200">backend SLM</span></td>
                  <td className="py-2.5 text-right font-mono text-slate-600">—</td>
                  <td className="py-2.5 text-right font-mono text-slate-600">—</td>
                  <td className="py-2.5 text-right text-slate-600">—</td>
                  <td className="py-2.5 text-right"><StatusBadge status={run.status} /></td>
                </tr>
              ))
              ) : (
                <tr><td colSpan={7} className="py-4 text-center text-slate-400">No runs yet for this project — use Run Full Pipeline or an agent button above.</td></tr>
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
