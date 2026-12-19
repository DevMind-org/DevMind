import { useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import { PageHeader, Button } from '../../components/common';
import { useLastReport } from '../../api/hooks';
import { reportReview } from '../../api/adapters';
import DemoBadge, { LiveBadge } from '../../components/DemoBadge';

const diffLines = [
  { type: 'meta', content: '--- a/src/main/java/com/example/service/PaymentService.java' },
  { type: 'meta', content: '+++ b/src/main/java/com/example/service/PaymentService.java' },
  { type: 'hunk', content: '@@ -80,18 +80,26 @@' },
  { type: 'context', content: '    @Autowired', n: 80 },
  { type: 'context', content: '    private PaymentGateway gateway;', n: 81 },
  { type: 'context', content: '', n: 82 },
  { type: 'remove', content: '    public PaymentResult processPayment(PaymentRequest req) {', n: 84 },
  { type: 'remove', content: '        if (req.getType().equals("CARD")) {', n: 85 },
  { type: 'remove', content: '            if (req.getAmount() > 0) {', n: 86 },
  { type: 'remove', content: '                GatewayResponse resp = gateway.charge(req);', n: 87 },
  { type: 'remove', content: '                if (resp != null) {', n: 88 },
  { type: 'remove', content: '                    return processCardResponse(resp, req.getOrderId());', n: 89 },
  { type: 'remove', content: '                }', n: 90 },
  { type: 'remove', content: '            }', n: 91 },
  { type: 'remove', content: '        }', n: 92 },
  { type: 'remove', content: '        return null;', n: 93 },
  { type: 'add', content: '    public PaymentResult processPayment(PaymentRequest req) {', n: null },
  { type: 'add', content: '        Objects.requireNonNull(req, "Payment request cannot be null");', n: null },
  { type: 'add', content: '        if (req.getAmount() == null || req.getAmount().compareTo(BigDecimal.ZERO) <= 0) {', n: null },
  { type: 'add', content: '            throw new InvalidPaymentException("Amount must be positive");', n: null },
  { type: 'add', content: '        }', n: null },
  { type: 'add', content: '        PaymentStrategy strategy = strategyFactory.getStrategy(req.getType());', n: null },
  { type: 'add', content: '        GatewayResponse resp = strategy.process(gateway, req);', n: null },
  { type: 'add', content: '        if (resp == null || !resp.isSuccess()) {', n: null },
  { type: 'add', content: '            throw new PaymentFailedException("Gateway returned unsuccessful response");', n: null },
  { type: 'add', content: '        }', n: null },
  { type: 'add', content: '        return processCardResponse(resp, req.getOrderId());', n: null },
  { type: 'context', content: '    }', n: 94 },
];

const reviewDimensions = [
  { label: 'Correctness', status: 'good', detail: 'Logic is sound. Null checks are properly placed.' },
  { label: 'Security', status: 'attention', detail: 'Input validation added, but empty payment reference not handled.' },
  { label: 'Maintainability', status: 'good', detail: 'Strategy pattern significantly reduces complexity.' },
  { label: 'Testing', status: 'attention', detail: 'No tests added for new validation paths.' },
  { label: 'Performance', status: 'good', detail: 'No performance regressions detected.' },
];

export default function CodeReview() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [accepted, setAccepted] = useState<boolean | null>(null);
  const { report } = useLastReport(projectId);
  const liveReview = report ? reportReview(report) : null;

  const dimColor = (s: string) => s === 'good' ? 'text-emerald-600 bg-emerald-50 border-emerald-200' : 'text-amber-700 bg-amber-50 border-amber-200';

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <PageHeader
        title="AI Code Review"
        subtitle="Branch: feature/payment-validation → main"
        actions={
          <Button variant="primary" onClick={() => navigate(`/projects/${projectId}/pulls`)}>
            Create Pull Request
          </Button>
        }
      />

      <div className="mb-3"><LiveBadge isReal={!!liveReview} /><DemoBadge isReal={!!liveReview} /></div>

      {liveReview && (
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
        </div>
      )}

      {/* Review dimensions */}
      <div className="grid grid-cols-5 gap-3 mb-6">
        {reviewDimensions.map(d => (
          <div key={d.label} className={`border rounded-lg p-3 text-center ${dimColor(d.status)}`}>
            <div className="text-xs font-semibold mb-1">{d.label}</div>
            <div className="text-xs font-bold uppercase">{d.status === 'good' ? '✓ Good' : '⚠ Attention'}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Diff */}
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="flex items-center gap-3 px-4 py-3 border-b border-slate-200 bg-slate-50">
            <span className="text-sm font-semibold text-slate-700 font-mono">PaymentService.java</span>
            <span className="ml-auto text-xs text-emerald-600 font-medium">+12 lines</span>
            <span className="text-xs text-red-600 font-medium">-8 lines</span>
          </div>
          <div className="overflow-x-auto">
            <div className="font-mono text-xs">
              {diffLines.map((line, i) => (
                <div
                  key={i}
                  className={`flex ${
                    line.type === 'add' ? 'diff-add' :
                    line.type === 'remove' ? 'diff-remove' :
                    line.type === 'hunk' ? 'bg-blue-50 text-blue-primary' :
                    line.type === 'meta' ? 'bg-slate-800 text-slate-300' :
                    'bg-white'
                  }`}
                >
                  <span className="w-8 text-right pr-2 flex-shrink-0 text-slate-400 select-none py-0.5 leading-relaxed">
                    {line.n || ''}
                  </span>
                  <span className="w-4 flex-shrink-0 text-center py-0.5 leading-relaxed">
                    {line.type === 'add' ? '+' : line.type === 'remove' ? '-' : ''}
                  </span>
                  <code className="flex-1 px-2 py-0.5 leading-relaxed whitespace-pre">{line.content}</code>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Review panel */}
        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <div className="flex items-center gap-2 mb-3">
              <div className="w-1.5 h-1.5 rounded-full bg-cyan-accent" />
              <h3 className="text-sm font-semibold text-slate-800">AI Review Comment</h3>
            </div>
            <div className="bg-cyan-pale border border-blue-light rounded-lg p-3 mb-4">
              <p className="text-xs text-slate-700 leading-relaxed">
                The proposed implementation improves validation significantly by adding null checks and using the Strategy pattern to reduce cyclomatic complexity from 24 to 6.
              </p>
              <p className="text-xs text-slate-700 leading-relaxed mt-2">
                However, the empty payment reference case is not handled — if <code className="font-mono bg-white px-1 rounded">req.getPaymentReference()</code> is blank, the gateway will silently fail. Consider adding <code className="font-mono bg-white px-1 rounded">StringUtils.hasText()</code> validation.
              </p>
            </div>

            {accepted === null && (
              <div className="flex gap-2">
                <button
                  onClick={() => setAccepted(true)}
                  className="flex-1 py-2 text-xs font-medium bg-emerald-600 text-white rounded-md hover:bg-emerald-700 transition-colors"
                >
                  ✓ Accept
                </button>
                <button
                  onClick={() => setAccepted(false)}
                  className="flex-1 py-2 text-xs font-medium border border-slate-200 text-slate-600 rounded-md hover:bg-slate-50"
                >
                  ✗ Reject
                </button>
              </div>
            )}
            {accepted === true && (
              <div className="flex items-center gap-2 text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2">
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polyline points="20 6 9 17 4 12" /></svg>
                Suggestion accepted
              </div>
            )}
            {accepted === false && (
              <div className="flex items-center gap-2 text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">
                Suggestion rejected
              </div>
            )}

            <button className="w-full mt-3 py-2 text-xs border border-slate-200 text-slate-600 rounded-md hover:bg-slate-50">
              Generate Fix for Edge Case
            </button>
          </div>

          {/* Dimensions detail */}
          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <h3 className="text-sm font-semibold text-slate-700 mb-3">Review Breakdown</h3>
            <div className="space-y-3">
              {reviewDimensions.map(d => (
                <div key={d.label} className="text-xs">
                  <div className="flex items-center gap-2 mb-0.5">
                    <div className={`w-2 h-2 rounded-full ${d.status === 'good' ? 'bg-emerald-500' : 'bg-amber-500'}`} />
                    <span className="font-semibold text-slate-700">{d.label}</span>
                  </div>
                  <p className="text-slate-500 leading-relaxed pl-4">{d.detail}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
