import { useParams, useNavigate } from 'react-router';
import { mockTestRuns } from '../../data/mock/tests';
import { useLastReport } from '../../api/hooks';
import { reportToTestRuns, isRealProjectId } from '../../api/adapters';
import { PageHeader, StatusBadge, Button } from '../../components/common';

export default function TestRun() {
  const { projectId, testRunId } = useParams();
  const navigate = useNavigate();
  const { report } = useLastReport(projectId);
  const hybridRuns = report ? reportToTestRuns(report, projectId ?? '') : mockTestRuns.filter(r => r.projectId === projectId || r.projectId === 'proj-1').map(r => ({ ...r, projectId: projectId ?? r.projectId }));
  const run = hybridRuns.find(r => r.id === testRunId) ?? hybridRuns[0];

  if (!run) return <div className="p-6 text-slate-500">Test run not found</div>;

  return (
    <div className="p-6 max-w-[1100px] mx-auto">
      <PageHeader
        title={`Test Run #${run.id}`}
        badge={<StatusBadge status={run.status} size="md" />}
        subtitle={run.name}
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => navigate(`/projects/${projectId}/agents/${isRealProjectId(testRunId) ? testRunId : 'run-9281'}`)}>
              Debug with AI
            </Button>
            <Button variant="primary">Run Again</Button>
          </div>
        }
      />

      {/* Meta */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
        {[
          { label: 'Environment', value: run.environment },
          { label: 'Command', value: run.command, mono: true },
          { label: 'Duration', value: run.duration },
          { label: 'CPU', value: '0.5 vCPU' },
        ].map(m => (
          <div key={m.label} className="bg-white border border-slate-200 rounded-lg p-3">
            <div className="text-xs text-slate-500 mb-1">{m.label}</div>
            <div className={`text-sm font-semibold text-slate-800 ${m.mono ? 'font-mono' : ''}`}>{m.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Logs */}
        <div className="lg:col-span-2 space-y-4">
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="flex items-center gap-2 px-4 py-3 border-b border-slate-100 bg-slate-50">
              <div className="w-3 h-3 rounded-full bg-red-400" />
              <div className="w-3 h-3 rounded-full bg-amber-400" />
              <div className="w-3 h-3 rounded-full bg-emerald-400" />
              <span className="ml-2 text-xs text-slate-500 font-mono">Terminal Output</span>
            </div>
            <div className="terminal p-4 text-xs max-h-72 overflow-y-auto">
              {run.logs.map((log, i) => (
                <div key={i} className={`leading-relaxed ${
                  log.includes('[ERROR]') ? 'text-red-400' :
                  log.includes('[INFO]') ? 'text-[#e6edf3]' :
                  'text-[#8b949e]'
                }`}>
                  {log}
                </div>
              ))}
            </div>
          </div>

          {/* Failed tests */}
          {run.failedTests.length > 0 && (
            <div className="bg-white border border-slate-200 rounded-lg p-5">
              <h3 className="text-sm font-semibold text-red-700 mb-3">Failed Tests ({run.failedTests.length})</h3>
              <div className="space-y-3">
                {run.failedTests.map((ft, i) => (
                  <div key={i} className="bg-red-50 border border-red-200 rounded-lg p-4">
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <div>
                        <span className="text-sm font-semibold text-red-800 font-mono">{ft.name}()</span>
                        <span className="text-xs text-slate-500 ml-2">{ft.file}</span>
                      </div>
                      <button
                        className="text-xs px-3 py-1.5 bg-blue-primary text-white rounded-md hover:bg-blue-hover flex-shrink-0"
                        onClick={() => navigate(`/projects/${projectId}/agents/run-9281`)}
                      >
                        Debug with AI
                      </button>
                    </div>
                    <div className="text-xs text-red-600 font-mono leading-relaxed">{ft.error}</div>
                    {ft.stack && (
                      <details className="mt-2">
                        <summary className="text-xs text-slate-500 cursor-pointer hover:text-slate-700">Stack trace</summary>
                        <pre className="text-xs text-slate-500 font-mono mt-2 leading-relaxed whitespace-pre-wrap">{ft.stack}</pre>
                      </details>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right panel */}
        <div className="space-y-4">
          {/* Results */}
          <div className="bg-white border border-slate-200 rounded-lg p-4">
            <h3 className="text-sm font-semibold text-slate-700 mb-3">Results</h3>
            <div className="space-y-2 text-sm">
              {[
                { label: 'Total', value: run.totalTests, color: 'text-slate-800' },
                { label: 'Passed', value: run.passed, color: 'text-emerald-600' },
                { label: 'Failed', value: run.failed, color: 'text-red-600' },
                { label: 'Skipped', value: run.skipped, color: 'text-slate-500' },
                { label: 'Coverage', value: `${run.coverage}%`, color: 'text-blue-primary' },
              ].map(r => (
                <div key={r.label} className="flex justify-between">
                  <span className="text-slate-500">{r.label}</span>
                  <span className={`font-semibold ${r.color}`}>{r.value}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Sandbox info */}
          <div className="bg-navy rounded-lg p-4">
            <h3 className="text-sm font-semibold text-white mb-3">Sandbox Details</h3>
            <div className="space-y-2 text-xs">
              {[
                { label: 'Container', value: `sandbox-job-${run.id}` },
                { label: 'Network', value: 'Restricted' },
                { label: 'Filesystem', value: 'Isolated' },
                { label: 'CPU Limit', value: '0.5 vCPU' },
                { label: 'Memory Limit', value: '512 MB' },
                { label: 'Timeout', value: '60 seconds' },
              ].map(d => (
                <div key={d.label} className="flex justify-between">
                  <span className="text-sidebar-muted">{d.label}</span>
                  <span className="text-white font-mono">{d.value}</span>
                </div>
              ))}
            </div>
            <div className="mt-3 pt-3 border-t border-white/10 flex items-center gap-2 text-xs text-cyan-accent">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              AI-generated code executed in isolated environment
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
