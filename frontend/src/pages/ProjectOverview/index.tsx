import AdapterTasks from "../Projects/AdapterTasks";
import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import { findProject, useAgentReports, useLastReport, useProjects } from '../../api/hooks';
import { api, type AgentStep } from '../../api/client';
import { reportToIssues, reportSemgrepMetrics, reportPassRate } from '../../api/adapters';
import { Button, MetricCard, StatusBadge } from '../../components/common';

export default function ProjectOverview() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { projects, loading: loadingProjects } = useProjects();
  const project = findProject(projects, projectId);
  const { report, runId, loading, error } = useLastReport(projectId);
  const analysis = useAgentReports(projectId, 'code_analysis', undefined, 1);
  const tests = useAgentReports(projectId, 'test_generation', undefined, 1);
  const latestAnalysis = analysis.reports[0];
  const latestTests = tests.reports[0];
  const semgrep = reportSemgrepMetrics(latestAnalysis ?? null);
  const passRate = reportPassRate(latestTests ?? null);
  const coverage = latestTests?.tests?.coverage_percent;
  const agents = `/projects/${projectId}/agents`;
  const [traceSteps, setTraceSteps] = useState<AgentStep[]>([]);

  useEffect(() => {
    setTraceSteps([]);
    if (!runId) return;
    let cancelled = false;
    api().getTrace(runId).then((t) => { if (!cancelled) setTraceSteps(t); }).catch(() => { if (!cancelled) setTraceSteps([]); });
    return () => { cancelled = true; };
  }, [runId]);

  if (loadingProjects) return <div role="status" className="p-6 text-slate-500">Loading project…</div>;
  if (!project) return <div className="p-6 text-slate-500">Project not found</div>;

  const detectedTechs: { name: string; evidence: string[] }[] = (() => {
    if (!latestAnalysis) return [];
    const raw = latestAnalysis.analysis?.technologies_detected;
    if (!Array.isArray(raw)) return [];
    return raw
      .filter((t): t is { name: string; evidence?: string[] } => !!t && typeof t === 'object' && typeof (t as { name?: unknown }).name === 'string')
      .map((t) => ({ name: t.name, evidence: Array.isArray(t.evidence) ? t.evidence.filter((e): e is string => typeof e === 'string') : [] }));
  })();

  const insights = latestAnalysis
    ? reportToIssues(latestAnalysis, projectId ?? '').slice(0, 4).map((issue) => ({
        text: `${issue.file}:${issue.line} — ${issue.title}`,
        severity: issue.severity,
        action: 'View issues',
        link: `issues?run=${latestAnalysis.run_id}`,
      }))
    : [];

  const severityColor = (s: string) => {
    if (s === 'high') return 'border-l-red-500 bg-red-50';
    if (s === 'medium') return 'border-l-amber-500 bg-amber-50';
    return 'border-l-blue-primary bg-blue-50';
  };

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      {/* Header */}
      <div className="flex flex-wrap gap-3 items-start justify-between mb-6">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-xl font-bold text-slate-900">{project.name}</h1>
            <StatusBadge status={project.status} size="md" />
          </div>
          <div className="flex items-center gap-4 text-sm text-slate-500">
            <span className="flex items-center gap-1.5">
              {project.repo.startsWith("Local folder") ? (
                <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /></svg>
              ) : <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
                <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z" />
              </svg>}
              {project.repo}
            </span>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button onClick={() => navigate(`/verification?project=${project.id}&mode=workflow`)}>Agent workflow</Button>
          <Button
            variant="primary"
            icon={<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" /></svg>}
            onClick={() => navigate(`/projects/${projectId}/agents`)}
          >
            Choose an agent
          </Button>
        </div>
      </div>

      <AdapterTasks key={project.id} projectId={project.id} />

      {/* Tech stack — detected deterministically from file evidence (latest report) */}
      <div className="flex items-center gap-2 mb-6 flex-wrap">
        {detectedTechs.length > 0 ? (
          detectedTechs.map((t) => (
            <span
              key={t.name}
              title={t.evidence.join(', ')}
              className="px-2.5 py-1 bg-cyan-pale border border-blue-light text-blue-primary text-xs font-medium rounded-md cursor-help"
            >
              {t.name}
            </span>
          ))
        ) : (
          project.technologies.map(t => (
            <span key={t} className="px-2.5 py-1 bg-cyan-pale border border-blue-light text-blue-primary text-xs font-medium rounded-md">{t}</span>
          ))
        )}
        {detectedTechs.length === 0 && (
          <span className="text-xs text-slate-400">Run Code Analysis to detect technologies from files</span>
        )}
      </div>

      {(latestAnalysis?.source === 'fixture' || latestTests?.source === 'fixture' || report?.source === 'fixture') && (
        <p className="mb-4 text-xs text-amber-700 bg-amber-50 border border-amber-200 p-3 rounded-lg">
          Demo data · {[
            report?.source === 'fixture' && 'Latest report',
            latestAnalysis?.source === 'fixture' && 'Code analysis',
            latestTests?.source === 'fixture' && 'Test results',
          ].filter(Boolean).join(' / ')} based on sample project files.
        </p>
      )}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
        <MetricCard label="Latest report" value={loading ? '…' : report?.status ?? '—'} sub={error || (runId ? runId.slice(0, 8) : 'No report selected')} />
        <MetricCard label="Semgrep findings" value={analysis.loading ? '…' : semgrep?.total ?? 'N/A'} sub={analysis.error || 'Latest analysis'} />
        <MetricCard label="Test pass rate" value={tests.loading ? '…' : passRate != null ? `${passRate}%` : 'N/A'} sub={tests.error || 'Latest test report'} />
        <MetricCard label="Coverage" value={tests.loading ? '…' : typeof coverage === 'number' ? `${coverage}%` : 'N/A'} sub={tests.error || 'Latest test report'} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg p-5">
          <div className="flex items-center justify-between gap-3 mb-4">
            <h2 className="text-sm font-semibold text-slate-800">Recorded steps</h2>
            {runId && (
              <Button size="sm" onClick={() => navigate(`${agents}/${runId}`)}>Open run #{runId.slice(0, 8)}</Button>
            )}
          </div>
          {!traceSteps.length && (
            <p className="text-sm text-slate-500">
              {loading ? 'Loading…' : runId ? 'No recorded steps available.' : 'Choose an agent to get started.'}
            </p>
          )}
          {traceSteps.map(step => (
            <div key={step.id} className="flex items-center justify-between border-b border-slate-100 py-2 text-sm">
              <span className="text-slate-700">{step.agent.replace(/_/g, ' ')}</span>
              <StatusBadge status={step.status} />
            </div>
          ))}
        </div>

        {/* Insights */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <div className="flex items-center gap-2 mb-4">
            <div className="w-1.5 h-1.5 rounded-full bg-cyan-accent" />
            <h2 className="text-sm font-semibold text-slate-800">Latest analysis findings</h2>
          </div>
          <div className="space-y-3">
            {insights.length === 0 && <p className="text-xs text-slate-500">{analysis.loading ? 'Loading…' : latestAnalysis ? 'No findings reported.' : 'No analysis available yet.'}</p>}
            {insights.map((ins, i) => (
              <div key={i} className={`border-l-4 pl-3 py-2 rounded-r ${severityColor(ins.severity)}`}>
                <p className="text-xs text-slate-700 leading-relaxed mb-2">{ins.text}</p>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => navigate(`/projects/${projectId}/${ins.link}`)}
                    className="text-xs font-medium text-blue-primary hover:underline"
                  >
                    {ins.action}
                  </button>
                </div>
              </div>
            ))}
          </div>
          <button
            onClick={() => navigate(`/projects/${projectId}/agents`)}
            className="mt-4 w-full py-2 text-xs text-center text-cyan-hover bg-cyan-pale border border-blue-light rounded-md hover:bg-blue-light/30 transition-colors font-medium"
          >
            Choose another agent →
          </button>
        </div>
      </div>


    </div>
  );
}
