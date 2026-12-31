import { useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { api, type AnalysisRun, type FinalReport, type TargetAgent } from '../../api/client';
import { reportPassRate, reportSemgrepMetrics } from '../../api/adapters';
import { useProjects } from '../../api/hooks';
import { record, stringOr } from '../../api/types';
import { Button, PageHeader, StatusBadge } from '../../components/common';

const filters = ['All', 'In progress', 'Needs attention'];

// Reports can include inputs inherited from another run. Keep the newest
// output of each producer in the recent history returned by useProjects.
function cardData(runs: AnalysisRun[]) {
  function output(agent: TargetAgent, section: keyof FinalReport) {
    const row = runs.find(r =>
      r.status === 'completed' && r.report && r.report.status !== 'failed' &&
      (!r.target_agent || r.target_agent === agent) && Object.keys(record(r.report[section])).length > 0
    );
    return (row?.report ?? null) as FinalReport | null;
  }

  const analysis = output('code_analysis', 'analysis');
  const tests = output('test_generation', 'tests');
  const review = output('review', 'review');
  const quality = output('quality', 'quality_gate');
  const gate = record(quality?.quality_gate);
  return {
    semgrep: reportSemgrepMetrics(analysis),
    passRate: reportPassRate(tests),
    verdict: stringOr(review?.review?.verdict, '') || 'N/A',
    gate: stringOr(gate.status, '') || stringOr(record(gate.quality_gate).status, ''),
    fixture: [analysis, tests, review, quality].some(r => r?.source === 'fixture'),
  };
}

export default function Projects() {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('All');
  const { projects, runs, loading, error } = useProjects();
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [removedIds, setRemovedIds] = useState<Set<string>>(new Set());

  async function handleDelete(projectId: string, projectName: string) {
    if (deletingId || !window.confirm(`Delete "${projectName}" and all its runs? This cannot be undone.`)) return;
    setDeletingId(projectId);
    setDeleteError(null);
    try {
      await api().deleteProject(projectId);
      setRemovedIds(prev => new Set(prev).add(projectId));
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : 'Delete failed.');
    } finally {
      setDeletingId(null);
    }
  }

  const active = projects.filter(p => !removedIds.has(p.id));
  const query = search.trim().toLowerCase();
  const cards = active.map(project => ({
    project,
    history: runs.filter(run => run.project_id === project.id),
  })).filter(({ project, history }) => {
    if (!project.name.toLowerCase().includes(query) && !project.repo.toLowerCase().includes(query)) return false;
    if (filter === 'In progress') return history.some(run => run.status === 'running' || run.status === 'pending');
    if (filter === 'Needs attention') {
      return history.some(run => run.status === 'approval_required') ||
        history[0]?.status === 'failed' || history[0]?.report?.status === 'partial';
    }
    return true;
  });

  const header = (
    <PageHeader
      title="My Projects"
      subtitle="Select a project to choose an agent or explore its reports."
      actions={
        <Button variant="primary" onClick={() => navigate('/projects/connect')}>
          <span aria-hidden="true">+</span> Connect Repository
        </Button>
      }
    />
  );

  if (loading || error || !active.length) {
    return (
      <div className="p-6 max-w-[1200px] mx-auto">
        {header}
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
          {loading ? <p role="status">Loading projects…</p> : error ? (
            <div role="alert">
              <p className="mb-3 text-red-600">{error}</p>
              <Button onClick={() => window.location.reload()}>Retry</Button>
            </div>
          ) : (
            <>
              <h2 className="text-base font-semibold text-slate-800 mb-2">No projects yet</h2>
              <p className="mb-4">Import a local folder, connect GitHub or try the sample.</p>
              <Button onClick={() => navigate('/projects/connect')}>Create your first project</Button>
            </>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      {header}
      {deleteError && <p className="mb-3 text-sm text-red-600" role="alert">{deleteError}</p>}
      <div className="flex items-center gap-3 mb-5 flex-wrap">
        <input type="search" aria-label="Search projects" value={search} onChange={e => setSearch(e.target.value)}
          placeholder="Search projects..." className="flex-1 min-w-48 max-w-sm px-3 py-2 border border-slate-200 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary" />
        <div className="flex flex-wrap items-center gap-1">
          {filters.map(f => (
            <button key={f} onClick={() => setFilter(f)} aria-pressed={filter === f}
              className={`px-3 py-1.5 text-sm rounded-md font-medium transition-colors ${filter === f ? 'bg-navy text-white' : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'}`}>
              {f}
            </button>
          ))}
        </div>
      </div>

      {!cards.length && (
        <div role="status" className="text-sm text-slate-500">
          No matching projects.{' '}
          <button className="text-blue-primary hover:underline" onClick={() => { setSearch(''); setFilter('All'); }}>
            Clear filters
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {cards.map(({ project, history }) => {
          const data = cardData(history);
          const latest = history[0];
          return (
            <div key={project.id} className="relative bg-white border border-slate-200 rounded-lg p-5 hover:border-blue-primary/40 hover:shadow-md transition-all flex flex-col">
              <div className="flex items-start justify-between gap-2 mb-3">
                <div className="min-w-0">
                  <h3 className="text-base font-semibold text-slate-900 break-words">
                    <Link to={`/projects/${project.id}`} className="after:absolute after:inset-0 after:rounded-lg">{project.name}</Link>
                  </h3>
                  <p className="mt-1 text-xs text-slate-500 font-mono break-all">{project.repo}</p>
                </div>
                <button type="button" disabled={deletingId !== null} onClick={() => void handleDelete(project.id, project.name)}
                  className="relative z-10 text-xs px-2 py-1 rounded border border-red-300 text-red-600 hover:bg-red-50 disabled:opacity-50"
                  title="Delete this project and all its runs">
                  {deletingId === project.id ? 'Deleting…' : 'Delete'}
                </button>
              </div>
              <div className="flex flex-wrap gap-1 mb-4">
                {project.technologies.map(t => (
                  <span key={t} className="px-2 py-0.5 rounded text-xs bg-slate-100 text-slate-600">{t}</span>
                ))}
                {data.fixture && <StatusBadge status="Demo data" />}
              </div>
              <div className="grid grid-cols-3 gap-2 mb-4 text-center text-xs text-slate-500">
                <div>
                  <div className="text-lg font-bold text-slate-800">{data.semgrep?.total ?? 'N/A'}</div>
                  Semgrep findings
                  {data.semgrep && <p>{data.semgrep.highCritical} high/critical</p>}
                </div>
                <div>
                  <div className="text-lg font-bold text-slate-800">{data.passRate == null ? 'N/A' : `${data.passRate}%`}</div>
                  Test pass rate
                </div>
                <div>
                  <div className="text-lg font-bold text-slate-800 truncate" title={data.verdict}>{data.verdict}</div>
                  Review verdict
                  {data.gate && <p>Gate {data.gate}</p>}
                </div>
              </div>
              <div className="mt-auto flex items-center justify-between gap-2 pt-3 border-t border-slate-100 text-xs text-slate-500">
                {latest ? (
                  <>
                    <time dateTime={latest.created_at}>{new Date(latest.created_at).toLocaleString()}</time>
                    <StatusBadge status={latest.report?.status === 'partial' ? 'Partial report' : latest.status.replace(/_/g, ' ')} />
                  </>
                ) : 'No recent runs'}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
