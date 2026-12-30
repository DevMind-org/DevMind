import { PageHeader, MetricCard, StatusBadge } from '../../components/common';
import { mockTokenUsageOverTime, mockLatencyOverTime } from '../../data/mock/llmops'; // demo series (chart placeholders)
import { useLatestReportAny } from '../../api/hooks';
import { reportToLLMOpsRuns } from '../../api/adapters';
import DemoBadge, { LiveBadge } from '../../components/DemoBadge';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, BarChart, Bar } from 'recharts';

export default function LLMOps() {
  const { report } = useLatestReportAny();
  const runs = report ? reportToLLMOpsRuns(report) : [];
  const totalTokens = runs.reduce((s, r) => s + r.inputTokens + r.outputTokens, 0);
  const avgLatency = runs.length ? (runs.reduce((s, r) => s + r.latency, 0) / runs.length).toFixed(2) : '0.00';
  const successRate = runs.length ? Math.round((runs.filter(r => r.status === 'success').length / runs.length) * 100) : 0;
  const totalCost = runs.reduce((s, r) => s + r.cost, 0).toFixed(4);

  const modelUsage = Object.entries(
    runs.reduce((acc, r) => {
      acc[r.model] = (acc[r.model] || 0) + 1;
      return acc;
    }, {} as Record<string, number>)
  ).map(([model, count]) => ({ model, count }));

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader title="LLMOps" subtitle="Token usage, latency, model versions, and agent run analytics" />
      <div className="mb-3"><LiveBadge isReal={!!report} /><DemoBadge isReal={!!report} /></div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        <MetricCard label="Total Tokens" value={totalTokens.toLocaleString()} sub="Last 30 days" />
        <MetricCard label="Avg Latency" value={`${avgLatency}s`} sub="p50 end-to-end" />
        <MetricCard label="Success Rate" value={`${successRate}%`} sub={`${runs.length} runs`} />
        <MetricCard label="Est. Cost" value={`$${totalCost}`} sub="Last 30 days" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        {/* Token usage */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Token Usage Over Time</h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={mockTokenUsageOverTime} barSize={6} barGap={2}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} interval={1} />
              <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={{ fontSize: 11, border: '1px solid #e2e8f0', borderRadius: 6 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="input" name="Input" fill="#0077B6" radius={[2, 2, 0, 0]} />
              <Bar dataKey="output" name="Output" fill="#00B4D8" radius={[2, 2, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Latency */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Latency Over Time</h3>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={mockLatencyOverTime}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} interval={1} />
              <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={{ fontSize: 11, border: '1px solid #e2e8f0', borderRadius: 6 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="p50" name="P50" stroke="#0077B6" strokeWidth={1.5} dot={false} />
              <Line type="monotone" dataKey="p95" name="P95" stroke="#00B4D8" strokeWidth={1.5} dot={false} />
              <Line type="monotone" dataKey="p99" name="P99" stroke="#90E0EF" strokeWidth={1.5} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Agent runs */}
      <div className="bg-white border border-slate-200 rounded-lg p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-slate-800">Recent Agent Runs</h2>
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <div className="w-2 h-2 rounded-full bg-emerald-500" /> Success
            <div className="w-2 h-2 rounded-full bg-red-500 ml-2" /> Failed
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-slate-400 border-b border-slate-100">
                <th className="text-left pb-2 font-medium">Run ID</th>
                <th className="text-left pb-2 font-medium">Agent</th>
                <th className="text-left pb-2 font-medium">Model</th>
                <th className="text-left pb-2 font-medium">Prompt</th>
                <th className="text-right pb-2 font-medium">Input</th>
                <th className="text-right pb-2 font-medium">Output</th>
                <th className="text-right pb-2 font-medium">TTFT</th>
                <th className="text-right pb-2 font-medium">Latency</th>
                <th className="text-right pb-2 font-medium">Calls</th>
                <th className="text-right pb-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-50">
              {runs.map(run => (
                <tr key={run.id} className="hover:bg-slate-50 transition-colors">
                  <td className="py-2.5 font-mono text-blue-primary">#{run.id}</td>
                  <td className="py-2.5 text-slate-700">{run.agentType}</td>
                  <td className="py-2.5">
                    <span className="text-xs px-1.5 py-0.5 bg-blue-primary/10 text-blue-primary rounded">{run.model}</span>
                  </td>
                  <td className="py-2.5 font-mono text-slate-500">{run.promptVersion}</td>
                  <td className="py-2.5 text-right font-mono text-slate-600">{run.inputTokens.toLocaleString()}</td>
                  <td className="py-2.5 text-right font-mono text-slate-600">{run.outputTokens.toLocaleString()}</td>
                  <td className="py-2.5 text-right font-mono text-slate-600">{run.ttft}s</td>
                  <td className="py-2.5 text-right font-mono text-slate-600">{run.latency}s</td>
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
