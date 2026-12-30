import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import { api, type AnalysisRun, type FinalReport } from '../../api/client';
import { isRealProjectId, reportPassRate, reportReview, reportSemgrepMetrics } from '../../api/adapters';
import { useProjects } from '../../api/hooks';
import DemoBadge from '../../components/DemoBadge';
import { Button, PageHeader, StatusBadge } from '../../components/common';

const Icon = ({ d, size = 14 }: { d: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

const filters = ['All', 'Active', 'Analyzing', 'Needs Attention'];

interface ProjectCardData {
  semgrepTotal: number | null;
  semgrepHigh: number | null;
  passRate: number | null;
  reviewVerdict: string | null;
  gateStatus: string | null;
}

export default function Projects() {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('All');
  const { projects: allProjects, isReal, loading } = useProjects();
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [removedIds, setRemovedIds] = useState<Set<string>>(new Set());
  // Latest-report summaries per project (real agent data for the cards).
  const [cardData, setCardData] = useState<Record<string, ProjectCardData>>({});

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const runs = await api().listRuns();
        const latestByProject = new Map<string, AnalysisRun>();
        for (const run of runs) {
          if (run.status === 'completed' && run.report && !latestByProject.has(run.project_id)) {
            latestByProject.set(run.project_id, run);
          }
        }
        const entries: [string, ProjectCardData][] = [];
        await Promise.all(
          [...latestByProject.entries()].map(async ([projectId, run]) => {
            try {
              const report: FinalReport = await api().getReport(run.id);
              const semgrep = reportSemgrepMetrics(report);
              const review = report.review ? reportReview(report) : null;
              const gate =
                report.quality_gate &&
                typeof report.quality_gate === 'object' &&
                !Array.isArray(report.quality_gate)
                  ? (report.quality_gate as Record<string, unknown>)
                  : {};
              const gateStatus =
                gate && typeof gate === 'object' && 'status' in gate && typeof gate.status === 'string'
                  ? gate.status
                  : gate && typeof gate === 'object' && 'quality_gate' in gate
                    ? String((gate.quality_gate as Record<string, unknown> | undefined)?.status ?? '')
                    : '';
              entries.push([
                projectId,
                {
                  semgrepTotal: semgrep ? semgrep.total : null,
                  semgrepHigh: semgrep ? semgrep.highCritical : null,
                  passRate: reportPassRate(report),
                  reviewVerdict: review?.verdict ?? null,
                  gateStatus: gateStatus || null,
                },
              ]);
            } catch {
              // Card simply shows N/A for this project.
            }
          }),
        );
        if (!cancelled) setCardData(Object.fromEntries(entries));
      } catch {
        if (!cancelled) setCardData({});
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const handleDelete = async (projectId: string, projectName: string) => {
    if (!window.confirm(`Delete "${projectName}" and all its runs? This cannot be undone.`)) return;
    setDeletingId(projectId);
    setDeleteError(null);
    try {
      await api().deleteProject(projectId);
      setRemovedIds((prev) => new Set(prev).add(projectId));
    } catch (err) {
      setDeleteError(
        err instanceof Error
          ? `${err.message} — if you still see this project, hard-refresh (Ctrl+Shift+R) and retry.`
          : 'Delete failed',
      );
    } finally {
      setDeletingId(null);
    }
  };

  const filtered = allProjects.filter(p => !removedIds.has(p.id)).filter(p => {
    const matchesSearch = p.name.toLowerCase().includes(search.toLowerCase()) ||
      p.repo.toLowerCase().includes(search.toLowerCase());
    if (filter === 'All') return matchesSearch;
    if (filter === 'Active') return matchesSearch && p.status === 'active';
    if (filter === 'Analyzing') return matchesSearch && p.status === 'analyzing';
    if (filter === 'Needs Attention') return matchesSearch && p.status === 'needs_attention';
    return matchesSearch;
  });

  const pipelineColor = (s: string) => {
    if (s === 'success') return 'text-emerald-600';
    if (s === 'failed') return 'text-red-600';
    if (s === 'running') return 'text-blue-primary';
    return 'text-slate-500';
  };

  const pipelineLabel = (s: string) => {
    if (s === 'success') return '✓ Passing';
    if (s === 'failed') return '✗ Failed';
    if (s === 'running') return '⟳ Running';
    return '— Unknown';
  };

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="My Projects"
        subtitle={isReal ? 'Your real projects from the backend' : 'Demo projects (backend unreachable or no projects yet)'}
        actions={
          <Button
            variant="primary"
            icon={<Icon d="M12 5v14M5 12h14" />}
            onClick={() => navigate('/projects/connect')}
          >
            Connect Repository
          </Button>
        }
      />

      <div className="mb-3"><DemoBadge isReal={isReal} />{loading && <span className="text-xs text-slate-400">Loading projects…</span>}</div>
      {deleteError && <p className="mb-3 text-sm text-red-600" role="alert">{deleteError}</p>}

      {/* Filters */}
      <div className="flex items-center gap-3 mb-5 flex-wrap">
        <div className="relative flex-1 min-w-48 max-w-sm">
          <Icon d="M21 21l-6-6m2-5a7 7 0 1 1-14 0 7 7 0 0 1 14 0z" size={14} />
          <svg className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
            <path d="M21 21l-6-6m2-5a7 7 0 1 1-14 0 7 7 0 0 1 14 0z" />
          </svg>
          <input
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search projects..."
            className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary focus:border-blue-primary"
          />
        </div>
        <div className="flex items-center gap-1">
          {filters.map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 text-sm rounded-md font-medium transition-colors ${filter === f ? 'bg-navy text-white' : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'}`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      {/* Project cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {filtered.map(p => {
          const data = cardData[p.id];
          return (
          <div
            key={p.id}
            className="bg-white border border-slate-200 rounded-lg p-5 hover:border-blue-primary/40 hover:shadow-md transition-all cursor-pointer flex flex-col"
            onClick={() => navigate(`/projects/${p.id}`)}
          >
            <div className="flex items-start justify-between mb-3">
              <div>
                <h3 className="text-base font-semibold text-slate-900">{p.name}</h3>
                <div className="flex items-center gap-1.5 mt-1">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" className="text-slate-500">
                    <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823.81 1.064 1.156 2.164.116 1.807.777 3.904 1.214 6.5.437 1.169.6.772 1.053.286.386.776.312 1.116.261 1.517.06 1.013.014 2.135.014 3.258 0 1.124-.015 2.249-.014 3.258.001.381.066.717.261 1.116.452.904 1.049 1.56 2.004 2.052" transform="scale(0.6) translate(4,4)" />
                  </svg>
                  <span className="text-xs text-slate-500 font-mono">{p.repo}</span>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={p.status} />
                {isRealProjectId(p.id) ? (
                  <button
                    type="button"
                    disabled={deletingId === p.id}
                    onClick={(e) => { e.stopPropagation(); void handleDelete(p.id, p.name); }}
                    className="text-xs px-2 py-1 rounded border border-red-300 text-red-600 hover:bg-red-50 disabled:opacity-50"
                    title="Delete this project and all its runs"
                  >
                    {deletingId === p.id ? 'Deleting…' : 'Delete'}
                  </button>
                ) : (
                  <span
                    className="text-xs px-2 py-1 rounded border border-slate-200 text-slate-400"
                    title="Demo project — delete is disabled. Create a real project (local or GitHub URL) to get a Delete button."
                  >
                    Demo · no delete
                  </span>
                )}
              </div>
            </div>

            <p className="text-xs text-slate-500 mb-4 leading-relaxed">{p.description}</p>

            {/* Tech badges */}
            <div className="flex flex-wrap gap-1 mb-4">
              {p.technologies.map(t => (
                <span key={t} className="px-2 py-0.5 rounded text-xs bg-slate-100 text-slate-600">{t}</span>
              ))}
            </div>

            {/* Agent results — real data only, N/A instead of invented zeroes */}
            <div className="grid grid-cols-3 gap-2 mb-4 text-center">
              <div>
                <div className="text-lg font-bold text-slate-800">
                  {data?.semgrepTotal != null ? data.semgrepTotal : 'N/A'}
                </div>
                <div className="text-xs text-slate-400">Semgrep findings</div>
                <div className="text-[11px] text-slate-400">
                  {data?.semgrepHigh != null ? `${data.semgrepHigh} high/critical` : 'no analysis yet'}
                </div>
              </div>
              <div>
                <div className="text-lg font-bold text-slate-700">
                  {data?.passRate != null ? `${data.passRate}%` : 'N/A'}
                </div>
                <div className="text-xs text-slate-400">Test pass rate</div>
                <div className="text-[11px] text-slate-400">{data?.passRate != null ? 'passed / total' : 'no tests yet'}</div>
              </div>
              <div>
                <div className="text-lg font-bold text-slate-700 truncate" title={data?.reviewVerdict ?? ''}>
                  {data?.reviewVerdict ?? 'N/A'}
                </div>
                <div className="text-xs text-slate-400">Review verdict</div>
                <div className="text-[11px] text-slate-400">{data?.gateStatus ? `Gate ${data.gateStatus}` : 'no review yet'}</div>
              </div>
            </div>

            <div className="mt-auto flex items-center justify-between pt-3 border-t border-slate-100">
              <div className="text-xs text-slate-400">
                Last analyzed: <span className="text-slate-600">{p.lastAnalysis}</span>
              </div>
              <span className={`text-xs font-medium ${pipelineColor(p.pipelineStatus)}`}>
                {pipelineLabel(p.pipelineStatus)}
              </span>
            </div>
          </div>
          );
        })}
      </div>
    </div>
  );
}
