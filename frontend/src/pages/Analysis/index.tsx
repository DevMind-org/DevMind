import { useState } from 'react';
import { useNavigate, useParams } from 'react-router';
// Audit wave 2 (step 2): real report data only — no hardcoded metrics/charts.
import { useLastReport } from '../../api/hooks';
import { reportToIssues } from '../../api/adapters';
import DemoBadge from '../../components/DemoBadge';
import { record, stringOr } from '../../api/types';

import { Button, MetricCard, SeverityBadge, Tabs, PageHeader } from '../../components/common';

function sonarMeasure(report: ReturnType<typeof useLastReport>['report'], metric: string): string | null {
  if (!report) return null;
  const quality = record(report.quality_gate);
  const raw = record(quality.raw);
  const measures = record(raw.measures);
  const component = record(measures.component);
  const list = Array.isArray(component.measures) ? component.measures : [];
  for (const item of list) {
    const entry = record(item);
    if (stringOr(entry.metric, '') === metric) {
      const value = entry.value;
      return value == null ? null : String(value);
    }
  }
  return null;
}

export default function Analysis() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [tab, setTab] = useState('overview');
  const [expandedIssue, setExpandedIssue] = useState<string | null>(null);

  const { report, runId, loading, error } = useLastReport(projectId, "code_analysis");
  const projectIssues = report ? reportToIssues(report, projectId ?? '') : [];
  const analysisSummary = report ? stringOr(record(report.analysis).summary, '') : '';
  const semgrep = report ? record(report.semgrep) : {};
  const semgrepAvailable = semgrep.available === true;
  const semgrepCount = Array.isArray(semgrep.findings) ? (semgrep.findings as unknown[]).length : null;
  const highCount = projectIssues.filter(i => i.severity === 'high' || i.severity === 'critical').length;

  const qualityGate = report ? record(record(report.quality_gate).quality_gate) : {};
  const gateStatus = stringOr(qualityGate.status, '');
  const coverage = sonarMeasure(report, 'coverage');
  const duplications = sonarMeasure(report, 'duplicated_lines_density');
  const violations = sonarMeasure(report, 'violations');

  const agents = `/projects/${projectId}/agents`;
  const newAnalysis = <Button onClick={() => navigate(`${agents}?agent=code_analysis`)}>Choose Code Analysis</Button>;
  if (loading) return <p role="status" className="p-6 text-slate-500">Loading analysis…</p>;
  if (!report) {
    return (
      <div className="p-6 max-w-[1200px] mx-auto">
        <PageHeader title="Code Analysis" actions={newAnalysis} />
        <p role={error ? 'alert' : 'status'} className="p-6 bg-white border border-slate-200 rounded-lg text-slate-600">
          {error || 'No matching analysis report. Select Code Analysis and choose a prompt to get started.'}
        </p>
      </div>
    );
  }
  const source = `&source=code_analysis&run=${runId}`;
  const metrics = [
    { label: 'Findings', value: projectIssues.length, sub: 'From this analysis' },
    { label: 'High / Critical', value: highCount, sub: highCount ? 'Needs attention' : 'None reported' },
    { label: 'Quality Gate', value: gateStatus ? gateStatus.toUpperCase() : '—', sub: gateStatus ? 'SonarQube' : 'SonarQube unavailable' },
    { label: 'Coverage', value: coverage != null ? `${coverage}%` : '—', sub: 'SonarQube measure' },
    { label: 'Duplications', value: duplications != null ? `${duplications}%` : '—', sub: 'SonarQube measure' },
    { label: 'Violations', value: violations ?? '—', sub: 'SonarQube measure' },
  ];

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="Code Analysis"
        subtitle={`Run #${runId?.slice(0, 8)} · Choose another agent to reuse this report`}
        badge={<DemoBadge isReal={report.source !== 'fixture'} />}
        actions={
          <div className="flex flex-wrap gap-2">
            {newAnalysis}
            <Button onClick={() => navigate(`${agents}?agent=review${source}`)}>Review this analysis</Button>
            <Button variant="primary" onClick={() => navigate(`${agents}?agent=test_generation${source}`)}>
              Generate tests
            </Button>
          </div>
        }
      />

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
        {metrics.map(m => <MetricCard key={m.label} {...m} />)}
      </div>

      <div className="bg-white border border-slate-200 rounded-lg mb-6">
        <Tabs
          tabs={[
            { id: 'overview', label: 'Overview' },
            { id: 'semgrep', label: 'Semgrep', count: projectIssues.filter(i => i.source === 'Semgrep').length },
            { id: 'ai', label: 'AI analysis', count: projectIssues.filter(i => i.source === 'AI analysis').length },
            { id: 'complexity', label: 'Complexity' },
            { id: 'duplication', label: 'Duplication' },
          ]}
          active={tab}
          onChange={setTab}
        />

        <div className="p-5">
          {tab === 'overview' && (
            <div className="space-y-6">
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-4">
                <h3 className="text-sm font-semibold text-slate-700 mb-1">Analysis summary</h3>
                <p className="text-sm text-slate-600 leading-relaxed">
                  {analysisSummary || 'No summary in this report.'}
                </p>
                <p className="text-xs text-slate-400 mt-2 font-mono">
                  Run {runId ? `${runId.slice(0, 8)}…` : '—'} · Semgrep:{' '}
                  {semgrepAvailable
                    ? `available, ${semgrepCount ?? 0} proven finding(s)`
                    : 'unavailable or not reported'}
                </p>
                {semgrepCount === 0 && semgrepAvailable && (
                  <p className="text-xs text-slate-500 mt-1">
                    Semgrep found nothing on these files — that is a real result, not a missing analysis.
                    Try a GitHub repo or code with a hardcoded secret / `eval()` / `shell=True` to see findings.
                  </p>
                )}
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-700 mb-3">All Issues ({projectIssues.length})</h3>
                <IssueList issues={projectIssues} expanded={expandedIssue} onToggle={setExpandedIssue} />
              </div>
            </div>
          )}

          {(tab === 'semgrep' || tab === 'ai') && (
            <IssueList
              issues={projectIssues.filter(i => i.source === (tab === 'semgrep' ? 'Semgrep' : 'AI analysis'))}
              expanded={expandedIssue}
              onToggle={setExpandedIssue}
            />
          )}

          {tab === 'complexity' && (
            <p className="text-sm text-slate-500 py-4">
              Per-file complexity is not measured by the backend yet. Findings with complexity notes appear in the Overview list when the analysis reports them.
            </p>
          )}

          {tab === 'duplication' && (
            <p className="text-sm text-slate-500 py-4">
              {duplications != null
                ? `Duplicated lines density (SonarQube): ${duplications}%. Per-file duplication pairs are not exposed by the backend yet.`
                : 'Duplication data is not available for this run (SonarQube measures missing).'}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

function IssueList({ issues, expanded, onToggle }: { issues: any[]; expanded: string | null; onToggle: (id: string | null) => void }) {
  if (issues.length === 0) {
    return <p className="text-sm text-slate-500 py-4">No issues in this category for this report.</p>;
  }
  return (
    <div className="space-y-2">
      {issues.map(issue => (
        <div key={issue.id} className="border border-slate-200 rounded-lg overflow-hidden">
          <button
            onClick={() => onToggle(expanded === issue.id ? null : issue.id)}
            className="w-full flex items-start gap-3 p-4 hover:bg-slate-50 transition-colors text-left"
          >
            <SeverityBadge severity={issue.severity} />
            <div className="flex-1 min-w-0">
              <div className="text-sm font-medium text-slate-800">{issue.title}</div>
              <div className="text-xs text-slate-500 mt-0.5 font-mono">
                {issue.file} · Line {issue.line} · {issue.source}
              </div>
            </div>
            <svg
              className={`flex-shrink-0 transition-transform text-slate-400 ${expanded === issue.id ? 'rotate-180' : ''}`}
              width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
            >
              <polyline points="6 9 12 15 18 9" />
            </svg>
          </button>
          {expanded === issue.id && (
            <div className="px-4 pb-4 border-t border-slate-100 bg-slate-50">
              <p className="text-xs text-slate-600 leading-relaxed mt-3 mb-2">{issue.description}</p>
              {issue.aiExplanation && (
                <div className="bg-cyan-pale border border-blue-light rounded p-3 mb-3">
                  <div className="text-xs font-semibold text-blue-primary mb-1">AI Explanation</div>
                  <p className="text-xs text-slate-700 leading-relaxed">{issue.aiExplanation}</p>
                </div>
              )}
              {issue.suggestedFix && (
                <div className="bg-emerald-50 border border-emerald-200 rounded p-3 mb-3">
                  <div className="text-xs font-semibold text-emerald-700 mb-1">Suggested Fix</div>
                  <p className="text-xs text-slate-700 leading-relaxed font-mono">{issue.suggestedFix}</p>
                </div>
              )}
              <div className="flex gap-2 flex-wrap">
                <span className="text-xs text-slate-400 self-center">To diagnose a failure, select a failed run on the Tests page.</span>
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
