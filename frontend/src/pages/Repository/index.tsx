import { useState } from 'react';
import { useParams } from 'react-router';
import { findProject, useProjects } from '../../api/hooks';
import { Tabs } from '../../components/common';

const fileTree = [
  { name: 'src/', type: 'dir', level: 0 },
  { name: 'main/', type: 'dir', level: 1 },
  { name: 'java/', type: 'dir', level: 2 },
  { name: 'com/', type: 'dir', level: 3 },
  { name: 'example/', type: 'dir', level: 4 },
  { name: 'controller/', type: 'dir', level: 5 },
  { name: 'PaymentController.java', type: 'file', level: 6 },
  { name: 'OrderController.java', type: 'file', level: 6 },
  { name: 'UserController.java', type: 'file', level: 6 },
  { name: 'service/', type: 'dir', level: 5 },
  { name: 'PaymentService.java', type: 'file', level: 6, active: true },
  { name: 'OrderService.java', type: 'file', level: 6 },
  { name: 'UserService.java', type: 'file', level: 6 },
  { name: 'repository/', type: 'dir', level: 5 },
  { name: 'UserRepository.java', type: 'file', level: 6 },
  { name: 'model/', type: 'dir', level: 5 },
  { name: 'Payment.java', type: 'file', level: 6 },
  { name: 'Order.java', type: 'file', level: 6 },
  { name: 'test/', type: 'dir', level: 1 },
  { name: 'PaymentServiceTest.java', type: 'file', level: 2 },
  { name: 'OrderControllerTest.java', type: 'file', level: 2 },
  { name: 'pom.xml', type: 'file', level: 0 },
  { name: 'Dockerfile', type: 'file', level: 0 },
  { name: 'README.md', type: 'file', level: 0 },
];

const codeLines = [
  { n: 75, code: '@Service', type: 'normal' },
  { n: 76, code: 'public class PaymentService {', type: 'normal' },
  { n: 77, code: '', type: 'normal' },
  { n: 78, code: '    @Autowired', type: 'normal' },
  { n: 79, code: '    private PaymentGateway gateway;', type: 'normal' },
  { n: 80, code: '', type: 'normal' },
  { n: 81, code: '    @Autowired', type: 'normal' },
  { n: 82, code: '    private OrderRepository orderRepository;', type: 'normal' },
  { n: 83, code: '', type: 'normal' },
  { n: 84, code: '    public PaymentResult processPayment(PaymentRequest req) {', type: 'error', annotation: 'AI: High cyclomatic complexity (24)' },
  { n: 85, code: '        if (req.getType().equals("CARD")) {', type: 'normal' },
  { n: 86, code: '            if (req.getAmount() > 0) {', type: 'normal' },
  { n: 87, code: '                GatewayResponse resp = gateway.charge(req);', type: 'normal' },
  { n: 88, code: '                if (resp != null) {', type: 'normal' },
  { n: 89, code: '                    // process response', type: 'comment' },
  { n: 90, code: '                    Order order = orderRepository.findById(req.getOrderId());', type: 'normal' },
  { n: 91, code: '                    if (order != null) {', type: 'normal' },
  { n: 92, code: '                        order.setStatus("PAID");', type: 'normal' },
  { n: 93, code: '                        orderRepository.save(order);', type: 'normal' },
  { n: 94, code: '                        return new PaymentResult(true, resp.getTransactionId());', type: 'normal' },
  { n: 95, code: '                    }', type: 'normal' },
  { n: 96, code: '                }', type: 'normal' },
  { n: 97, code: '            }', type: 'normal' },
  { n: 98, code: '        } else if (req.getType().equals("PAYPAL")) {', type: 'normal' },
  { n: 99, code: '            // PayPal flow...', type: 'comment' },
  { n: 100, code: '            return processPaypal(req);', type: 'normal' },
  { n: 101, code: '        }', type: 'normal' },
  { n: 102, code: '        return null; // potential null pointer', type: 'warning', annotation: 'AI: Potential null pointer — callers may not check' },
  { n: 103, code: '    }', type: 'normal' },
  { n: 104, code: '', type: 'normal' },
  { n: 105, code: '    private PaymentResult processPaypal(PaymentRequest req) {', type: 'normal' },
  { n: 106, code: '        // PayPal integration...', type: 'comment' },
  { n: 107, code: '        return null;', type: 'normal' },
  { n: 108, code: '    }', type: 'normal' },
  { n: 109, code: '}', type: 'normal' },
];

const aiFindings = [
  { line: 84, severity: 'high', title: 'High Cyclomatic Complexity', desc: 'Method has complexity of 24, threshold is 10. Refactor using Strategy pattern.' },
  { line: 102, severity: 'medium', title: 'Potential Null Return', desc: 'Method returns null when payment type is unknown. Callers must null-check.' },
  { line: 90, severity: 'low', title: 'Missing Null Check', desc: 'orderRepository.findById() may return null in JPA. Use Optional<>.' },
];

