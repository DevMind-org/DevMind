import { useState } from 'react';
import { useParams } from 'react-router';
// Audit wave 2 (step 3): counts computed from the real report; no fake score/categories.
import { useLastReport } from '../../api/hooks';
import { reportToIssues } from '../../api/adapters';
import DemoBadge, { LiveBadge } from '../../components/DemoBadge';

import { PageHeader, SeverityBadge } from '../../components/common';

export default function Security() {
  const { projectId } = useParams();
  const [expanded, setExpanded] = useState<string | null>(null);
  const { report } = useLastReport(projectId, "code_analysis");
  const allIssues = report ? reportToIssues(report, projectId ?? '') : [];
  const secIssues = allIssues.filter((i) => i.severity === 'high' || i.severity === 'critical');

  const count = (severity: string) => allIssues.filter((i) => i.severity === severity).length;
  const summary = [
    { label: 'Critical', count: count('critical'), color: 'text-slate-400' },
    { label: 'High', count: count('high'), color: 'text-red-600' },
    { label: 'Medium', count: count('medium'), color: 'text-amber-600' },
    { label: 'Low', count: count('low'), color: 'text-slate-600' },
  ];

  const categories = [
    { name: 'AI findings (latest report)', count: allIssues.length },
    { name: 'High / critical', count: secIssues.length },
  ];

  const controls = [
    { name: 'Prompt Injection Protection', enabled: true },
    { name: 'MCP Tool Restrictions', enabled: true },
    { name: 'Secret Filtering', enabled: true },
    { name: 'Sandbox Isolation', enabled: true },
    { name: 'Human Approval Required', enabled: true },
    { name: 'Dependency Auto-Update', enabled: false },
  ];

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader title="Security" subtitle="Findings from the latest backend report (AI analysis + SonarQube when available)" />
      <div className="mb-3"><LiveBadge isReal={!!report} /><DemoBadge isReal={!!report} /></div>

      {!report && (
        <p className="text-sm text-slate-500 bg-white border border-slate-200 rounded-lg p-5 mb-6">
          No completed run yet for this project — severity counts will appear here after the first pipeline run.
        </p>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Severity summary (latest report)</h3>
          <div className="space-y-2">
            {summary.map((s) => (
              <div key={s.label} className="flex items-center gap-3">
                <span className={`text-2xl font-bold ${s.color}`}>{report ? s.count : '—'}</span>
                <span className="text-sm text-slate-500">{s.label}</span>
              </div>
            ))}
          </div>
          <p className="text-xs text-slate-400 mt-4">No numeric security score is computed by the backend yet.</p>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-3">Categories</h3>
          <div className="space-y-2">
            {categories.map((c) => (
              <div key={c.name} className="flex items-center justify-between text-sm">
                <span className="text-slate-600">{c.name}</span>
                {report ? (
                  c.count > 0 ? (
                    <span className="text-xs font-medium text-red-600 bg-red-50 px-2 py-0.5 rounded">{c.count} issue{c.count > 1 ? 's' : ''}</span>
                  ) : (
                    <span className="text-xs font-medium text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded">Clean</span>
                  )
                ) : (
                  <span className="text-xs font-medium text-slate-400 bg-slate-100 px-2 py-0.5 rounded">—</span>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-3">Security Controls (platform)</h3>
          <div className="space-y-2.5">
            {controls.map((c) => (
              <div key={c.name} className="flex items-center justify-between">
                <span className="text-xs text-slate-600">{c.name}</span>
                <div className={`flex items-center gap-1.5 text-xs font-medium ${c.enabled ? 'text-emerald-700' : 'text-slate-400'}`}>
                  <div className={`w-1.5 h-1.5 rounded-full ${c.enabled ? 'bg-emerald-500' : 'bg-slate-300'}`} />
                  {c.enabled ? 'Enabled' : 'Disabled'}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-lg p-5">
        <h3 className="text-base font-semibold text-slate-800 mb-4">Security Findings ({secIssues.length})</h3>
        {secIssues.length === 0 ? (
          <p className="text-sm text-slate-500">
            {report ? 'No high/critical findings in the latest report.' : 'No report yet — launch a pipeline run first.'}
          </p>
        ) : (
          <div className="space-y-3">
            {secIssues.map((issue) => (
              <div key={issue.id} className="border border-slate-200 rounded-lg overflow-hidden">
                <button
                  onClick={() => setExpanded(expanded === issue.id ? null : issue.id)}
                  className="w-full flex items-start gap-3 p-4 hover:bg-slate-50 text-left transition-colors"
                >
                  <SeverityBadge severity={issue.severity} />
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-semibold text-slate-800">{issue.title}</div>
                    <div className="text-xs text-slate-500 mt-0.5">
                      <span className="font-mono">{issue.file}</span> · Line {issue.line} · Detected by {issue.source}
                    </div>
                  </div>
                  <svg className={`flex-shrink-0 text-slate-400 transition-transform ${expanded === issue.id ? 'rotate-180' : ''}`} width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <polyline points="6 9 12 15 18 9" />
                  </svg>
                </button>
                {expanded === issue.id && (
                  <div className="px-4 pb-4 pt-0 bg-slate-50 border-t border-slate-100">
                    <div className="mt-3 space-y-3">
                      <div>
                        <div className="text-xs font-semibold text-slate-600 mb-1">Description</div>
                        <p className="text-xs text-slate-600 leading-relaxed">{issue.description}</p>
                      </div>
                      {issue.aiExplanation && (
                        <div className="bg-cyan-pale border border-blue-light rounded p-3">
                          <div className="text-xs font-semibold text-blue-primary mb-1">🤖 AI Explanation</div>
                          <p className="text-xs text-slate-700 leading-relaxed">{issue.aiExplanation}</p>
                        </div>
                      )}
                      {issue.suggestedFix && (
                        <div className="bg-emerald-50 border border-emerald-200 rounded p-3">
                          <div className="text-xs font-semibold text-emerald-700 mb-1">Recommended Remediation</div>
                          <p className="text-xs text-slate-700 leading-relaxed">{issue.suggestedFix}</p>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
