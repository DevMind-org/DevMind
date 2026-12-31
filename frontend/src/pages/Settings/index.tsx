import { useCurrentUser } from '../../api/currentUser';
import { useEffect, useState } from 'react';
import { PageHeader } from '../../components/common';

import { api } from '../../api/client';

const sections = ['Account', 'GitHub', 'AI Configuration', 'Security', 'Notifications'];

export default function Settings() {
  const user = useCurrentUser();
  const [github, setGithub] = useState('Checking configuration…');
  const [section, setSection] = useState('Account');
  const [defaultModel, setDefaultModel] = useState('Qwen-Finetuned-v3');
  const [autoAnalysis, setAutoAnalysis] = useState(true);
  const [autoPR, setAutoPR] = useState(true);
  const [humanApproval, setHumanApproval] = useState(true);
  const [sandboxCpu, setSandboxCpu] = useState('0.5');
  const [sandboxMem, setSandboxMem] = useState('512');
  const [timeout, setTimeout_] = useState('60');

  useEffect(() => {
    if (section !== 'GitHub') return;
    let active = true;
    api().githubStatus().then(status => {
      if (active) setGithub(status.configured ? 'A GitHub token is configured on this server.' : 'GitHub is not configured on this server.');
    }).catch(() => { if (active) setGithub('Could not check GitHub configuration.'); });
    return () => { active = false; };
  }, [section]);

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
            <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
              <h2 className="text-base font-semibold text-slate-800">Account</h2>
              <p className="text-sm text-slate-500">Signed in as</p>
              <div className="flex items-center gap-3">
                <span className="rounded-full bg-navy text-white w-10 h-10 grid place-items-center">{user.initials}</span>
                <div className="min-w-0 break-all"><div className="font-semibold">{user.name}</div>{user.email}</div>
              </div>
            </section>
          )}
          {section === 'GitHub' && (
            <section className="bg-white border border-slate-200 rounded-lg p-5">
              <h2 className="mb-3 text-base font-semibold text-slate-800">GitHub</h2>
              <p role="status" className="text-sm text-slate-600">{github}</p>
            </section>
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

          {(section === 'Security' || section === 'Notifications') && (
            <section className="bg-white border border-slate-200 rounded-lg p-5">
              <h2 className="mb-3 text-base font-semibold text-slate-800">{section}</h2>
              <p className="text-sm text-slate-600">
                {section === 'Security' ? 'Account security settings are managed by the server.' : 'Notification preferences are unavailable.'}
              </p>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
