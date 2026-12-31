import { Link } from 'react-router';
import { BarChart, Bar, CartesianGrid, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import type { AnalysisRun } from '../../api/client';
import { useProjects } from '../../api/hooks';
import { record, stringOr } from '../../api/types';
import { PageHeader, MetricCard, StatusBadge } from '../../components/common';

function measurement(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null;
}

function stepsForRun(run: AnalysisRun) {
  const usage = run.report?.step_usage;
  if (!Array.isArray(usage)) return [];
  return usage.flatMap((value, index) => {
    const step = record(value);
    const input = measurement(step.prompt_tokens);
    const output = measurement(step.completion_tokens);
    const latency = measurement(step.latency_ms);
    const model = stringOr(step.model, '').trim();
    if (!model && input === null && output === null && latency === null) return [];
    return [{
      key: run.id + '-' + index,
      runId: run.id,
      projectId: run.project_id,
      sample: String(run.report?.source).includes('fixture'),
      adapter:run.report?.engine==='adapter', status:stringOr(step.status,''),route:stringOr(step.step,''),
      agent: stringOr(step.agent, '') || stringOr(step.step, '') || 'Unknown agent',
      prompt: stringOr(step.prompt_version, ''),
      input, output, latency, model,
    }];
  });
}

type Usage = ReturnType<typeof stepsForRun>[number];

function summarize(rows: Usage[], metric: 'input' | 'output' | 'latency') {
  const values = rows.map(row => row[metric]).filter((n): n is number => n !== null);
  if (!values.length) return { value: null, count: 0 };
  const sum = values.reduce((a, b) => a + b);
  return { value: metric === 'latency' ? sum / values.length : sum, count: values.length };
}

function format(value: number | null) {
  return value?.toLocaleString(undefined, { maximumFractionDigits: 1 }) ?? 'N/A';
}

export default function LLMOps() {
  const { runs, loading, error } = useProjects();
  const recent = runs.slice(0, 50);
  const rows = recent.flatMap(stepsForRun);
  const measuredRuns = new Set(rows.map(row => row.runId)).size;
  const sampleRuns = new Set(rows.filter(row => row.sample).map(row => row.runId)).size;
  const models = new Set(rows.map(row => row.model).filter(Boolean));
  const input = summarize(rows, 'input');
  const output = summarize(rows, 'output');
  const latency = summarize(rows, 'latency');
  const coverage = (count: number) => `Recorded on ${count} of ${rows.length} steps`;

  const byAgent = Array.from(new Set(rows.map(row => row.agent)), agent => {
    const steps = rows.filter(row => row.agent === agent);
    return {
      agent: agent.replace(/_/g, ' '),
      input: summarize(steps, 'input').value,
      output: summarize(steps, 'output').value,
      latency: summarize(steps, 'latency').value,
    };
  });
  const charts = [
    {
      title: 'Tokens by agent',
      data: byAgent.filter(row => row.input !== null || row.output !== null),
      bars: [
        { key: 'input', label: 'Input', fill: '#0077B6', count: input.count },
        { key: 'output', label: 'Output', fill: '#00B4D8', count: output.count },
      ],
    },
    {
      title: 'Mean step latency by agent (ms)',
      data: byAgent.filter(row => row.latency !== null),
      bars: [{ key: 'latency', label: 'Mean latency (ms)', fill: '#0077B6', count: latency.count }],
    },
  ];

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader title="LLMOps" subtitle="Model usage across all projects · Up to 50 most recent runs" />
      {loading || error || !rows.length ? (
        <div role={error ? 'alert' : 'status'} className="p-6 bg-white border border-slate-200 rounded-lg text-sm text-slate-600">
          {loading ? 'Loading model usage…' : error || 'No model usage recorded in recent runs. Run an AI agent to collect measurements.'}
        </div>
      ) : (
        <>
          <p className="mb-4 text-sm text-slate-600">
            {measuredRuns} of {recent.length} runs reported usage. Missing measurements are excluded.
            {sampleRuns > 0 && <span className="ml-2 inline-flex items-center gap-1 text-amber-700">
              <StatusBadge status="Demo data" /> Includes {sampleRuns} sample project {sampleRuns === 1 ? 'run' : 'runs'}.
            </span>}
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
            <MetricCard label="Input tokens" value={format(input.value)} sub={coverage(input.count)} />
            <MetricCard label="Output tokens" value={format(output.value)} sub={coverage(output.count)} />
            <MetricCard label="Mean latency (ms)" value={format(latency.value)} sub={coverage(latency.count)} />
            <MetricCard label="Distinct models" value={models.size || 'N/A'} sub={coverage(rows.filter(row => row.model).length)} />
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
            {charts.map(({ title, data, bars }) => (
              <div key={title} className="min-w-0 bg-white border border-slate-200 rounded-lg p-5">
                <h2 className="text-sm font-semibold text-slate-700 mb-4">{title}</h2>
                {!data.length ? <p className="text-sm text-slate-500">No measurements recorded.</p> : (
                  <ResponsiveContainer width="100%" height={Math.max(170, data.length * 48 + 52)}>
                    <BarChart data={data} layout="vertical" barSize={12}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" horizontal={false} />
                      <XAxis type="number" tick={{ fontSize: 10, fill: '#64748b' }} axisLine={false} tickLine={false} />
                      <YAxis type="category" dataKey="agent" width={100} tick={{ fontSize: 11, fill: '#475569' }} axisLine={false} tickLine={false} />
                      <Tooltip contentStyle={{ fontSize: 12, borderRadius: 6 }} formatter={value => format(measurement(value))} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      {bars.filter(bar => bar.count > 0).map(bar =>
                        <Bar key={bar.key} dataKey={bar.key} name={bar.label} fill={bar.fill} />)}
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            ))}
          </div>
          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <h2 className="text-sm font-semibold text-slate-800 mb-4">Reported agent steps</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-xs whitespace-nowrap">
                <thead>
                  <tr className="text-slate-500 border-b border-slate-100">
                    {['Run', 'Agent', 'Model', 'Prompt version'].map(label =>
                      <th key={label} className="text-left pb-2 pr-4 font-medium">{label}</th>)}
                    {['Input tokens', 'Output tokens', 'Latency (ms)'].map(label =>
                      <th key={label} className="text-right pb-2 pl-4 font-medium">{label}</th>)}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map(row => (
                    <tr key={row.key} className="hover:bg-slate-50 text-slate-700">
                      <td className="py-2.5 pr-4">
                        <Link to={row.adapter ? "/verification?project="+row.projectId+"&run="+row.runId : `/projects/${row.projectId}/agents/${row.runId}`} title={row.runId}
                          className="font-mono text-blue-primary hover:underline">{row.runId.slice(0, 8)}</Link>
                        {row.sample && <span className="ml-2"><StatusBadge status="Demo data" /></span>}
                      </td>
                      <td className="pr-4">{row.agent.replace(/_/g, ' ')}{row.adapter && <div className='text-xs text-slate-500'>{row.route} · {row.status}</div>}</td>
                      <td className="pr-4">{row.model || 'N/A'}</td>
                      <td className="pr-4 font-mono text-slate-500">{row.prompt || 'N/A'}</td>
                      <td className="pl-4 text-right font-mono">{format(row.input)}</td>
                      <td className="pl-4 text-right font-mono">{format(row.output)}</td>
                      <td className="pl-4 text-right font-mono">{format(row.latency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
