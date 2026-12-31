import { useState } from 'react';
import { useParams } from 'react-router';
import { mockPipelines } from '../../data/mock/pipelines';
import { PageHeader, PipelineIcon, StatusBadge } from '../../components/common';

export default function CICD() {
    const { projectId } = useParams();

  const pipelines = mockPipelines.filter(
    p => p.projectId === projectId
  );

  const latest = pipelines[0];

  const [selected, setSelected] = useState<string | undefined>(
    latest?.id
  );

  if (!latest) {
    return (
      <div className="p-6 max-w-[1200px] mx-auto">
        <PageHeader
          title="CI/CD"
          subtitle="Pipeline execution history and deployment status"
        />

        <div className="mt-6 bg-white border border-slate-200 rounded-lg p-6 text-center">
          <p className="text-sm text-slate-500">
            No pipelines found for this project.
          </p>
        </div>
      </div>
    );
  }

  const selectedPipeline =
    pipelines.find(p => p.id === selected) ?? latest;

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="CI/CD"
        subtitle="Pipeline execution history and deployment status"
        actions={
          <button className="px-4 py-2 bg-blue-primary text-white text-sm font-medium rounded-md hover:bg-blue-hover">
            Trigger Pipeline
          </button>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Latest pipeline detail */}
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg p-5">
          <div className="flex items-center justify-between mb-5">
            <div>
              <div className="flex items-center gap-2 mb-1">
                <h2 className="text-base font-bold text-slate-900">Pipeline #{selectedPipeline.number}</h2>
                <StatusBadge status={selectedPipeline.status} size="md" />
              </div>
              <div className="flex items-center gap-3 text-xs text-slate-500">
                <code className="bg-slate-100 px-1.5 py-0.5 rounded font-mono">{selectedPipeline.branch}</code>
                <code className="bg-slate-100 px-1.5 py-0.5 rounded font-mono">{selectedPipeline.commit}</code>
                <span>Duration: {selectedPipeline.duration}</span>
              </div>
            </div>
          </div>

          {/* Stages */}
          <div className="space-y-0">
            {selectedPipeline.stages.map((stage, i) => (
              <div key={i} className="flex items-center gap-3">
                <div className="flex flex-col items-center">
                  <PipelineIcon status={stage.status} />
                  {i < selectedPipeline.stages.length - 1 && (
                    <div className={`w-px h-8 ${stage.status === 'success' ? 'bg-emerald-200' : 'bg-slate-200'}`} />
                  )}
                </div>
                <div className={`flex-1 flex items-center justify-between py-3 border-b border-slate-50 ${i === selectedPipeline.stages.length - 1 ? 'border-0' : ''}`}>
                  <span className="text-sm text-slate-800">{stage.name}</span>
                  <div className="flex items-center gap-3">
                    <span className="text-xs font-mono text-slate-400">{stage.duration}</span>
                    <StatusBadge status={stage.status} />
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Timeline bar */}
          <div className="mt-5 pt-4 border-t border-slate-100">
            <div className="text-xs text-slate-500 mb-2">Stage Timeline</div>
            <div className="flex h-6 rounded overflow-hidden gap-0.5">
              {selectedPipeline.stages.filter(s => s.duration !== '0s').map((stage, i) => {
                const total = selectedPipeline.stages.reduce((sum, s) => sum + parseInt(s.duration || '0'), 0);
                const dur = parseInt(stage.duration || '0');
                const pct = total > 0 ? (dur / total) * 100 : 0;
                const color = stage.status === 'success' ? 'bg-emerald-400' : stage.status === 'failed' ? 'bg-red-400' : 'bg-slate-300';
                return (
                  <div
                    key={i}
                    className={`${color} flex items-center justify-center group relative`}
                    style={{ width: `${pct}%` }}
                    title={`${stage.name}: ${stage.duration}`}
                  >
                    {pct > 8 && <span className="text-white text-xs font-medium truncate px-1">{stage.duration}</span>}
                  </div>
                );
              })}
            </div>
            <div className="flex mt-1">
              {selectedPipeline.stages.filter(s => s.duration !== '0s').map((s, i) => (
                <div key={i} className="text-xs text-slate-400 truncate" style={{ flex: `0 0 ${100 / selectedPipeline.stages.filter(s => s.duration !== '0s').length}%` }}>
                  {s.name}
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* History */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-3">Pipeline History</h3>
          <div className="space-y-2">
            {pipelines.map(p => (
              <button
                key={p.id}
                onClick={() => setSelected(p.id)}
                className={`w-full flex items-center gap-3 p-3 rounded-lg border text-left transition-colors ${
                  selected === p.id ? 'border-blue-primary bg-blue-50' : 'border-slate-200 hover:border-slate-300'
                }`}
              >
                <div className={`w-2 h-2 rounded-full flex-shrink-0 ${p.status === 'success' ? 'bg-emerald-500' : p.status === 'failed' ? 'bg-red-500' : 'bg-amber-500'}`} />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-800">#{p.number}</span>
                    <StatusBadge status={p.status} />
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-500 mt-0.5">
                    <code className="font-mono">{p.branch.length > 16 ? p.branch.substring(0, 16) + '…' : p.branch}</code>
                    <span>·</span>
                    <span>{p.duration}</span>
                  </div>
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