export default function Repository() {
  const { projectId } = useParams();
  const { projects } = useProjects();
  const project = findProject(projects, projectId);
  const [selectedFile, setSelectedFile] = useState('PaymentService.java');
  const [activeTab, setActiveTab] = useState('code');

  if (!project) return null;

  const lineClass = (type: string) => {
    if (type === 'error') return 'bg-red-50 border-l-2 border-l-red-500';
    if (type === 'warning') return 'bg-amber-50 border-l-2 border-l-amber-500';
    if (type === 'comment') return 'text-slate-400';
    return '';
  };

  return (
    <div className="flex h-full">
      {/* File tree */}
      <div className="w-56 flex-shrink-0 border-r border-slate-200 bg-white overflow-y-auto">
        <div className="px-3 py-3 border-b border-slate-100">
          <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Explorer</div>
        </div>
        <div className="py-1">
          {fileTree.map((f, i) => (
            <button
              key={i}
              onClick={() => f.type === 'file' && setSelectedFile(f.name)}
              style={{ paddingLeft: `${f.level * 12 + 12}px` }}
              className={`w-full text-left flex items-center gap-1.5 py-1 pr-3 text-xs transition-colors ${
                selectedFile === f.name ? 'bg-blue-50 text-blue-primary' : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              {f.type === 'dir' ? (
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" /></svg>
              ) : (
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14 2 14 8 20 8" /></svg>
              )}
              <span className="truncate">{f.name}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Code viewer */}
      <div className="flex-1 min-w-0 overflow-hidden flex flex-col">
        <div className="border-b border-slate-200 bg-white flex-shrink-0">
          <div className="flex items-center gap-4 px-4 py-2.5">
            <span className="text-sm font-semibold text-slate-800 font-mono">{selectedFile}</span>
            <span className="text-xs text-slate-400">Branch: {project.branch}</span>
            <span className="text-xs text-slate-400">Commit: <code className="font-mono">{project.lastCommit}</code></span>
          </div>
          <Tabs
            tabs={[
              { id: 'code', label: 'Code' },
              { id: 'history', label: 'History' },
              { id: 'findings', label: 'AI Findings', count: aiFindings.length },
            ]}
            active={activeTab}
            onChange={setActiveTab}
          />
        </div>

        {activeTab === 'code' && (
          <div className="flex-1 overflow-auto bg-slate-50">
            <div className="terminal bg-[#0d1117] text-[#e6edf3] min-h-full">
              {codeLines.map((line) => (
                <div key={line.n} className={`flex group ${lineClass(line.type)}`}>
                  <span className="select-none w-10 flex-shrink-0 text-right pr-4 text-[#484f58] text-xs py-px leading-relaxed font-mono">
                    {line.n}
                  </span>
                  <div className="flex-1 min-w-0 px-3 py-px">
                    <code className={`code-line ${line.type === 'comment' ? 'text-[#8b949e]' : line.type === 'error' ? 'text-[#ffa657]' : ''}`}>
                      {line.code}
                    </code>
                    {line.annotation && (
                      <span className={`ml-4 text-xs px-2 py-0.5 rounded font-sans ${
                        line.type === 'error' ? 'bg-red-900/50 text-red-300' : 'bg-amber-900/50 text-amber-300'
                      }`}>
                        {line.annotation}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeTab === 'findings' && (
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {aiFindings.map((f, i) => (
              <div key={i} className={`bg-white border rounded-lg p-4 ${f.severity === 'high' ? 'border-red-200' : f.severity === 'medium' ? 'border-amber-200' : 'border-slate-200'}`}>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      <span className={`text-xs font-semibold px-2 py-0.5 rounded uppercase ${f.severity === 'high' ? 'bg-red-100 text-red-700' : f.severity === 'medium' ? 'bg-amber-100 text-amber-700' : 'bg-slate-100 text-slate-600'}`}>
                        {f.severity}
                      </span>
                      <span className="text-xs text-slate-500 font-mono">Line {f.line}</span>
                    </div>
                    <h3 className="text-sm font-semibold text-slate-800">{f.title}</h3>
                    <p className="text-xs text-slate-500 mt-1">{f.desc}</p>
                  </div>
                  <button className="flex-shrink-0 text-xs px-3 py-1.5 bg-blue-primary text-white rounded-md hover:bg-blue-hover transition-colors">
                    Generate Fix
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {activeTab === 'history' && (
          <div className="flex-1 overflow-y-auto p-4">
            <div className="space-y-2">
              {[
                { hash: 'a82f93c', msg: 'Fix payment processing edge cases', author: 'Mohamed Dev', date: '12 min ago' },
                { hash: 'b3d12e8', msg: 'Add null check for gateway response', author: 'Sarah Chen', date: '2 hours ago' },
                { hash: 'c7a44f1', msg: 'Refactor payment service validation', author: 'Mohamed Dev', date: '1 day ago' },
                { hash: 'd9b23a5', msg: 'Add PayPal integration', author: 'James Okafor', date: '3 days ago' },
              ].map(c => (
                <div key={c.hash} className="bg-white border border-slate-200 rounded-lg px-4 py-3 flex items-center gap-3">
                  <code className="text-xs font-mono text-blue-primary bg-blue-50 px-2 py-0.5 rounded">{c.hash}</code>
                  <span className="text-sm text-slate-700 flex-1 truncate">{c.msg}</span>
                  <span className="text-xs text-slate-400">{c.author}</span>
                  <span className="text-xs text-slate-400">{c.date}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
