import { useState } from 'react';
import { useParams } from 'react-router';
import { mockAgentRun } from '../../data/mock/agents';
import { PageHeader, StatusBadge } from '../../components/common';
import type { AgentNode } from '../../types';

export default function AgentRun() {
  const { runId } = useParams();
  const run = mockAgentRun;
  const [selectedNode, setSelectedNode] = useState<AgentNode | null>(null);

  const nodeColor = (type: string, status: string) => {
    if (type === 'control') return 'bg-slate-800 text-white border-slate-700';
    if (type === 'agent') return 'bg-blue-primary text-white border-blue-hover';
    if (type === 'tool') return 'bg-cyan-accent text-navy border-cyan-hover';
    return 'bg-slate-100 text-slate-700 border-slate-200';
  };

  const pipelineNodes = run.nodes.filter(n => n.type !== 'control');

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title={`Agent Run #${run.id}`}
        badge={<StatusBadge status={run.status} size="md" />}
        subtitle={`${run.agentType} · ${run.timestamp}`}
      />

      {/* Meta stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        {[
          { label: 'Total Tokens', value: (run.inputTokens + run.outputTokens).toLocaleString() },
          { label: 'Total Latency', value: `${run.latency}s` },
          { label: 'Tool Calls', value: run.toolCalls },
          { label: 'Model', value: run.model },
        ].map(m => (
          <div key={m.label} className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-xs text-slate-500">{m.label}</div>
            <div className="text-sm font-bold text-slate-800 mt-0.5">{m.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Graph */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">LangGraph Execution</h3>
          <div className="flex flex-col items-center gap-0">
            {/* Start */}
            <div className="px-4 py-1.5 rounded-full bg-slate-800 text-white text-xs font-bold mb-2">START</div>
            <div className="w-px h-4 bg-slate-300" />

            {pipelineNodes.map((node, i) => (
              <div key={node.id} className="flex flex-col items-center w-full">
                <button
                  onClick={() => setSelectedNode(selectedNode?.id === node.id ? null : node)}
                  className={`w-full max-w-48 text-center px-3 py-2.5 rounded-lg border agent-node text-xs font-semibold transition-all ${nodeColor(node.type, node.status)} ${
                    selectedNode?.id === node.id ? 'ring-2 ring-offset-2 ring-blue-primary shadow-md' : 'hover:shadow-sm'
                  }`}
                >
                  <div className="font-semibold">{node.name}</div>
                  <div className="flex items-center justify-center gap-1.5 mt-1 opacity-80">
                    {node.latency && <span>{node.latency}s</span>}
                    {node.toolCalls && <span>· {node.toolCalls} calls</span>}
                    {node.model && <span>· {node.model.replace('Qwen-Finetuned', 'QFT').replace('Phi-Finetuned', 'PFT')}</span>}
                  </div>
                </button>
                {i < pipelineNodes.length - 1 && <div className="w-px h-4 bg-slate-300" />}
              </div>
            ))}

            <div className="w-px h-4 bg-slate-300" />
            <div className="px-4 py-1.5 rounded-full bg-slate-800 text-white text-xs font-bold mt-0">END</div>
          </div>

          <div className="mt-4 pt-4 border-t border-slate-100 flex gap-3 text-xs">
            <div className="flex items-center gap-1.5"><div className="w-3 h-3 rounded bg-blue-primary" /><span className="text-slate-500">Agent</span></div>
            <div className="flex items-center gap-1.5"><div className="w-3 h-3 rounded bg-cyan-accent" /><span className="text-slate-500">Tool</span></div>
            <div className="flex items-center gap-1.5"><div className="w-3 h-3 rounded bg-slate-800" /><span className="text-slate-500">Control</span></div>
          </div>
        </div>

        {/* Node detail */}
        <div className="lg:col-span-2">
          {selectedNode ? (
            <div className="bg-white border border-slate-200 rounded-lg p-5 h-full">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <h3 className="text-base font-bold text-slate-900">{selectedNode.name}</h3>
                  <div className="flex items-center gap-2 mt-1">
                    <span className={`text-xs px-2 py-0.5 rounded font-medium ${selectedNode.type === 'agent' ? 'bg-blue-primary/10 text-blue-primary' : 'bg-cyan-accent/10 text-cyan-hover'}`}>
                      {selectedNode.type}
                    </span>
                    <StatusBadge status={selectedNode.status} />
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5">
                {selectedNode.model && <div><div className="text-xs text-slate-400">Model</div><div className="text-sm font-semibold text-slate-800 mt-0.5">{selectedNode.model}</div></div>}
                {selectedNode.inputTokens && <div><div className="text-xs text-slate-400">Input tokens</div><div className="text-sm font-semibold text-slate-800 mt-0.5">{selectedNode.inputTokens.toLocaleString()}</div></div>}
                {selectedNode.outputTokens && <div><div className="text-xs text-slate-400">Output tokens</div><div className="text-sm font-semibold text-slate-800 mt-0.5">{selectedNode.outputTokens.toLocaleString()}</div></div>}
                {selectedNode.latency && <div><div className="text-xs text-slate-400">Latency</div><div className="text-sm font-semibold text-slate-800 mt-0.5">{selectedNode.latency}s</div></div>}
                {selectedNode.toolCalls !== undefined && <div><div className="text-xs text-slate-400">Tool calls</div><div className="text-sm font-semibold text-slate-800 mt-0.5">{selectedNode.toolCalls}</div></div>}
              </div>

              {selectedNode.input && (
                <details className="mb-3" open>
                  <summary className="text-xs font-semibold text-slate-600 cursor-pointer mb-2">Input</summary>
                  <div className="bg-slate-50 border border-slate-200 rounded p-3 text-xs text-slate-700 font-mono leading-relaxed whitespace-pre-wrap">
                    {selectedNode.input}
                  </div>
                </details>
              )}
              {selectedNode.output && (
                <details open>
                  <summary className="text-xs font-semibold text-slate-600 cursor-pointer mb-2">Output</summary>
                  <div className="bg-emerald-50 border border-emerald-200 rounded p-3 text-xs text-slate-700 font-mono leading-relaxed whitespace-pre-wrap">
                    {selectedNode.output}
                  </div>
                </details>
              )}
            </div>
          ) : (
            <div className="bg-white border border-slate-200 rounded-lg p-5 h-full flex flex-col">
              <h3 className="text-sm font-semibold text-slate-700 mb-4">Execution Timeline</h3>
              <div className="space-y-3 flex-1">
                {pipelineNodes.map((node, i) => (
                  <div key={node.id} className="flex items-center gap-3 text-sm">
                    <div className={`w-2 h-2 rounded-full flex-shrink-0 ${node.type === 'agent' ? 'bg-blue-primary' : 'bg-cyan-accent'}`} />
                    <span className="text-slate-700 flex-1">{node.name}</span>
                    {node.latency && <span className="text-xs text-slate-400 font-mono">{node.latency}s</span>}
                    {node.toolCalls !== undefined && node.toolCalls > 0 && (
                      <span className="text-xs text-slate-400">{node.toolCalls} calls</span>
                    )}
                    <StatusBadge status={node.status} />
                  </div>
                ))}
              </div>
              <p className="text-xs text-slate-400 mt-6">Click a node in the graph to inspect its details, input, and output.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
