import { useState } from 'react';
import { useParams } from 'react-router';
import { mockPullRequests } from '../../data/mock/pullRequests';
import { PageHeader, StatusBadge } from '../../components/common';

const CheckIcon = ({ status }: { status: string }) => {
  if (status === 'passed') return <span className="text-xs text-emerald-600 font-medium">✓ Passed</span>;
  if (status === 'failed') return <span className="text-xs text-red-600 font-medium">✗ Failed</span>;
  return <span className="text-xs text-slate-400">— Pending</span>;
};

export default function PullRequests() {
  const { projectId } = useParams();
  const prs = mockPullRequests.filter(p => p.projectId === projectId);
  const [selected, setSelected] = useState<string | null>(null);

  const selectedPR = prs.find(p => p.id === selected);

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="Pull Requests"
        subtitle="AI-created and manually created pull requests with review status"
        actions={
          <button className="px-4 py-2 bg-blue-primary text-white text-sm font-medium rounded-md hover:bg-blue-hover transition-colors">
            + New Pull Request
          </button>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-3">
          {prs.map(pr => (
            <div
              key={pr.id}
              onClick={() => setSelected(selected === pr.id ? null : pr.id)}
              className={`bg-white border rounded-lg p-5 cursor-pointer transition-all hover:shadow-sm ${
                selected === pr.id ? 'border-blue-primary shadow-sm' : 'border-slate-200'
              }`}
            >
              <div className="flex items-start justify-between gap-3 mb-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-slate-500 text-sm font-mono">#{pr.number}</span>
                    <h3 className="text-sm font-semibold text-slate-900 truncate">{pr.title}</h3>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-500">
                    <code className="bg-slate-100 px-1.5 py-0.5 rounded font-mono">{pr.sourceBranch}</code>
                    <span>→</span>
                    <code className="bg-slate-100 px-1.5 py-0.5 rounded font-mono">{pr.targetBranch}</code>
                    <span>by {pr.author}</span>
                  </div>
                </div>
                <StatusBadge status={pr.status} />
              </div>

              <div className="grid grid-cols-4 gap-3 text-xs">
                <div>
                  <div className="text-slate-400 mb-0.5">AI Review</div>
                  <CheckIcon status={pr.aiReview} />
                </div>
                <div>
                  <div className="text-slate-400 mb-0.5">Tests</div>
                  <CheckIcon status={pr.tests} />
                </div>
                <div>
                  <div className="text-slate-400 mb-0.5">Security</div>
                  <CheckIcon status={pr.security} />
                </div>
                <div>
                  <div className="text-slate-400 mb-0.5">CI</div>
                  <CheckIcon status={pr.ci} />
                </div>
              </div>

              <div className="flex items-center gap-3 mt-3 text-xs text-slate-400">
                <span className="text-emerald-600">+{pr.additions}</span>
                <span className="text-red-500">-{pr.deletions}</span>
                <span className="ml-auto">{pr.createdAt.split('T')[0]}</span>
              </div>
            </div>
          ))}
        </div>

        {/* PR detail */}
        <div>
          {selectedPR ? (
            <div className="bg-white border border-slate-200 rounded-lg p-5 sticky top-4">
              <h3 className="text-sm font-bold text-slate-900 mb-3">{selectedPR.title}</h3>
              <div className="space-y-3 text-xs">
                <div className="flex justify-between"><span className="text-slate-500">Number</span><span className="font-mono">#{selectedPR.number}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Status</span><StatusBadge status={selectedPR.status} /></div>
                <div className="flex justify-between"><span className="text-slate-500">Author</span><span>{selectedPR.author}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Changes</span><span className="text-emerald-600">+{selectedPR.additions}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Removals</span><span className="text-red-500">-{selectedPR.deletions}</span></div>
              </div>

              <div className="mt-4 pt-4 border-t border-slate-100 space-y-2">
                {[
                  { label: 'View Changes', primary: false },
                  { label: 'Merge Pull Request', primary: true },
                ].map(btn => (
                  <button
                    key={btn.label}
                    className={`w-full py-2 text-xs font-medium rounded-md transition-colors ${
                      btn.primary
                        ? 'bg-blue-primary text-white hover:bg-blue-hover'
                        : 'border border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    {btn.label}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-8 text-center">
              <div className="text-slate-400 text-sm">Select a pull request to view details</div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
