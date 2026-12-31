import { useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import { PageHeader, Button } from '../../components/common';
import { useLastReport } from '../../api/hooks';
import { reportReview, reportToIssues } from '../../api/adapters';
import DemoBadge, { LiveBadge } from '../../components/DemoBadge';

export default function CodeReview() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [accepted, setAccepted] = useState<boolean | null>(null);
  const { report } = useLastReport(projectId, "review");
  const liveReview = report ? reportReview(report) : null;
  const findings = report ? reportToIssues(report, projectId ?? '') : [];
  const highCount = findings.filter((i) => i.severity === 'high' || i.severity === 'critical').length;

  const dimensions = liveReview
    ? [
        {
          label: 'Correctness',
          status: liveReview.verdict === 'request_changes' ? 'attention' : 'good',
          detail:
            liveReview.verdict === 'request_changes'
              ? 'Reviewer requested changes — see comments below.'
              : 'No blocking correctness comments in the latest review.',
        },
        {
          label: 'Security',
          status: highCount > 0 ? 'attention' : 'good',
          detail: highCount > 0 ? `${highCount} high/critical finding(s) in the latest report.` : 'No high/critical security findings reported.',
        },
        {
          label: 'Maintainability',
          status: liveReview.notes.length > 0 ? 'attention' : 'good',
          detail: liveReview.notes.length > 0 ? 'Maintainability notes were produced — see below.' : 'No maintainability notes produced.',
        },
        {
          label: 'Testing',
          status: 'attention',
          detail: 'See the Tests page for sandbox results from the latest run.',
        },
      ]
    : [];

  const dimColor = (s: string) =>
    s === 'good'
      ? 'text-emerald-600 bg-emerald-50 border-emerald-200'
      : 'text-amber-700 bg-amber-50 border-amber-200';

  if (!liveReview) {
    return (
      <div className="p-6 max-w-[1200px] mx-auto">
        <PageHeader title="AI Code Review" subtitle="Verdict and comments from the latest backend review" />
        <div className="mb-3"><DemoBadge isReal={false} /></div>
        <div className="bg-white border border-slate-200 rounded-lg p-8 text-center">
          <p className="text-sm text-slate-600 mb-4">
            No completed review yet for this project. Launch the full pipeline from AI Agents — the verdict and comments will appear here.
          </p>
          <Button variant="primary" onClick={() => navigate(`/projects/${projectId}/agents`)}>
            Go to AI Agents
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="AI Code Review"
        subtitle="Verdict and comments from the latest backend review"
        actions={
          <Button variant="primary" onClick={() => navigate(`/projects/${projectId}/pulls`)}>
            View Pull Requests
          </Button>
        }
      />

      <div className="mb-3"><LiveBadge isReal />{!liveReview && <DemoBadge isReal={false} />}</div>

      <div className="bg-white border border-slate-200 rounded-lg p-5 mb-6">
        <h3 className="text-sm font-semibold text-slate-800 mb-2">
          Latest backend review — verdict: <span className="text-blue-primary">{liveReview.verdict}</span>
        </h3>
        {liveReview.comments.length === 0 ? (
          <p className="text-sm text-slate-500">No review comments in the latest report.</p>
        ) : (
          <ul className="space-y-1.5 text-sm">
            {liveReview.comments.map((c, i) => (
              <li key={i} className="flex gap-2">
                <span className="font-mono text-xs text-slate-500">{c.file}:{c.line}</span>
                <span className="text-xs font-medium text-slate-500 uppercase">{c.severity}</span>
                <span className="text-slate-700">{c.message}</span>
              </li>
            ))}
          </ul>
        )}
        {liveReview.notes.length > 0 && (
          <ul className="mt-3 space-y-1 text-sm text-slate-600 list-disc pl-5">
            {liveReview.notes.map((n, i) => <li key={i}>{n}</li>)}
          </ul>
        )}
        <div className="flex gap-2 mt-4">
          <button
            type="button"
            onClick={() => setAccepted(true)}
            className={`px-3 py-1.5 rounded-md text-sm font-semibold ${accepted === true ? 'bg-emerald-600 text-white' : 'bg-white border border-emerald-300 text-emerald-700'}`}
          >
            ✓ Accept review
          </button>
          <button
            type="button"
            onClick={() => setAccepted(false)}
            className={`px-3 py-1.5 rounded-md text-sm font-semibold ${accepted === false ? 'bg-red-600 text-white' : 'bg-white border border-red-300 text-red-700'}`}
          >
            ✗ Reject review
          </button>
          {accepted !== null && (
            <span className="text-xs text-slate-500 self-center">
              Local note only — not sent to GitHub. Use Approvals in the run page for real actions.
            </span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        {dimensions.map((d) => (
          <div key={d.label} className={`border rounded-lg p-3 ${dimColor(d.status)}`}>
            <div className="text-xs font-semibold mb-1">{d.label}</div>
            <div className="text-xs font-bold uppercase mb-1">{d.status === 'good' ? '✓ Good' : '⚠ Attention'}</div>
            <p className="text-xs opacity-80">{d.detail}</p>
          </div>
        ))}
      </div>

      <div className="bg-white border border-slate-200 rounded-lg p-5">
        <h3 className="text-sm font-semibold text-slate-700 mb-2">Diff / code context</h3>
        <p className="text-sm text-slate-500">
          A real diff view is not wired yet (no backend diff endpoint for this page).
          Comments above are linked by <span className="font-mono">file:line</span> to the reviewed files —
          open the Repository page or the run report Markdown export for context.
        </p>
        <div className="flex gap-2 mt-4">
          <Button variant="secondary" onClick={() => navigate(`/projects/${projectId}/repository`)}>Open Repository</Button>
          <Button variant="secondary" onClick={() => navigate(`/projects/${projectId}/agents`)}>Open Agent Run</Button>
        </div>
      </div>
    </div>
  );
}
