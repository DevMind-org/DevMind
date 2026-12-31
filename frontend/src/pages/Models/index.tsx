import DemoBadge from '../../components/DemoBadge';
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { mockModels } from '../../data/mock/models';
import { PageHeader, StatusBadge } from '../../components/common';

export default function Models() {
  const navigate = useNavigate();
  const [defaultModel, setDefaultModel] = useState('model-2');

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <div role="note" className="flex flex-wrap items-center gap-2 mb-4 px-2 py-3 border border-amber-200 rounded-lg bg-amber-50 text-xs text-amber-900">
        <DemoBadge isReal={false} />
        This sample catalog is for comparison. Changing the default here only affects this preview.
      </div>
      <PageHeader title="AI Models" subtitle="Available models for code analysis, test generation, and agent tasks" />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {mockModels.map(model => (
          <div
            key={model.id}
            className={`bg-white border rounded-lg p-5 hover:shadow-sm transition-all cursor-pointer ${
              model.id === defaultModel ? 'border-blue-primary/40 bg-blue-50/30' : 'border-slate-200'
            }`}
            onClick={() => navigate(`/models/${model.id}`)}
          >
            <div className="flex items-start justify-between mb-3">
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <h3 className="text-base font-bold text-slate-900">{model.name}</h3>
                  {model.id === defaultModel && (
                    <span className="text-xs px-2 py-0.5 bg-blue-primary text-white rounded-full font-medium">Default</span>
                  )}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <span className="text-xs px-2 py-0.5 bg-slate-100 text-slate-600 rounded">{model.type}</span>
                  <span className="text-xs px-2 py-0.5 bg-slate-100 text-slate-600 rounded">{model.parameters}</span>
                  <span className="text-xs px-2 py-0.5 bg-amber-50 text-amber-700 border border-amber-200 rounded">{model.quantization}</span>
                  {model.finetuned && (
                    <span className="text-xs px-2 py-0.5 bg-cyan-pale text-cyan-hover border border-blue-light rounded">Fine-tuned</span>
                  )}
                </div>
              </div>
              <StatusBadge status={model.status} />
            </div>

            {model.finetuned && model.trainingMethod && (
              <div className="text-xs text-slate-500 mb-3">
                {model.trainingMethod} · {model.dataset}
              </div>
            )}

            <div className="grid grid-cols-2 gap-3 mb-4">
              <div>
                <div className="text-xs text-slate-400 mb-2">Performance</div>
                {[
                  { label: 'Latency', value: `${model.latency}s` },
                  { label: 'TTFT', value: `${model.ttft}s` },
                  { label: 'Tokens/sec', value: model.tokensPerSec },
                  { label: 'Memory', value: `${model.memoryGB}GB` },
                ].map(m => (
                  <div key={m.label} className="flex justify-between text-xs mb-1">
                    <span className="text-slate-500">{m.label}</span>
                    <span className="font-mono text-slate-700 font-medium">{m.value}</span>
                  </div>
                ))}
              </div>
              <div>
                <div className="text-xs text-slate-400 mb-2">Quality</div>
                {[
                  { label: 'Code Accuracy', value: model.codeCorrectness },
                  { label: 'Test Pass Rate', value: model.testPassRate },
                  { label: 'Bug Detection', value: model.bugDetection },
                  { label: 'Sec Detection', value: model.securityDetection },
                ].map(m => (
                  <div key={m.label} className="mb-1">
                    <div className="flex justify-between text-xs mb-0.5">
                      <span className="text-slate-500">{m.label}</span>
                      <span className="font-mono font-medium text-slate-700">{m.value}%</span>
                    </div>
                    <div className="h-1 bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full bg-blue-primary"
                        style={{ width: `${m.value}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="flex gap-2 pt-3 border-t border-slate-100">
              <button
                onClick={e => { e.stopPropagation(); navigate(`/models/${model.id}`); }}
                className="flex-1 py-2 text-xs border border-slate-200 text-slate-600 rounded-md hover:bg-slate-50 transition-colors"
              >
                View Details
              </button>
              {model.id !== defaultModel && (
                <button
                  onClick={e => { e.stopPropagation(); setDefaultModel(model.id); }}
                  className="flex-1 py-2 text-xs bg-blue-primary text-white rounded-md hover:bg-blue-hover transition-colors"
                >
                  Set as Default
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
