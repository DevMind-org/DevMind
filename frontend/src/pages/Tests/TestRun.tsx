import { useParams, useNavigate } from 'react-router';
import { useAgentReports } from '../../api/hooks';
import type { FinalReport } from '../../api/client';
import { reportPassRate } from '../../api/adapters';
import { record, stringList, stringOr } from '../../api/types';
import { PageHeader, StatusBadge, Button } from '../../components/common';

export function summarizeTests(report: FinalReport) {
  const tests = record(report.tests);
  const passed = typeof tests.passed === 'number' ? tests.passed : null;
  const failed = typeof tests.failed === 'number' ? tests.failed : null;
  const total = passed != null && failed != null ? passed + failed : null;
  const rate = reportPassRate(report);

  return {
    id: report.run_id,
    date: report.generated_at ? new Date(report.generated_at).toLocaleString() : 'Date unavailable',
    passed, failed, total,
    status: failed ? 'failed' : total ? 'passed' : 'No tests counted',
    passRate: rate == null ? 'N/A' : `${rate}%`,
    coverage: typeof tests.coverage_percent === 'number' ? `${tests.coverage_percent}%` : 'N/A',
    files: stringList(tests.generated_test_files),
    failures: stringList(tests.failing_test_names),
    fixture: report.source === 'fixture',
    partial: report.status === 'partial',
  };
}

export default function TestRun() {
  const { projectId, testRunId } = useParams();
  const navigate = useNavigate();
  const { reports, loading, error } = useAgentReports(projectId, 'test_generation', testRunId);
  const report = reports.find(r => r.run_id === testRunId && r.project_id === projectId);
  const back = <Button onClick={() => navigate(`/projects/${projectId}/tests`)}>All test runs</Button>;

  if (loading) return <p role="status" className="p-6 text-slate-500">Loading test results…</p>;
  if (error || !report) {
    return (
      <div className="p-6 space-y-4">
        <p role="alert" className="text-slate-600">{error || 'Test run not found in this project.'}</p>
        {back}
      </div>
    );
  }

  const run = summarizeTests(report);
  const tests = record(report.tests);
  const logs = [stringOr(tests.stdout, ''), stringOr(tests.stderr, '')].filter(Boolean).join('\n');
  const errors = (report.errors ?? []).map(e => stringOr(e.message, '')).filter(Boolean);

  return (
    <div className="p-6 max-w-[1100px] mx-auto">
      <PageHeader
        title={`Test run #${run.id.slice(0, 8)}`}
        badge={<StatusBadge status={run.status} size="md" />}
        subtitle={`${run.date}${run.fixture ? ' · Demo data (sample project)' : ''}`}
        actions={
          <div className="flex flex-wrap gap-2">
            {back}
            <Button variant="primary" onClick={() => navigate(`/projects/${projectId}/agents?agent=test_generation`)}>
              Generate tests again
            </Button>
            <Button onClick={() => navigate(`/projects/${projectId}/agents/${run.id}`)}>View agent run</Button>
          </div>
        }
      />

      {(run.partial || errors.length > 0) && (
        <div className="mb-5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <h3 className="font-semibold">{run.partial ? 'Partial report' : 'Run warnings'}</h3>
          {errors.map((message, i) => <p className="break-words mt-1" key={i}>{message}</p>)}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-4 min-w-0">
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="flex items-center gap-2 px-4 py-3 border-b border-slate-100 bg-slate-50">
              <div className="w-3 h-3 rounded-full bg-red-400" />
              <div className="w-3 h-3 rounded-full bg-amber-400" />
              <div className="w-3 h-3 rounded-full bg-emerald-400" />
              <span className="ml-2 text-xs text-slate-500 font-mono">Terminal Output</span>
            </div>
            <pre className="terminal p-4 text-xs max-h-96 overflow-auto whitespace-pre-wrap break-words">
              {logs || 'No terminal output was captured.'}
            </pre>
          </div>
          {((run.failed ?? 0) > 0 || run.failures.length > 0) && (
            <div className="bg-white border border-slate-200 rounded-lg p-5">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-semibold text-red-700">Failed tests</h3>
                <Button size="sm" onClick={() => navigate(`/projects/${projectId}/agents?agent=debug&source=test_generation&run=${run.id}`)}>
                  Debug with AI
                </Button>
              </div>
              {run.failures.map((name, i) => (
                <p key={i} className="bg-red-50 border border-red-200 text-red-800 rounded-lg p-3 mb-2 text-xs font-mono break-all">{name}</p>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <h3 className="text-sm font-semibold text-slate-700 mb-3">Results</h3>
            <div className="space-y-2 text-sm">
              {[
                { label: 'Tests counted', value: run.total, color: 'text-slate-800' },
                { label: 'Passed', value: run.passed, color: 'text-emerald-600' },
                { label: 'Failed', value: run.failed, color: 'text-red-600' },
                { label: 'Pass rate', value: run.passRate, color: 'text-slate-800' },
                { label: 'Coverage', value: run.coverage, color: 'text-blue-primary' },
              ].map(r => (
                <div key={r.label} className="flex justify-between">
                  <span className="text-slate-500">{r.label}</span>
                  <span className={`font-semibold ${r.color}`}>{r.value ?? 'N/A'}</span>
                </div>
              ))}
            </div>
          </div>
          <div className="bg-navy rounded-lg p-4">
            <h3 className="text-sm font-semibold text-white mb-3">Generated test files</h3>
            {run.files.map(file => <p key={file} className="font-mono break-all text-cyan-accent text-xs mb-2">{file}</p>)}
            {!run.files.length && <p className="text-xs text-slate-300">No generated files reported.</p>}
          </div>
        </div>
      </div>
    </div>
  );
}
