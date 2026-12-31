import DemoBadge from '../../components/DemoBadge';
import { PageHeader, MetricCard } from '../../components/common';

const deployments = [
  { name: 'Frontend', pods: '2/2', status: 'running', cpu: '12%', mem: '128Mi', image: 'nginx:1.24' },
  { name: 'FastAPI Backend', pods: '3/3', status: 'running', cpu: '34%', mem: '512Mi', image: 'acme/backend:2.4.1' },
  { name: 'LangGraph Workers', pods: '2/2', status: 'running', cpu: '78%', mem: '2Gi', image: 'acme/workers:1.2.0' },
  { name: 'MCP Gateway', pods: '2/2', status: 'running', cpu: '8%', mem: '256Mi', image: 'acme/mcp-gateway:0.3.1' },
  { name: 'Model Server', pods: '1/1', status: 'running', cpu: '92%', mem: '8Gi', image: 'acme/model-server:1.0.0' },
];

const nodes = [
  { name: 'cpu-node-1', type: 'CPU', role: 'worker', cpu: '67%', mem: '72%', pods: 12, status: 'ready' },
  { name: 'cpu-node-2', type: 'CPU', role: 'worker', cpu: '41%', mem: '55%', pods: 9, status: 'ready' },
  { name: 'gpu-node-1', type: 'GPU', role: 'worker', cpu: '88%', mem: '94%', pods: 3, status: 'ready' },
];

const services = [
  { name: 'frontend-service', type: 'LoadBalancer', port: '80:31000', ip: '10.0.0.1' },
  { name: 'backend-service', type: 'ClusterIP', port: '8000:8000', ip: '10.0.0.12' },
  { name: 'agent-service', type: 'ClusterIP', port: '8080:8080', ip: '10.0.0.15' },
  { name: 'model-service', type: 'ClusterIP', port: '8001:8001', ip: '10.0.0.20' },
];

const cpuColor = (pct: string) => {
  const v = parseInt(pct);
  if (v >= 80) return 'bg-red-400';
  if (v >= 60) return 'bg-amber-400';
  return 'bg-emerald-400';
};

export default function Infrastructure() {
  const clusterPods = nodes.reduce((count, node) => count + node.pods, 0);
  const deploymentPods = deployments.flatMap(deployment =>
    Array.from({ length: Number(deployment.pods.split('/')[0]) }, () => deployment.name)
  );
  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="Infrastructure"
        subtitle="Illustrative Kubernetes cluster and selected deployments. Live cluster monitoring is unavailable."
        badge={<DemoBadge isReal={false} />}
      />

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        <MetricCard label="Cluster pods" value={clusterPods} sub="Across all example nodes" />
        <MetricCard label="Nodes" value={nodes.length} sub={`${nodes.filter(n => n.status === 'ready').length} ready`} />
        <MetricCard label="Services" value={services.length} sub="Listed services" />
        <MetricCard label="Deployments" value={deployments.length} sub="Selected deployments" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Nodes */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Cluster Nodes</h3>
          <div className="space-y-4">
            {nodes.map(n => (
              <div key={n.name} className="border border-slate-200 rounded-lg p-3">
                <div className="flex items-center justify-between mb-2">
                  <div>
                    <div className="text-sm font-semibold text-slate-800">{n.name}</div>
                    <div className="flex items-center gap-1.5 mt-0.5">
                      <span className={`text-xs px-1.5 py-0.5 rounded font-medium ${n.type === 'GPU' ? 'bg-purple-50 text-purple-700' : 'bg-blue-50 text-blue-primary'}`}>{n.type}</span>
                      <span className="text-xs text-slate-400">{n.pods} pods</span>
                    </div>
                  </div>
                  <div className="w-2 h-2 rounded-full bg-emerald-500" />
                </div>
                <div className="space-y-1.5">
                  <div>
                    <div className="flex justify-between text-xs mb-0.5"><span className="text-slate-500">CPU</span><span className="font-mono text-slate-700">{n.cpu}</span></div>
                    <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                      <div className={`h-full rounded-full ${cpuColor(n.cpu)}`} style={{ width: n.cpu }} />
                    </div>
                  </div>
                  <div>
                    <div className="flex justify-between text-xs mb-0.5"><span className="text-slate-500">Memory</span><span className="font-mono text-slate-700">{n.mem}</span></div>
                    <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                      <div className={`h-full rounded-full ${cpuColor(n.mem)}`} style={{ width: n.mem }} />
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Deployments */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Deployments</h3>
          <div className="space-y-3">
            {deployments.map(d => (
              <div key={d.name} className="p-3 border border-slate-200 rounded-lg hover:border-blue-primary/30 transition-colors">
                <div className="flex items-center justify-between mb-1.5">
                  <div className="text-sm font-semibold text-slate-800">{d.name}</div>
                  <span className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded font-medium">
                    {d.pods} running
                  </span>
                </div>
                <div className="text-xs font-mono text-slate-400 truncate">{d.image}</div>
                <div className="flex gap-3 mt-1.5 text-xs text-slate-500">
                  <span>CPU: <span className="text-slate-700 font-medium">{d.cpu}</span></span>
                  <span>Mem: <span className="text-slate-700 font-medium">{d.mem}</span></span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Services + pods grid */}
        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <h3 className="text-sm font-semibold text-slate-700 mb-3">Services</h3>
            <div className="space-y-2">
              {services.map(s => (
                <div key={s.name} className="flex items-center justify-between text-xs p-2 border border-slate-100 rounded">
                  <div>
                    <div className="font-mono text-slate-700 font-medium">{s.name}</div>
                    <div className="text-slate-400">{s.type} · {s.ip}</div>
                  </div>
                  <div className="font-mono text-slate-500">{s.port}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-navy rounded-lg p-5">
            <h3 className="text-sm font-semibold text-white mb-3">Pod Grid</h3>
            <div className="grid grid-cols-4 gap-2">
              {deploymentPods.map((name, i) => (
                <div
                  key={i}
                  className="aspect-square rounded bg-emerald-500/20 border border-emerald-500/30 flex items-center justify-center"
                  title={`${name} pod`}
                >
                  <div className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                </div>
              ))}
            </div>
            <div className="mt-3 text-xs text-sidebar-muted">{deploymentPods.length} running pods in the selected deployments</div>
          </div>
        </div>
      </div>
    </div>
  );
}
