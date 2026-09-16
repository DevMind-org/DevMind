import { useParams, useNavigate } from 'react-router';
import { mockAgents, mockAgentRun } from '../../data/mock/agents';
import { PageHeader, StatusBadge } from '../../components/common';

export default function Agents() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const agents = mockAgents.filter(a => a.projectId === projectId);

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
            <button
              onClick={() => navigate(`/projects/${projectId}/agents/run-9281`)}
              className="w-full text-xs py-2 border border-blue-primary/30 text-blue-primary rounded-md hover:bg-blue-50 transition-colors font-medium"
            >
              View Last Execution →
            </button>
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
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
