import DemoBadge from '../../components/DemoBadge';
import { useParams, useNavigate } from 'react-router';
import { mockModels } from '../../data/mock/models';
import { PageHeader, StatusBadge } from '../../components/common';
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, ResponsiveContainer, Tooltip } from 'recharts';

export default function ModelDetail() {
  const { modelId } = useParams();
  const navigate = useNavigate();
  const model = mockModels.find(m => m.id === modelId);

  if (!model) return <div className="p-6 text-slate-500">Model not found</div>;

  const radarData = [
    { metric: 'Code Accuracy', value: model.codeCorrectness },
    { metric: 'Test Pass Rate', value: model.testPassRate },
    { metric: 'Bug Detection', value: model.bugDetection },
    { metric: 'Security', value: model.securityDetection },
    { metric: 'Speed', value: Math.min(100, Math.round((1 / model.latency) * 100)) },
    { metric: 'Memory Eff.', value: Math.max(0, 100 - model.memoryGB * 5) },
  ];

  return (
    <div className="p-6 max-w-[1000px] mx-auto">
      <div role="note" className="flex flex-wrap items-center gap-2 mb-4 px-2 py-3 border border-amber-200 rounded-lg bg-amber-50 text-xs text-amber-900">
        <DemoBadge isReal={false} />
        These example settings and scores are independent of the running model server.
      </div>
      <PageHeader
        title={model.name}
        badge={<StatusBadge status={model.status} size="md" />}
        subtitle={`${model.type} · ${model.parameters} parameters · ${model.quantization}`}
        actions={
          <button onClick={() => navigate('/models')} className="text-sm text-slate-500 hover:text-slate-700">
            ← Back to Models
          </button>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Config */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Model Configuration</h3>
          <div className="space-y-2.5 text-sm">
            {[
              { label: 'Name', value: model.name },
              { label: 'Type', value: model.type },
              { label: 'Base Model', value: model.baseModel || model.name },
              { label: 'Parameters', value: model.parameters },
              { label: 'Quantization', value: model.quantization },
              { label: 'Context Length', value: model.contextLength.toLocaleString() + ' tokens' },
              { label: 'Fine-tuned', value: model.finetuned ? 'Yes' : 'No' },
              { label: 'Training Method', value: model.trainingMethod || '—' },
              { label: 'Dataset', value: model.dataset || '—' },
            ].map(row => (
              <div key={row.label} className="flex justify-between py-1.5 border-b border-slate-50">
                <span className="text-slate-500">{row.label}</span>
                <span className="font-medium text-slate-800">{row.value}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Radar */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Capability Profile</h3>
          <ResponsiveContainer width="100%" height={240}>
            <RadarChart data={radarData}>
              <PolarGrid stroke="#e2e8f0" />
              <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11, fill: '#64748b' }} />
              <Radar dataKey="value" stroke="#0077B6" fill="#0077B6" fillOpacity={0.15} strokeWidth={1.5} />
              <Tooltip contentStyle={{ fontSize: 11, border: '1px solid #e2e8f0', borderRadius: 6 }} />
            </RadarChart>
          </ResponsiveContainer>
        </div>

        {/* Performance */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Performance Metrics</h3>
          <div className="grid grid-cols-2 gap-4">
            {[
              { label: 'Avg Latency', value: `${model.latency}s`, sub: 'end-to-end' },
              { label: 'TTFT', value: `${model.ttft}s`, sub: 'time to first token' },
              { label: 'Tokens/sec', value: model.tokensPerSec, sub: 'decode speed' },
              { label: 'Memory', value: `${model.memoryGB}GB`, sub: 'VRAM usage' },
            ].map(m => (
              <div key={m.label} className="bg-slate-50 rounded-lg p-3">
                <div className="text-xs text-slate-500 mb-1">{m.label}</div>
                <div className="text-xl font-bold text-slate-800">{m.value}</div>
                <div className="text-xs text-slate-400 mt-0.5">{m.sub}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Quality */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Quality Benchmarks</h3>
          <div className="space-y-3">
            {[
              { label: 'Code Correctness', value: model.codeCorrectness },
              { label: 'Test Pass Rate', value: model.testPassRate },
              { label: 'Bug Detection F1', value: model.bugDetection },
              { label: 'Security Detection', value: model.securityDetection },
            ].map(m => (
              <div key={m.label}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-slate-600">{m.label}</span>
                  <span className="font-bold text-slate-800">{m.value}%</span>
                </div>
                <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all"
                    style={{
                      width: `${m.value}%`,
                      background: m.value >= 80 ? '#059669' : m.value >= 70 ? '#0077B6' : '#d97706',
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
