import { useState } from 'react';
import { PageHeader } from '../../components/common';

const sections = ['Account', 'GitHub', 'AI Configuration', 'Security', 'Notifications'];

export default function Settings() {
  const [section, setSection] = useState('Account');
  const [defaultModel, setDefaultModel] = useState('Qwen-Finetuned-v3');
  const [autoAnalysis, setAutoAnalysis] = useState(true);
  const [autoPR, setAutoPR] = useState(true);
  const [humanApproval, setHumanApproval] = useState(true);
  const [sandboxCpu, setSandboxCpu] = useState('0.5');
  const [sandboxMem, setSandboxMem] = useState('512');
  const [timeout, setTimeout_] = useState('60');

  const Toggle = ({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) => (
    <button
      onClick={() => onChange(!checked)}
      className={`relative w-9 h-5 rounded-full transition-colors ${checked ? 'bg-blue-primary' : 'bg-slate-300'}`}
    >
      <div className={`absolute top-0.5 w-4 h-4 rounded-full bg-white shadow transition-transform ${checked ? 'translate-x-4' : 'translate-x-0.5'}`} />
    </button>
  );

  return (
    <div className="p-6 max-w-[900px] mx-auto">
      <PageHeader title="Settings" subtitle="Account, integrations, and platform configuration" />

      <div className="flex gap-6">
        {/* Nav */}
        <div className="w-44 flex-shrink-0">
          <div className="space-y-1">
            {sections.map(s => (
              <button
                key={s}
                onClick={() => setSection(s)}
                className={`w-full text-left px-3 py-2 text-sm rounded-md transition-colors ${section === s ? 'bg-blue-primary text-white font-medium' : 'text-slate-600 hover:bg-slate-100'}`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          {section === 'Account' && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
              <h2 className="text-base font-semibold text-slate-800">Account</h2>
              {[
                { label: 'Full Name', value: 'Mohamed Developer', type: 'text' },
                { label: 'Email', value: 'm@acme.dev', type: 'email' },
                { label: 'Role', value: 'Senior Engineer', type: 'text' },
                { label: 'Organization', value: 'Acme Corp', type: 'text' },
              ].map(f => (
                <div key={f.label}>
                  <label className="block text-sm font-medium text-slate-700 mb-1">{f.label}</label>
                  <input
                    type={f.type}
                    defaultValue={f.value}
                    className="w-full px-3 py-2 border border-slate-200 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary"
                  />
                </div>
              ))}
              <button className="px-4 py-2 bg-blue-primary text-white text-sm font-medium rounded-md hover:bg-blue-hover">
                Save Changes
              </button>
            </div>
          )}

          {section === 'GitHub' && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
              <h2 className="text-base font-semibold text-slate-800">GitHub Integration</h2>
              <div className="flex items-center gap-3 p-3 bg-emerald-50 border border-emerald-200 rounded-lg">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="#059669">
                  <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z" />
                </svg>
                <div>
                  <div className="text-sm font-semibold text-slate-800">@developer</div>
                  <div className="text-xs text-emerald-700">Connected · 24 repos accessible</div>
                </div>
              </div>
              {[
                { label: 'Default Branch', value: 'main' },
                { label: 'Webhook Secret', value: '••••••••••••••••' },
              ].map(f => (
                <div key={f.label}>
                  <label className="block text-sm font-medium text-slate-700 mb-1">{f.label}</label>
                  <input
                    defaultValue={f.value}
                    className="w-full px-3 py-2 border border-slate-200 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary"
                  />
                </div>
              ))}
            </div>
          )}

          {section === 'AI Configuration' && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-5">
              <h2 className="text-base font-semibold text-slate-800">AI Configuration</h2>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Default Model</label>
                <select
                  value={defaultModel}
                  onChange={e => setDefaultModel(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-200 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary"
                >
                  <option>Qwen-Finetuned-v3</option>
                  <option>Phi-Finetuned-v2</option>
                  <option>Qwen Base</option>
                </select>
              </div>
              {[
                { label: 'Automatic Analysis on Push', value: autoAnalysis, set: setAutoAnalysis, desc: 'Run analysis automatically when code is pushed' },
                { label: 'Automatic PR Analysis', value: autoPR, set: setAutoPR, desc: 'Analyze code and run AI review on new pull requests' },
                { label: 'Human Approval Required', value: humanApproval, set: setHumanApproval, desc: 'Require human approval before AI creates pull requests or modifies files' },
              ].map(t => (
                <div key={t.label} className="flex items-center justify-between py-2 border-b border-slate-100">
                  <div>
                    <div className="text-sm font-medium text-slate-800">{t.label}</div>
                    <div className="text-xs text-slate-500 mt-0.5">{t.desc}</div>
                  </div>
                  <Toggle checked={t.value} onChange={t.set} />
                </div>
              ))}

              <div>
                <h3 className="text-sm font-semibold text-slate-700 mb-3">Sandbox Limits</h3>
                <div className="grid grid-cols-3 gap-3">
                  {[
                    { label: 'CPU (vCPU)', value: sandboxCpu, set: setSandboxCpu },
                    { label: 'Memory (MB)', value: sandboxMem, set: setSandboxMem },
                    { label: 'Timeout (s)', value: timeout, set: setTimeout_ },
                  ].map(f => (
                    <div key={f.label}>
                      <label className="block text-xs font-medium text-slate-600 mb-1">{f.label}</label>
                      <input
                        type="number"
                        value={f.value}
                        onChange={e => f.set(e.target.value)}
                        className="w-full px-3 py-2 border border-slate-200 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary"
                      />
                    </div>
                  ))}
                </div>
                <div className="text-xs text-slate-500 mt-2">Network: Restricted · Filesystem: Isolated</div>
              </div>
              <button className="px-4 py-2 bg-blue-primary text-white text-sm font-medium rounded-md hover:bg-blue-hover">
                Save Configuration
              </button>
            </div>
          )}

          {section === 'Security' && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
              <h2 className="text-base font-semibold text-slate-800">Security Settings</h2>
              <div className="space-y-3">
                {[
                  { label: 'Two-Factor Authentication', desc: 'Add extra security to your account', enabled: false },
                  { label: 'Audit Log', desc: 'Track all actions performed in the workspace', enabled: true },
                  { label: 'IP Allowlist', desc: 'Restrict access to specific IP ranges', enabled: false },
                  { label: 'Session Timeout', desc: 'Automatically sign out after 8 hours of inactivity', enabled: true },
                ].map(s => (
                  <div key={s.label} className="flex items-center justify-between py-2 border-b border-slate-100">
                    <div>
                      <div className="text-sm font-medium text-slate-800">{s.label}</div>
                      <div className="text-xs text-slate-500 mt-0.5">{s.desc}</div>
                    </div>
                    <Toggle checked={s.enabled} onChange={() => {}} />
                  </div>
                ))}
              </div>
            </div>
          )}

          {section === 'Notifications' && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
              <h2 className="text-base font-semibold text-slate-800">Notifications</h2>
              {[
                { label: 'Analysis Completed', enabled: true },
                { label: 'Security Findings', enabled: true },
                { label: 'AI Tests Generated', enabled: true },
                { label: 'Pull Request Created', enabled: true },
                { label: 'CI Pipeline Failed', enabled: true },
                { label: 'Deployment Completed', enabled: false },
                { label: 'Agent Errors', enabled: true },
              ].map(n => (
                <div key={n.label} className="flex items-center justify-between py-2 border-b border-slate-100">
                  <span className="text-sm text-slate-700">{n.label}</span>
                  <Toggle checked={n.enabled} onChange={() => {}} />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
