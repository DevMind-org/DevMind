import { useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import { useAgentReports } from '../../api/hooks';
import { MetricCard, Tabs, PageHeader, StatusBadge, Button } from '../../components/common';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts';
import { summarizeTests } from './TestRun';

export default function Tests() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [tab, setTab] = useState('all');
  const { reports, loading, error } = useAgentReports(projectId, 'test_generation');
  const runs = reports.map(summarizeTests);
  const latest = runs[0];
  const failed = runs.filter(r => r.status === 'failed');
  const displayRuns = tab === 'failed' ? failed : runs;
  const viewRun = (id: string) => navigate(`/projects/${projectId}/tests/${id}`);
  const pieData = latest?.total ? [
    { name: 'Passed', value: latest.passed, color: '#059669' },
    { name: 'Failed', value: latest.failed, color: '#dc2626' },
  ] : [];

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="Testing"
        subtitle="Latest test results and execution history"
        actions={
          <div className="flex flex-wrap gap-2">
            {!loading && !error && latest && <Button onClick={() => viewRun(latest.id)}>View Last Run</Button>}
            <Button variant="primary" onClick={() => navigate(`/projects/${projectId}/agents?agent=test_generation`)}>
              Generate tests
            </Button>
          </div>
        }
      />

      {loading || error || !latest ? (
        <div className="p-6 bg-white rounded-lg border border-slate-200 text-sm text-slate-600" role={error ? 'alert' : 'status'}>
          {loading ? 'Loading test reports…' : error || 'No test reports yet. Select Test Generation in AI Agents to create one.'}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mb-6">
            <MetricCard label="Tests counted" value={latest.total ?? 'N/A'} />
            <MetricCard label="Passed" value={latest.passed ?? 'N/A'} color="text-emerald-600" />
            <MetricCard label="Failed" value={latest.failed ?? 'N/A'} color="text-red-600" />
            <MetricCard label="Test pass rate" value={latest.passRate} sub="Passed / (passed + failed)" />
            <MetricCard label="Coverage" value={latest.coverage} sub={latest.coverage === 'N/A' ? 'Not measured' : 'Line coverage'} />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-6">
            <div className="bg-white border border-slate-200 rounded-lg p-5">
              <h3 className="text-sm font-semibold text-slate-700 mb-4">Latest test results</h3>
              {pieData.length ? (
                <div className="flex items-center gap-4">
                  <ResponsiveContainer width={120} height={120}>
                    <PieChart>
                      <Pie data={pieData} cx={55} cy={55} innerRadius={35} outerRadius={55} dataKey="value" strokeWidth={0}>
                        {pieData.map(entry => <Cell key={entry.name} fill={entry.color} />)}
                      </Pie>
                      <Tooltip contentStyle={{ fontSize: 11, border: '1px solid #e2e8f0', borderRadius: 6 }} />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="space-y-2">
                    {pieData.map(d => (
                      <div key={d.name} className="flex items-center gap-2 text-sm">
                        <div className="w-2.5 h-2.5 rounded-full" style={{ background: d.color }} />
                        <span className="text-slate-600">{d.name}</span>
                        <span className="font-semibold text-slate-800">{d.value}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : <p className="text-sm text-slate-500">No test counts available for this run.</p>}
            </div>

            <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg p-5">
              <div className="flex items-center gap-2 mb-3">
                <h3 className="text-sm font-semibold text-slate-700">Generated test files</h3>
                {latest.partial && <StatusBadge status="Partial report" />}
                {latest.fixture && <StatusBadge status="Demo data" />}
              </div>
              <p className="text-xs text-slate-500 mb-3">#{latest.id.slice(0, 8)} · {latest.date}</p>
              {latest.files.map(file => (
                <div key={file} className="mb-2 p-3 bg-cyan-pale border border-blue-light rounded-lg font-mono break-all text-xs text-slate-800">{file}</div>
              ))}
              {!latest.files.length && <p className="text-sm text-slate-500">No generated files reported.</p>}
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-lg">
            <Tabs
              tabs={[
                { id: 'all', label: 'Recent runs', count: runs.length },
                { id: 'failed', label: 'Failed tests', count: failed.length },
              ]}
              active={tab}
              onChange={setTab}
            />
            <div className="p-5 space-y-3">
              {!displayRuns.length && <p className="text-sm text-slate-500">No runs with failing tests.</p>}
              {displayRuns.map(run => (
                <div key={run.id} className="flex flex-wrap items-center justify-between gap-3 border border-slate-200 rounded-lg p-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <span className="text-sm font-semibold text-slate-800" title={run.id}>#{run.id.slice(0, 8)}</span>
                      <StatusBadge status={run.status} />
                      {run.partial && <StatusBadge status="Partial report" />}
                      {run.fixture && <StatusBadge status="Demo data" />}
                    </div>
                    <div className="text-xs text-slate-500">{run.date} · Coverage {run.coverage}</div>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-xs">
                    {run.passed != null && <span className="text-emerald-600 font-medium">{run.passed} passed</span>}
                    {run.failed != null && <span className="text-red-600 font-medium">{run.failed} failed</span>}
                    {run.failed != null && run.failed > 0 && (
                      <Button size="sm" onClick={() => navigate(`/projects/${projectId}/agents?agent=debug&source=test_generation&run=${run.id}`)}>
                        Debug with AI
                      </Button>
                    )}
                    <Button size="sm" onClick={() => viewRun(run.id)}>Details</Button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
