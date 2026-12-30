import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import { findProject, useLastReport, useProjects } from '../../api/hooks';
import { api, type AgentStep } from '../../api/client';
import { reportToIssues, aggregateAgentStatus } from '../../api/adapters';
import { Button, ScoreRing, StatusBadge, PipelineIcon } from '../../components/common';
import AnalysisModal from '../../components/common/AnalysisModal';

const PIPELINE_AGENTS: { key: string; label: string }[] = [
  { key: 'code_analysis', label: 'Code Analysis' },
  { key: 'review', label: 'Code Review' },
  { key: 'test_generation', label: 'Test Generation + Sandbox' },
  { key: 'debug', label: 'Debugging' },
  { key: 'devops', label: 'DevOps' },
  { key: 'documentation', label: 'Documentation' },
];

export default function ProjectOverview() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [analysisOpen, setAnalysisOpen] = useState(false);
  const { projects } = useProjects();
  const project = findProject(projects, projectId);
  const { report, runId } = useLastReport(projectId);
  const [traceSteps, setTraceSteps] = useState<AgentStep[]>([]);

  useEffect(() => {
    if (!runId) { setTraceSteps([]); return; }
    let cancelled = false;
    api().getTrace(runId).then((t) => { if (!cancelled) setTraceSteps(t); }).catch(() => { if (!cancelled) setTraceSteps([]); });
    return () => { cancelled = true; };
  }, [runId]);

  const pipelineStages = PIPELINE_AGENTS.map(({ key, label }) => {
    const statuses = traceSteps.filter((s) => s.agent.split('.')[0] === key).map((s) => s.status);
    const agg = statuses.length ? aggregateAgentStatus(statuses) : 'ready';
    return { label, icon: '•', status: agg === 'completed' ? 'success' : agg === 'failed' ? 'failed' : agg === 'running' ? 'running' : 'pending' };
  });
  const hasPipelineData = traceSteps.length > 0;

  if (!project) return <div className="p-6 text-slate-500">Project not found</div>;

  const detectedTechs: { name: string; evidence: string[] }[] = (() => {
    if (!report) return [];
    const raw = (report.analysis as Record<string, unknown> | undefined)?.technologies_detected;
    if (!Array.isArray(raw)) return [];
    return raw
      .filter((t): t is { name: string; evidence?: string[] } => !!t && typeof t === 'object' && typeof (t as { name?: unknown }).name === 'string')
      .map((t) => ({ name: t.name, evidence: Array.isArray(t.evidence) ? t.evidence.filter((e): e is string => typeof e === 'string') : [] }));
  })();

  const insights = report
    ? reportToIssues(report, projectId ?? '').slice(0, 4).map((issue) => ({
        text: `${issue.file}:${issue.line} — ${issue.title}`,
        severity: issue.severity,
        action: 'View Issue',
        link: 'issues',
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
      <div className="flex items-start justify-between mb-6">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-xl font-bold text-slate-900">{project.name}</h1>
            <StatusBadge status={project.status} size="md" />
          </div>
          <div className="flex items-center gap-4 text-sm text-slate-500">
            <span className="flex items-center gap-1.5">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
                <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z" />
              </svg>
              {project.repo}
            </span>
            <span className="px-2 py-0.5 bg-slate-100 rounded text-xs font-mono">{project.branch}</span>
            <span>Last commit: <code className="font-mono text-xs bg-slate-100 px-1 py-0.5 rounded">{project.lastCommit}</code></span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" onClick={() => navigate(`/projects/${projectId}/pulls`)}>
            Create Pull Request
          </Button>
          <Button variant="secondary" onClick={() => navigate(`/projects/${projectId}/tests`)}>
            Run Tests
          </Button>
          <Button
            variant="primary"
            icon={<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" /></svg>}
            onClick={() => setAnalysisOpen(true)}
          >
            Analyze Repository
          </Button>
        </div>
      </div>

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

      {/* Metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-4 mb-6">
        <div className="bg-white border border-slate-200 rounded-lg p-4 flex flex-col items-center justify-center">
          <div className="text-xs text-slate-500 mb-1">Latest run</div>
          <div className="text-base font-bold text-slate-800">{report ? String(report.status) : 'No run yet'}</div>
          <div className="text-xs text-slate-400 mt-0.5">{runId ? runId.slice(0, 8) : '—'}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs text-slate-500 mb-1">Security</div>
          <div className={`text-2xl font-bold ${project.securityFindings === 0 ? 'text-emerald-600' : project.securityFindings <= 2 ? 'text-amber-600' : 'text-red-600'}`}>
            {project.securityFindings}
          </div>
          <div className="text-xs text-slate-400 mt-0.5">findings</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs text-slate-500 mb-1">Test Coverage</div>
          <div className="text-2xl font-bold text-slate-800">{project.coverage}%</div>
          <div className="mt-2 h-1.5 bg-slate-100 rounded-full overflow-hidden">
            <div className="h-full bg-blue-primary rounded-full" style={{ width: `${project.coverage}%` }} />
          </div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs text-slate-500 mb-1">AI Analysis</div>
          <div className="text-base font-bold text-emerald-600 mt-1">Completed</div>
          <div className="text-xs text-slate-400 mt-0.5">{project.lastAnalysis}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-4">
          <div className="text-xs text-slate-500 mb-1">Pipeline</div>
          <div className={`text-base font-bold mt-1 ${project.pipelineStatus === 'success' ? 'text-emerald-600' : project.pipelineStatus === 'failed' ? 'text-red-600' : 'text-amber-600'}`}>
            {project.pipelineStatus === 'success' ? 'Passing' : project.pipelineStatus === 'failed' ? 'Failed' : 'Running'}
          </div>
          <div className="text-xs text-slate-400 mt-0.5">{runId ? runId.slice(0, 8) : 'no run'}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Pipeline */}
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg p-5">
          <h2 className="text-sm font-semibold text-slate-800 mb-4">AI Engineering Pipeline</h2>
          {!hasPipelineData && <p className="text-sm text-slate-500 mb-4">No persisted pipeline steps yet — launch a run from AI Agents.</p>}
          <div className="relative">
            {pipelineStages.map((stage, i) => (
              <div key={i} className="flex items-start gap-3 mb-0">
                <div className="flex flex-col items-center">
                  <PipelineIcon status={stage.status as any} />
                  {i < pipelineStages.length - 1 && (
                    <div className={`w-px h-6 mt-1 ${stage.status === 'success' ? 'bg-emerald-200' : 'bg-slate-200'}`} />
                  )}
                </div>
                <div className={`pb-4 flex-1 ${i < pipelineStages.length - 1 ? '' : 'pb-0'}`}>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium text-slate-800">{stage.label}</span>
                    <span className={`text-xs px-1.5 py-0.5 rounded font-medium ${
                      stage.status === 'success' ? 'bg-emerald-50 text-emerald-700' :
                      stage.status === 'failed' ? 'bg-red-50 text-red-700' :
                      stage.status === 'running' ? 'bg-amber-50 text-amber-700' :
                      'bg-slate-100 text-slate-500'
                    }`}>
                      {stage.status}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Insights */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <div className="flex items-center gap-2 mb-4">
            <div className="w-1.5 h-1.5 rounded-full bg-cyan-accent" />
            <h2 className="text-sm font-semibold text-slate-800">Latest AI Insights</h2>
          </div>
          <div className="space-y-3">
            {insights.length === 0 && <p className="text-xs text-slate-500">No findings in the latest report.</p>}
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
                  <span className="text-slate-300">·</span>
                  <button className="text-xs text-slate-500 hover:text-slate-700">Explain with AI</button>
                </div>
              </div>
            ))}
          </div>
          <button
            onClick={() => navigate(`/projects/${projectId}/agents`)}
            className="mt-4 w-full py-2 text-xs text-center text-cyan-hover bg-cyan-pale border border-blue-light rounded-md hover:bg-blue-light/30 transition-colors font-medium"
          >
            View AI Agent Runs →
          </button>
        </div>
      </div>

      {analysisOpen && (
        <AnalysisModal projectName={project.name} projectId={project.id} onClose={() => setAnalysisOpen(false)} />
      )}
    </div>
  );
}
