import { useState } from 'react';
import { useParams, useNavigate } from 'react-router';
// (mock test runs removed during audit: report-to-tests only)
import { useLastReport } from '../../api/hooks';
import { reportPassRate, reportToTestRuns } from '../../api/adapters';
import { record, numberOr } from '../../api/types';
import DemoBadge, { LiveBadge } from '../../components/DemoBadge';
import { MetricCard, Tabs, PageHeader, StatusBadge, Button } from '../../components/common';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts';

export default function Tests() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [tab, setTab] = useState('all');

  const { report } = useLastReport(projectId);
  const passRate = reportPassRate(report);
  const realCoverage = report ? record(report.tests).coverage_percent : null;
  const coverageLabel = typeof realCoverage === 'number' ? `${realCoverage}%` : 'N/A';
  const allRuns = report ? reportToTestRuns(report, projectId ?? '') : [];
  const aiRuns = allRuns.filter(r => r.aiGenerated);
  const latestRun = allRuns[0] ?? { passed: 0, failed: 0, skipped: 0, totalTests: 0, coverage: 0, name: '', status: 'pending', duration: '', environment: '', command: '', timestamp: '', aiGenerated: false, logs: [], failedTests: [] };

  const pieData = [
    { name: 'Passed', value: latestRun.passed, color: '#059669' },
    { name: 'Failed', value: latestRun.failed, color: '#dc2626' },
  ];

  const displayRuns = tab === 'ai' ? aiRuns : allRuns;

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="Testing"
        subtitle="Test execution, AI-generated tests, and coverage analysis"
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => navigate(`/projects/${projectId}/tests/run-383`)}>
              View Last Run
            </Button>
            <Button variant="primary">Generate AI Tests</Button>
          </div>
        }
      />

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mb-6">
        <MetricCard label="Total Tests" value={latestRun.totalTests} />
        <MetricCard label="Passed" value={latestRun.passed} color="text-emerald-600" />
        <MetricCard label="Failed" value={latestRun.failed} color="text-red-600" />
        <MetricCard label="Skipped" value={latestRun.skipped} />
        <MetricCard label="Test pass rate" value={passRate != null ? `${passRate}%` : 'N/A'} sub={passRate != null ? 'passed / (passed + failed)' : 'No tests counted yet'} />
        <MetricCard label="Coverage" value={coverageLabel} sub={coverageLabel === 'N/A' ? 'Not measured' : 'coverage.py'} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
        {/* Coverage chart */}
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Test Results</h3>
          <div className="flex items-center gap-4">
            <ResponsiveContainer width={120} height={120}>
              <PieChart>
                <Pie data={pieData} cx={55} cy={55} innerRadius={35} outerRadius={55} dataKey="value" strokeWidth={0}>
                  {pieData.map((entry, i) => <Cell key={i} fill={entry.color} />)}
                </Pie>
                <Tooltip contentStyle={{ fontSize: 11, border: '1px solid #e2e8f0', borderRadius: 6 }} />
              </PieChart>
            </ResponsiveContainer>
            <div className="space-y-2">
              {pieData.map(d => (
                <div key={d.name} className="flex items-center gap-2 text-sm">
                  <div className="w-2.5 h-2.5 rounded-full" style={{ background: d.color }} />
                  <span className="text-slate-600">{d.name}:</span>
                  <span className="font-semibold text-slate-800">{d.value}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="mt-4">
            <div className="flex justify-between text-xs text-slate-500 mb-1">
              <span>Pass rate</span>
              <span className="font-medium">{passRate != null ? `${passRate}%` : 'N/A'}</span>
            </div>
            <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
              <div className="h-full rounded-full bg-blue-primary" style={{ width: `${passRate ?? 0}%` }} />
            </div>
            <p className="text-[11px] text-slate-400 mt-1">
              Coverage: {coverageLabel} {coverageLabel === 'N/A' ? '(not measured — pass rate is not coverage)' : ''}
            </p>
          </div>
        </div>

        {/* AI Tests summary */}
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg p-5">
          <div className="flex items-center gap-2 mb-4">
            <div className="w-1.5 h-1.5 rounded-full bg-cyan-accent" />
            <h3 className="text-sm font-semibold text-slate-700">AI-Generated Tests</h3>
          </div>
          <div className="space-y-3">
            {aiRuns.map(run => (
              <div key={run.id} className="flex items-center gap-3 p-3 bg-cyan-pale border border-blue-light rounded-lg">
                <div className="flex-1 min-w-0">
                  <div className="text-sm font-medium text-slate-800">{run.name}</div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    Generated by: Test Generation Agent · {run.totalTests} tests · Coverage +{run.coverageImprovement}%
                  </div>
                </div>
                <StatusBadge status={run.status} />
                <div className="flex gap-1.5">
                  <button
                    onClick={() => navigate(`/projects/${projectId}/tests/${run.id}`)}
                    className="text-xs px-2.5 py-1.5 text-blue-primary border border-blue-primary/30 rounded-md hover:bg-blue-50 transition-colors"
                  >
                    View
                  </button>
                  <button className="text-xs px-2.5 py-1.5 border border-slate-200 text-slate-600 rounded-md hover:bg-slate-50">
                    Run Again
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* All runs */}
      <div className="bg-white border border-slate-200 rounded-lg">
        <div className="border-b border-slate-200">
          <Tabs
            tabs={[
              { id: 'all', label: 'All Tests', count: allRuns.length },
              { id: 'failed', label: 'Failed', count: allRuns.filter(r => r.status === 'failed').length },
              { id: 'ai', label: 'AI Generated', count: aiRuns.length },
            ]}
            active={tab}
            onChange={setTab}
          />
        </div>
        <div className="p-5 space-y-3">
          {(tab === 'failed' ? allRuns.filter(r => r.status === 'failed') : displayRuns).map(run => (
            <div key={run.id} className="border border-slate-200 rounded-lg p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-sm font-semibold text-slate-800">#{run.id}</span>
                    <span className="text-sm text-slate-700">{run.name}</span>
                    <StatusBadge status={run.status} />
                    {run.aiGenerated && (
                      <span className="text-xs px-1.5 py-0.5 bg-cyan-accent/10 text-cyan-hover rounded font-medium">AI</span>
                    )}
                  </div>
                  <div className="text-xs text-slate-500">
                    {run.environment} · <code className="font-mono bg-slate-100 px-1">{run.command}</code> · {run.duration}
                  </div>
                </div>
                <div className="flex items-center gap-3 flex-shrink-0 text-xs">
                  <span className="text-emerald-600 font-medium">{run.passed} passed</span>
                  {run.failed > 0 && <span className="text-red-600 font-medium">{run.failed} failed</span>}
                  <button
                    onClick={() => navigate(`/projects/${projectId}/tests/${run.id}`)}
                    className="px-3 py-1.5 border border-slate-200 text-slate-600 rounded-md hover:bg-slate-50"
                  >
                    Details
                  </button>
                </div>
              </div>
              {run.failedTests.length > 0 && (
                <div className="mt-3 space-y-2">
                  {run.failedTests.map((ft, i) => (
                    <div key={i} className="bg-red-50 border border-red-200 rounded p-3">
                      <div className="flex items-center justify-between gap-2">
                        <div>
                          <span className="text-xs font-semibold text-red-700 font-mono">{ft.name}()</span>
                          <span className="text-xs text-slate-500 ml-2">{ft.file}</span>
                        </div>
                        <button
                          className="text-xs px-2.5 py-1 bg-blue-primary text-white rounded-md hover:bg-blue-hover flex-shrink-0"
                          onClick={() => navigate(`/projects/${projectId}/agents/run-9281`)}
                        >
                          Debug with AI
                        </button>
                      </div>
                      <div className="text-xs text-red-600 mt-1.5 font-mono leading-relaxed">{ft.error}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
