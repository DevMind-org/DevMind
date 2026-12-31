import React, { useState } from 'react';
import { useNavigate, useParams } from 'react-router';
// (mock issues removed during audit: real findings only)
import { useLastReport } from '../../api/hooks';
import { reportToIssues } from '../../api/adapters';
import DemoBadge from '../../components/DemoBadge';

import { Button, PageHeader, SeverityBadge } from '../../components/common';

const categoryFilters = ['All', 'Bugs', 'Security', 'Code Quality', 'Testing', 'AI Findings', 'Uncategorized'];
const severityFilters = ['All', 'Critical', 'High', 'Medium', 'Low'];

export default function Issues() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [category, setCategory] = useState('All');
  const [severity, setSeverity] = useState('All');
  const [search, setSearch] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);

  const categoryMap: Record<string, string> = {
    Bugs: 'bug', Security: 'security', 'Code Quality': 'code_quality', Testing: 'testing', 'AI Findings': 'ai_finding', Uncategorized: 'uncategorized',
  };

  const { report, runId, loading, error } = useLastReport(projectId, "code_analysis");
  const allIssues = report ? reportToIssues(report, projectId ?? '') : [];
  const filtered = allIssues.filter(i => {
    if (category !== 'All' && i.category !== categoryMap[category]) return false;
    if (severity !== 'All' && i.severity !== severity.toLowerCase()) return false;
    if (search && !i.title.toLowerCase().includes(search.toLowerCase()) && !i.file.toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  const FilterBtn = ({ label, active, onClick }: { label: string; active: boolean; onClick: () => void }) => (
    <button
      onClick={onClick}
      className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors ${active ? 'bg-navy text-white' : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'}`}
    >
      {label}
    </button>
  );

  const agents = `/projects/${projectId}/agents`;
  if (loading) return <p role="status" className="p-6 text-slate-500">Loading issues…</p>;
  if (!report) {
    return (
      <div className="p-6 max-w-[1200px] mx-auto">
        <PageHeader title="Issues" actions={<Button onClick={() => navigate(`${agents}?agent=code_analysis`)}>Choose Code Analysis</Button>} />
        <p role={error ? 'alert' : 'status'} className="text-sm text-slate-500">{error || 'No matching analysis report.'}</p>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="Issues"
        subtitle={`Findings from analysis #${runId?.slice(0, 8)} · ${filtered.length} shown`}
        badge={<DemoBadge isReal={report.source !== 'fixture'} />}
        actions={
          <Button variant="primary" onClick={() => navigate(`${agents}?agent=review&source=code_analysis&run=${runId}`)}>
            Review this analysis
          </Button>
        }
      />

      {/* Filters */}
      <div className="space-y-3 mb-5">
        <div className="flex items-center gap-1 flex-wrap">
          {categoryFilters.filter(f => f === "All" || f === category || allIssues.some(i => i.category === categoryMap[f])).map(f => <FilterBtn key={f} label={f} active={category === f} onClick={() => setCategory(f)} />)}
        </div>
        <div className="flex items-center gap-3 flex-wrap">
          <div className="flex items-center gap-1">
            {severityFilters.map(f => <FilterBtn key={f} label={f} active={severity === f} onClick={() => setSeverity(f)} />)}
          </div>
          <div className="relative">
            <svg className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
              <path d="M21 21l-6-6m2-5a7 7 0 1 1-14 0 7 7 0 0 1 14 0z" />
            </svg>
            <input
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Search issues..."
              className="pl-8 pr-3 py-1.5 border border-slate-200 rounded-md text-xs focus:outline-none focus:ring-2 focus:ring-blue-primary w-48"
            />
          </div>
        </div>
      </div>

      {/* Issues table */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200">
              <tr className="text-xs text-slate-500 font-medium">
                <th className="text-left px-4 py-3">Issue</th>
                <th className="text-left px-4 py-3">File</th>
                <th className="text-left px-4 py-3">Severity</th>
                <th className="text-left px-4 py-3">Source</th>
                <th className="text-left px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map(issue => (
                <React.Fragment key={issue.id}>
                  <tr
                    className="hover:bg-slate-50 transition-colors cursor-pointer"
                    onClick={() => setExpanded(expanded === issue.id ? null : issue.id)}
                  >
                    <td className="px-4 py-3">
                      <div className="text-sm font-medium text-slate-800">{issue.title}</div>
                      <div className="text-xs text-slate-400 mt-0.5">{issue.category.replace('_', ' ')}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="text-xs font-mono text-slate-600">{issue.file}</div>
                      <div className="text-xs text-slate-400">Line {issue.line}</div>
                    </td>
                    <td className="px-4 py-3"><SeverityBadge severity={issue.severity} /></td>
                    <td className="px-4 py-3 text-xs text-slate-600">{issue.source}{issue.ruleId && <div className="text-xs text-slate-500 break-all">{issue.ruleId}</div>}</td>
                    <td className="px-4 py-3">
                      <Button
                        size="sm"
                        aria-expanded={expanded === issue.id}
                        onClick={e => {
                          e.stopPropagation();
                          setExpanded(expanded === issue.id ? null : issue.id);
                        }}
                      >
                        {expanded === issue.id ? 'Hide details' : 'Details'}
                      </Button>
                    </td>
                  </tr>
                  {expanded === issue.id && (
                    <tr key={`${issue.id}-detail`}>
                      <td colSpan={5} className="px-4 pb-4 bg-slate-50 border-b border-slate-200">
                        <div className="pt-3 space-y-3">
                          <p className="text-xs text-slate-600 leading-relaxed">{issue.description}</p>
                          {issue.aiExplanation && (
                            <div className="bg-cyan-pale border border-blue-light rounded p-3">
                              <div className="text-xs font-semibold text-blue-primary mb-1">AI Explanation</div>
                              <p className="text-xs text-slate-700 leading-relaxed">{issue.aiExplanation}</p>
                            </div>
                          )}
                          {issue.suggestedFix && (
                            <div className="bg-emerald-50 border border-emerald-200 rounded p-3">
                              <div className="text-xs font-semibold text-emerald-700 mb-1">Suggested Fix</div>
                              <p className="text-xs text-slate-700 leading-relaxed">{issue.suggestedFix}</p>
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>
        {filtered.length === 0 && (
          <div className="text-center py-12 text-slate-500 text-sm">No issues match the current filters.</div>
        )}
      </div>
    </div>
  );
}
