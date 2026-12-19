import React, { useState } from 'react';
import { useParams } from 'react-router';
import { mockIssues } from '../../data/mock/issues';
import { useLastReport } from '../../api/hooks';
import { reportToIssues } from '../../api/adapters';
import DemoBadge, { LiveBadge } from '../../components/DemoBadge';

import { PageHeader, SeverityBadge, StatusBadge } from '../../components/common';
import type { Issue } from '../../types';

const categoryFilters = ['All', 'Bugs', 'Security', 'Code Quality', 'Testing', 'AI Findings'];
const severityFilters = ['All', 'Critical', 'High', 'Medium', 'Low'];

export default function Issues() {
  const { projectId } = useParams();
  const [category, setCategory] = useState('All');
  const [severity, setSeverity] = useState('All');
  const [search, setSearch] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);

  const categoryMap: Record<string, string> = {
    Bugs: 'bug', Security: 'security', 'Code Quality': 'code_quality', Testing: 'testing', 'AI Findings': 'ai_finding',
  };

  const { report } = useLastReport(projectId);
  const allIssues = report ? reportToIssues(report, projectId ?? '') : mockIssues.filter(i => i.projectId === projectId || i.projectId === 'proj-1').map(i => ({ ...i, projectId: projectId ?? i.projectId }));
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

  const statusOptions: Issue['status'][] = ['open', 'in_progress', 'resolved', 'ignored'];

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="Issues"
        subtitle="All detected issues from static analysis, security scans, and AI findings"
        badge={<span className="text-xs px-2 py-0.5 bg-slate-100 text-slate-600 rounded-full font-medium">{filtered.length} issues</span>}
      />

      {/* Filters */}
      <div className="space-y-3 mb-5">
        <div className="flex items-center gap-1 flex-wrap">
          {categoryFilters.map(f => <FilterBtn key={f} label={f} active={category === f} onClick={() => setCategory(f)} />)}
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
                <th className="text-left px-4 py-3">Status</th>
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
                    <td className="px-4 py-3 text-xs text-slate-600">{issue.source}</td>
                    <td className="px-4 py-3"><StatusBadge status={issue.status} /></td>
                    <td className="px-4 py-3">
                      <div className="flex gap-1">
                        <button
                          onClick={e => { e.stopPropagation(); }}
                          className="text-xs px-2.5 py-1 bg-blue-primary text-white rounded hover:bg-blue-hover transition-colors"
                        >
                          Fix
                        </button>
                        <button
                          onClick={e => { e.stopPropagation(); }}
                          className="text-xs px-2.5 py-1 border border-slate-200 text-slate-600 rounded hover:bg-slate-50"
                        >
                          AI
                        </button>
                      </div>
                    </td>
                  </tr>
                  {expanded === issue.id && (
                    <tr key={`${issue.id}-detail`}>
                      <td colSpan={6} className="px-4 pb-4 bg-slate-50 border-b border-slate-200">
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
