import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router';
// mock notifications removed (audit wave 2): activity derived from real runs below
import { useProjects } from '../../api/hooks';
import { api, type AnalysisRun } from '../../api/client';
import DemoBadge from '../../components/DemoBadge';
import { MetricCard, StatusBadge, Button } from '../../components/common';
import AnalysisModal from '../../components/common/AnalysisModal';

const Icon = ({ d, size = 16 }: { d: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

export default function Dashboard() {
  const navigate = useNavigate();
  const [analysisModalOpen, setAnalysisModalOpen] = useState(false);
  const { projects, isReal } = useProjects();
  const [allRuns, setAllRuns] = useState<AnalysisRun[]>([]);
  useEffect(() => {
    let cancelled = false;
    api().listRuns().then((r) => { if (!cancelled) setAllRuns(r); }).catch(() => { if (!cancelled) setAllRuns([]); });
    return () => { cancelled = true; };
  }, []);
  const recentRuns = allRuns.slice(0, 6);
  const activeRuns = allRuns.filter((r) => r.status === 'running' || r.status === 'pending');
  const completedRuns = allRuns.filter((r) => r.status === 'completed');
  const pendingApprovals = allRuns.filter((r) => r.status === 'approval_required').length;
  const runCount = allRuns.length;

  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';

  const stats = [
    { label: 'Projects', value: projects.length, sub: isReal ? 'From the backend' : 'Backend unreachable', icon: 'M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z' },
    { label: 'Analyses', value: runCount, sub: isReal ? 'Real runs in DB' : 'Backend unreachable', icon: 'M22 12h-4l-3 9L9 3l-3 9H2' },
    { label: 'In progress', value: activeRuns.length, sub: activeRuns.length ? 'Running now' : 'Nothing running', icon: 'M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z' },
    { label: 'Completed', value: completedRuns.length, sub: 'Finished pipelines', icon: 'M9 11l3 3L22 4' },
    { label: 'Approvals waiting', value: pendingApprovals, sub: pendingApprovals ? 'Needs your decision' : 'Nothing pending', icon: 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z' },
    { label: 'Recent runs', value: recentRuns.length, sub: 'Latest activity', icon: 'M13 2L3 14h9l-1 8 10-12h-9l1-8z' },
  ];

  const recentActivity = recentRuns.length
    ? recentRuns.map((r) => ({
        icon: r.status === 'completed' ? '✅' : r.status === 'failed' ? '✗' : '⟳',
        text: `Run ${r.id.slice(0, 8)} — ${r.status}`,
        sub: new Date(r.created_at).toLocaleString(),
        color: 'text-blue-primary',
      }))
    : [{ icon: '—', text: 'No runs yet', sub: 'Launch a pipeline from AI Agents', color: 'text-slate-400' }];

  const aiTimeline = recentRuns.map((r) => ({
    time: new Date(r.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    agent: 'Full Pipeline',
    project: projects.find((p) => p.id === r.project_id)?.name ?? r.project_id.slice(0, 8),
    tokens: r.report ? 'in report' : '—',
    status: r.status === 'completed' ? 'success' : r.status === 'failed' ? 'failed' : 'running',
  }));

  return (
    <div className="p-6 max-w-[1400px] mx-auto">
      {/* Header */}
      <div className="flex items-start justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{greeting}, Mohamed 👋</h1>
          <p className="text-slate-500 text-sm mt-1">Here's what's happening across your software projects.<DemoBadge isReal={isReal} /></p>
        </div>
        <Button
          variant="primary"
          size="md"
          icon={<Icon d="M12 5v14M5 12h14" size={14} />}
          onClick={() => navigate('/projects/connect')}
        >
          Connect Repository
        </Button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
        {stats.map(s => (
          <MetricCard key={s.label} label={s.label} value={s.value} sub={s.sub} />
        ))}
      </div>

      {/* Main grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Projects */}
        <div className="lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-800">Recent Projects</h2>
            <button onClick={() => navigate('/projects')} className="text-sm text-blue-primary hover:underline">View all →</button>
          </div>
          <div className="space-y-3">
            {projects.slice(0, 4).map(p => (
              <div
                key={p.id}
                className="bg-white border border-slate-200 rounded-lg p-4 hover:border-blue-primary/30 hover:shadow-sm transition-all cursor-pointer"
                onClick={() => navigate(`/projects/${p.id}`)}
              >
                <div className="flex items-start justify-between mb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-sm font-semibold text-slate-800">{p.name}</h3>
                      <StatusBadge status={p.status} />
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5 font-mono">{p.repo}</div>
                  </div>
                  <div className="text-xs text-slate-400 flex-shrink-0 ml-4">{p.lastAnalysis}</div>
                </div>
                <div className="flex items-center gap-4 text-xs">
                  <div className="flex items-center gap-1.5">
                    <div className="w-16 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full"
                        style={{ width: `${p.quality}%`, background: p.quality >= 80 ? '#059669' : p.quality >= 60 ? '#d97706' : '#dc2626' }}
                      />
                    </div>
                    <span className="text-slate-600 font-medium">Quality {p.quality}</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <span className="text-slate-400">Coverage</span>
                    <span className="text-slate-700 font-medium">{p.coverage}%</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <span className="text-slate-400">Security</span>
                    <span className={`font-medium ${p.securityFindings === 0 ? 'text-emerald-600' : p.securityFindings <= 2 ? 'text-amber-600' : 'text-red-600'}`}>
                      {p.securityFindings} {p.securityFindings === 1 ? 'finding' : 'findings'}
                    </span>
                  </div>
                  <div className="ml-auto flex items-center gap-1">
                    <span className="px-1.5 py-0.5 rounded text-xs bg-slate-100 text-slate-600">{p.language}</span>
                    <span className="px-1.5 py-0.5 rounded text-xs bg-slate-100 text-slate-600">{p.framework}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right column */}
        <div className="space-y-4">
          {/* Activity */}
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <h2 className="text-sm font-semibold text-slate-800 mb-3">Recent Activity</h2>
            <div className="space-y-3">
              {recentActivity.map((a, i) => (
                <div key={i} className="flex items-start gap-2.5">
                  <span className="text-base flex-shrink-0">{a.icon}</span>
                  <div className="min-w-0">
                    <div className="text-xs text-slate-700 leading-relaxed">{a.text}</div>
                    <div className="text-xs text-slate-400 mt-0.5">{a.sub}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* AI Activity */}
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <div className="flex items-center gap-2 mb-3">
              <div className="w-1.5 h-1.5 rounded-full bg-cyan-accent animate-pulse" />
              <h2 className="text-sm font-semibold text-slate-800">AI Activity</h2>
            </div>
            <div className="space-y-2">
              {aiTimeline.map((a, i) => (
                <div key={i} className="flex items-center gap-2 text-xs">
                  <span className="text-slate-400 font-mono flex-shrink-0 w-10">{a.time}</span>
                  <div className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${a.status === 'success' ? 'bg-emerald-500' : 'bg-red-500'}`} />
                  <span className="text-slate-600 truncate">{a.agent}</span>
                  <span className="text-slate-400 ml-auto flex-shrink-0">{a.tokens}</span>
                </div>
              ))}
            </div>
            <button
              onClick={() => navigate('/llmops')}
              className="mt-3 text-xs text-blue-primary hover:underline"
            >
              View all agent runs →
            </button>
          </div>

          {/* Quick actions */}
          <div className="bg-navy rounded-lg p-4">
            <h2 className="text-sm font-semibold text-white mb-3">Quick Actions</h2>
            <div className="space-y-2">
              <button
                onClick={() => {
                  const first = projects[0];
                  if (first) navigate(`/projects/${first.id}/agents`);
                  else setAnalysisModalOpen(true);
                }}
                className="w-full text-left px-3 py-2 rounded-md bg-white/10 hover:bg-white/15 text-sidebar-text text-xs transition-colors"
              >
                ⚡ {isReal && projects[0] ? `Run analysis on ${projects[0].name}` : 'Run analysis (demo)'}
              </button>
              <button
                onClick={() => navigate(projects[0] ? `/projects/${projects[0].id}/tests` : '/projects/proj-1/tests')}
                className="w-full text-left px-3 py-2 rounded-md bg-white/10 hover:bg-white/15 text-sidebar-text text-xs transition-colors"
              >
                🧪 Generate tests for {projects[0]?.name ?? 'PaymentService'}
              </button>
              <button
                onClick={() => navigate('/evaluation')}
                className="w-full text-left px-3 py-2 rounded-md bg-white/10 hover:bg-white/15 text-sidebar-text text-xs transition-colors"
              >
                📊 Compare model performance
              </button>
            </div>
          </div>
        </div>
      </div>

      {analysisModalOpen && (
        <AnalysisModal
          projectName={projects[0]?.name ?? "E-commerce API"}
          projectId={projects[0]?.id}
          onClose={() => setAnalysisModalOpen(false)}
        />
      )}
    </div>
  );
}
