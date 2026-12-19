import { useState } from 'react';
import { useParams } from 'react-router';
import { mockIssues } from '../../data/mock/issues';
import { useLastReport } from '../../api/hooks';
import { reportToIssues } from '../../api/adapters';
import DemoBadge, { LiveBadge } from '../../components/DemoBadge';

import { MetricCard, SeverityBadge, Tabs, PageHeader } from '../../components/common';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

const complexityData = [
  { file: 'PaymentSvc', complexity: 24 },
  { file: 'OrderCtrl', complexity: 18 },
  { file: 'UserSvc', complexity: 14 },
  { file: 'AuthSvc', complexity: 11 },
  { file: 'ProductSvc', complexity: 8 },
  { file: 'InvSvc', complexity: 6 },
];

export default function Analysis() {
  const { projectId } = useParams();
  const [tab, setTab] = useState('overview');
  const [expandedIssue, setExpandedIssue] = useState<string | null>(null);

  const { report } = useLastReport(projectId);
  const projectIssues = report
    ? reportToIssues(report, projectId ?? '')
    : mockIssues.filter(i => i.projectId === projectId || i.projectId === 'proj-1').map(i => ({ ...i, projectId: projectId ?? i.projectId }));
  const codeIssues = projectIssues.filter(i => i.category === 'code_quality' || i.category === 'bug');

  const metrics = [
    { label: 'Quality Score', value: 84, sub: 'Grade B+' },
    { label: 'Bugs', value: 3, sub: '1 high severity' },
    { label: 'Code Smells', value: 14, sub: 'Medium density' },
    { label: 'Duplications', value: '5.2%', sub: '3,840 lines' },
    { label: 'Complexity', value: 'Medium', sub: 'Avg: 12.4' },
    { label: 'Maintainability', value: 'B', sub: 'SonarQube grade' },
  ];

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader title="Code Analysis" subtitle="Static analysis, AI findings, and quality metrics" />
      <div className="mb-3"><LiveBadge isReal={!!report} /><DemoBadge isReal={!!report} /></div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
        {metrics.map(m => <MetricCard key={m.label} {...m} />)}
      </div>

      <div className="bg-white border border-slate-200 rounded-lg mb-6">
        <Tabs
          tabs={[
            { id: 'overview', label: 'Overview' },
            { id: 'bugs', label: 'Bugs', count: projectIssues.filter(i => i.category === 'bug').length },
            { id: 'smells', label: 'Code Smells', count: projectIssues.filter(i => i.category === 'code_quality').length },
            { id: 'complexity', label: 'Complexity' },
            { id: 'duplication', label: 'Duplication' },
          ]}
          active={tab}
          onChange={setTab}
        />

        <div className="p-5">
          {tab === 'overview' && (
            <div className="space-y-6">
              <div>
                <h3 className="text-sm font-semibold text-slate-700 mb-3">Complexity by File</h3>
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={complexityData} barSize={24}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="file" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ fontSize: 12, border: '1px solid #e2e8f0', borderRadius: 6 }} />
                    <Bar dataKey="complexity" fill="#0077B6" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-slate-700 mb-3">All Issues ({codeIssues.length})</h3>
                <IssueList issues={codeIssues} expanded={expandedIssue} onToggle={setExpandedIssue} />
              </div>
            </div>
          )}

          {(tab === 'bugs' || tab === 'smells') && (
            <IssueList
              issues={projectIssues.filter(i => i.category === (tab === 'bugs' ? 'bug' : 'code_quality'))}
              expanded={expandedIssue}
              onToggle={setExpandedIssue}
            />
          )}

          {tab === 'complexity' && (
            <div>
              <p className="text-sm text-slate-600 mb-4">Methods with cyclomatic complexity above threshold (10).</p>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={complexityData} barSize={32} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <YAxis dataKey="file" type="category" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} width={70} />
                  <Tooltip contentStyle={{ fontSize: 12, border: '1px solid #e2e8f0', borderRadius: 6 }} />
                  <Bar dataKey="complexity" fill="#00B4D8" radius={[0, 3, 3, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {tab === 'duplication' && (
            <div className="text-sm text-slate-600">
              <p className="mb-4">5.2% code duplication across 7 file pairs. Duplicated blocks detected:</p>
              {[
                { files: ['PaymentController.java (L42-L67)', 'OrderController.java (L38-L63)'], lines: 25, similarity: '96%' },
                { files: ['UserService.java (L91-L112)', 'AuthService.java (L74-L95)'], lines: 21, similarity: '88%' },
                { files: ['PaymentService.java (L120-L138)', 'RefundService.java (L44-L62)'], lines: 18, similarity: '91%' },
              ].map((d, i) => (
                <div key={i} className="bg-slate-50 border border-slate-200 rounded-lg p-3 mb-2">
                  <div className="flex items-center gap-2 mb-1.5">
                    <span className="text-xs font-mono text-slate-700">{d.files[0]}</span>
                    <span className="text-slate-400">↔</span>
                    <span className="text-xs font-mono text-slate-700">{d.files[1]}</span>
                  </div>
                  <div className="flex gap-3 text-xs text-slate-500">
                    <span>{d.lines} duplicated lines</span>
                    <span>·</span>
                    <span>Similarity: {d.similarity}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function IssueList({ issues, expanded, onToggle }: { issues: any[]; expanded: string | null; onToggle: (id: string | null) => void }) {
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
              <div className="flex gap-2">
                <button className="text-xs px-3 py-1.5 bg-blue-primary text-white rounded-md hover:bg-blue-hover">Generate Fix</button>
                <button className="text-xs px-3 py-1.5 border border-slate-200 text-slate-600 rounded-md hover:bg-slate-100">View Code</button>
                <button className="text-xs px-3 py-1.5 border border-slate-200 text-slate-600 rounded-md hover:bg-slate-100">Explain with AI</button>
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
