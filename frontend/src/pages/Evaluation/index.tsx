import DemoBadge from '../../components/DemoBadge';
import { useState } from 'react';
import { mockEvaluations } from '../../data/mock/models';
import { PageHeader, StatusBadge } from '../../components/common';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';

const COLORS = ['#0077B6', '#00B4D8', '#90E0EF', '#03045E'];

export default function Evaluation() {
  const [selected, setSelected] = useState(mockEvaluations[0].id);
  const eval_ = mockEvaluations.find(e => e.id === selected) || mockEvaluations[0];

  const qualityData = eval_.metrics.map(m => ({
    model: m.model.length > 14 ? m.model.substring(0, 14) + '…' : m.model,
    'Code Acc.': m.codeCorrectness,
    'Test Pass': m.testPassRate,
    'Bug Det.': m.bugDetection,
    'Sec Det.': m.securityDetection,
  }));

  const perfData = eval_.metrics.map(m => ({
    model: m.model.length > 14 ? m.model.substring(0, 14) + '…' : m.model,
    'Latency (s)': m.latency,
    'TTFT (s)': m.ttft,
    'Tokens/s': m.tokensPerSec,
    'Memory (GB)': m.memoryGB,
  }));

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <div role="note" className="flex flex-wrap items-center gap-2 mb-4 px-2 py-3 border border-amber-200 rounded-lg bg-amber-50 text-xs text-amber-900">
        <DemoBadge isReal={false} />
        These experiments use sample scores. Open Adapter Lab for the recorded benchmarks.
      </div>
      <PageHeader title="Model Evaluation" subtitle="A/B experiments comparing model configurations and training approaches" />

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Experiment list */}
        <div className="lg:col-span-1">
          <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">Experiments</h3>
          <div className="space-y-2">
            {mockEvaluations.map(e => (
              <button
                key={e.id}
                onClick={() => setSelected(e.id)}
                className={`w-full text-left p-3 rounded-lg border transition-colors ${
                  selected === e.id ? 'border-blue-primary bg-blue-50' : 'border-slate-200 bg-white hover:border-slate-300'
                }`}
              >
                <div className="text-sm font-semibold text-slate-800 mb-1">{e.name}</div>
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-500">{e.createdAt.split('T')[0]}</span>
                  <StatusBadge status={e.status} />
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Charts */}
        <div className="lg:col-span-3 space-y-5">
          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <div className="mb-4">
              <h2 className="text-base font-bold text-slate-900">{eval_.name}</h2>
              <p className="text-sm text-slate-500 mt-0.5">{eval_.description}</p>
            </div>

            {eval_.metrics.length === 0 ? (
              <div className="text-center py-12 text-slate-400 text-sm">
                <div className="text-2xl mb-2">⟳</div>
                Experiment is currently running...
              </div>
            ) : (
              <>
                <h3 className="text-sm font-semibold text-slate-700 mb-3">Quality Metrics (%)</h3>
                <ResponsiveContainer width="100%" height={220}>
                  <BarChart data={qualityData} barGap={2} barCategoryGap={24}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="model" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                    <YAxis domain={[50, 100]} tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ fontSize: 11, border: '1px solid #e2e8f0', borderRadius: 6 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    {['Code Acc.', 'Test Pass', 'Bug Det.', 'Sec Det.'].map((key, i) => (
                      <Bar key={key} dataKey={key} fill={COLORS[i]} radius={[2, 2, 0, 0]} barSize={16} />
                    ))}
                  </BarChart>
                </ResponsiveContainer>

                <h3 className="text-sm font-semibold text-slate-700 mb-3 mt-5">Performance Metrics</h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-slate-400 border-b border-slate-100">
                        <th className="text-left pb-2 font-medium">Model</th>
                        <th className="text-right pb-2 font-medium">Latency</th>
                        <th className="text-right pb-2 font-medium">TTFT</th>
                        <th className="text-right pb-2 font-medium">Tok/s</th>
                        <th className="text-right pb-2 font-medium">Memory</th>
                        <th className="text-right pb-2 font-medium">Tokens Used</th>
                      </tr>
                    </thead>
                    <tbody>
                      {eval_.metrics.map((m, i) => (
                        <tr key={i} className="border-b border-slate-50 hover:bg-slate-50">
                          <td className="py-2.5 font-medium text-slate-800">{m.model}</td>
                          <td className="py-2.5 text-right font-mono text-slate-600">{m.latency}s</td>
                          <td className="py-2.5 text-right font-mono text-slate-600">{m.ttft}s</td>
                          <td className="py-2.5 text-right font-mono text-slate-600">{m.tokensPerSec}</td>
                          <td className="py-2.5 text-right font-mono text-slate-600">{m.memoryGB}GB</td>
                          <td className="py-2.5 text-right font-mono text-slate-600">{m.tokenConsumption.toLocaleString()}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
