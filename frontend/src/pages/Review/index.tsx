import { useParams, useNavigate } from 'react-router';
import { PageHeader, Button } from '../../components/common';
import { useLastReport } from '../../api/hooks';
import { reportReview } from '../../api/adapters';
import DemoBadge from '../../components/DemoBadge';

export default function CodeReview() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { report, runId, loading, error } = useLastReport(projectId, "review");
  const newReview = (
    <Button variant="primary" onClick={() => navigate(`/projects/${projectId}/agents?agent=review`)}>
      Choose Code Review
    </Button>
  );
  if (loading) return <p role="status" className="p-6 text-slate-500">Loading review…</p>;
  if (!report || !report.review || !Object.keys(report.review).length) {
    return (
      <div className="p-6 max-w-[1200px] mx-auto">
        <PageHeader title="AI Code Review" actions={newReview} />
        <p role={error ? 'alert' : 'status'} className="bg-white border border-slate-200 rounded-lg p-8 text-center text-sm text-slate-600">
          {error || 'No matching review. Choose a prompt and an optional analysis report in AI Agents.'}
        </p>
      </div>
    );
  }

  const liveReview = reportReview(report);
  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="AI Code Review"
        subtitle={`Verdict and comments from run #${runId?.slice(0, 8)}`}
        badge={<DemoBadge isReal={report.source !== 'fixture'} />}
        actions={newReview}
      />

      <div className="bg-white border border-slate-200 rounded-lg p-5 mb-6">
        <h3 className="text-sm font-semibold text-slate-800 mb-2">
          Review verdict · <span className="text-blue-primary">{report.review.verdict ? liveReview.verdict : "Unavailable"}</span>
        </h3>
        {liveReview.comments.length === 0 ? (
          <p className="text-sm text-slate-500">No review comments in this report.</p>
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
      </div>
      <div className="bg-white border border-slate-200 rounded-lg p-5">
        <h3 className="text-sm font-semibold text-slate-700 mb-2">Review context</h3>
        <p className="text-sm text-slate-500">
          The agent verdict is advisory. Open the matching run to view its steps and any pending approvals.
        </p>
        <div className="flex flex-wrap gap-2 mt-4">
          <Button onClick={() => navigate(`/projects/${projectId}/repository?run=${runId}`)}>View report</Button>
          <Button onClick={() => navigate(`/projects/${projectId}/agents/${runId}`)}>Open agent run</Button>
        </div>
      </div>
    </div>
  );
}
