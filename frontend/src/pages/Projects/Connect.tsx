import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import { api, ApiError, type GitHubRepo } from '../../api/client';
import { PageHeader, Button } from '../../components/common';


const analysisList = [
  { id: 'quality', label: 'Code Quality', desc: 'Bugs, smells, complexity, duplication' },
  { id: 'security', label: 'Security', desc: 'Vulnerabilities, secrets, injection risks' },
  { id: 'tests', label: 'Test Generation', desc: 'AI-generated unit and integration tests' },
  { id: 'review', label: 'AI Code Review', desc: 'Semantic review and improvement suggestions' },
  { id: 'docs', label: 'Documentation', desc: 'Auto-generated API docs and comments' },
  { id: 'devops', label: 'DevOps Analysis', desc: 'CI/CD, Dockerfile, infrastructure review' },
];

export default function ConnectRepository() {
  const navigate = useNavigate();
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [githubConnected, setGithubConnected] = useState(false);
  const [repos, setRepos] = useState<GitHubRepo[]>([]);
  const [reposLoading, setReposLoading] = useState(false);
  const [reposError, setReposError] = useState<string | null>(null);

  const loadRepos = async () => {
    setReposLoading(true);
    setReposError(null);
    try {
      const data = await api().listGithubRepos('user:@me');
      setRepos(data);
      setGithubConnected(true);
    } catch (err) {
      setReposError(
        err instanceof ApiError
          ? `GitHub MCP unavailable (${err.status}): ${err.message}`
          : 'Cannot reach the API. Is the backend running on http://localhost:8000?'
      );
    } finally {
      setReposLoading(false);
    }
  };

  useEffect(() => { void loadRepos(); }, []);
  const [selectedRepo, setSelectedRepo] = useState<string | null>(null);
  const [repoSearch, setRepoSearch] = useState('');
  const [selectedBranch, setSelectedBranch] = useState('main');
  const [enabledAnalysis, setEnabledAnalysis] = useState<Record<string, boolean>>(
    Object.fromEntries(analysisList.map(a => [a.id, true]))
  );
  const [connecting, setConnecting] = useState(false);

  const detectedTech = ['Java', 'Spring Boot', 'Maven', 'PostgreSQL', 'Docker'];

  const filteredRepos = repos.filter(r => r.full_name.toLowerCase().includes(repoSearch.toLowerCase()));

  const [connectError, setConnectError] = useState<string | null>(null);
  const [localName, setLocalName] = useState('Mon projet local');
  const [repoUrl, setRepoUrl] = useState('https://github.com/mohamediliasskaddar/efficient-slm-se-assistant');
  const [creatingLocal, setCreatingLocal] = useState(false);

  const handleCreateLocal = async () => {
    setCreatingLocal(true);
    setConnectError(null);
    try {
      const project = await api().createProject(localName.trim() || 'Projet local', null);
      navigate(`/projects/${project.id}`);
    } catch (err) {
      setConnectError(
        err instanceof ApiError
          ? `${err.message} (HTTP ${err.status})`
          : 'Cannot reach the API. Is the backend running on http://localhost:8000?'
      );
    } finally {
      setCreatingLocal(false);
    }
  };

  const handleCreateFromUrl = async () => {
    const url = repoUrl.trim();
    if (!/^https:\/\/github\.com\/[^/\s]+\/[^/\s]+/.test(url)) {
      setConnectError('Enter a GitHub repository URL like https://github.com/owner/repo');
      return;
    }
    setCreatingLocal(true);
    setConnectError(null);
    try {
      const name = url.replace(/\.git$/, '').split('/').pop() ?? 'GitHub project';
      const project = await api().createProject(name, url);
      navigate(`/projects/${project.id}`);
    } catch (err) {
      setConnectError(
        err instanceof ApiError
          ? `${err.message} (HTTP ${err.status})`
          : 'Cannot reach the API. Is the backend running on http://localhost:8000?'
      );
    } finally {
      setCreatingLocal(false);
    }
  };

  const handleConnect = async () => {
    setConnecting(true);
    setConnectError(null);
    const repo = repos.find((r) => r.full_name === selectedRepo);
    if (!repo) {
      setConnectError('Select a repository first.');
      setConnecting(false);
      return;
    }
    try {
      const project = await api().createProject(repo.name, repo.html_url ?? `https://github.com/${repo.full_name}`);
    } catch (err) {
      setConnectError(
        err instanceof ApiError
          ? `${err.message} (HTTP ${err.status})`
          : 'Cannot reach the API. Is the backend running on http://localhost:8000?'
      );
    } finally {
      setConnecting(false);
    }
  };

  const StepIndicator = ({ n, label }: { n: number; label: string }) => (
    <div className="flex items-center gap-2">
      <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0 ${step >= n ? 'bg-blue-primary text-white' : 'bg-slate-100 text-slate-400'}`}>
        {step > n ? '✓' : n}
      </div>
      <span className={`text-sm font-medium ${step >= n ? 'text-slate-800' : 'text-slate-400'}`}>{label}</span>
    </div>
  );

  return (
    <div className="p-6 max-w-2xl mx-auto">
      <PageHeader title="Connect a Repository" subtitle="Link a GitHub repository to start AI-powered analysis" />

      {/* Steps indicator */}
      <div className="flex items-center gap-3 mb-8">
        <StepIndicator n={1} label="Connect GitHub" />
        <div className={`flex-1 h-px ${step >= 2 ? 'bg-blue-primary' : 'bg-slate-200'}`} />
        <StepIndicator n={2} label="Select Repository" />
        <div className={`flex-1 h-px ${step >= 3 ? 'bg-blue-primary' : 'bg-slate-200'}`} />
        <StepIndicator n={3} label="Configure" />
      </div>

      {/* Step 1 */}
      {step === 1 && (
        <div className="bg-white border border-slate-200 rounded-lg p-6">
          <h2 className="text-base font-semibold text-slate-800 mb-1">Connect GitHub</h2>
          <p className="text-sm text-slate-500 mb-6">Connect your GitHub account to access your repositories.</p>
          {!githubConnected ? (
            <button
              onClick={() => { void loadRepos(); }}
              className="flex items-center gap-2 px-5 py-2.5 bg-slate-900 hover:bg-slate-800 text-white text-sm font-medium rounded-md transition-colors"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="white">
                <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z" />
              </svg>
              Connect GitHub
            </button>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center gap-3 px-4 py-3 bg-emerald-50 border border-emerald-200 rounded-lg">
                <div className="w-8 h-8 rounded-full bg-slate-900 flex items-center justify-center text-white text-xs font-bold">M</div>
                <div>
                  <div className="text-sm font-semibold text-slate-800">@developer</div>
                  <div className="text-xs text-emerald-700">GitHub connected — {repos.length} repositories accessible via MCP</div>
                </div>
                <svg className="ml-auto" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#059669" strokeWidth="2.5"><polyline points="20 6 9 17 4 12" /></svg>
              </div>
              <Button variant="primary" onClick={() => setStep(2)}>
                Continue — Select Repository →
              </Button>
            </div>
          )}
        </div>
      )}

      {/* Local project (no GitHub needed) */}
      {step === 1 && (
        <div className="bg-white border border-slate-200 rounded-lg p-6 mt-4">
          <h2 className="text-base font-semibold text-slate-800 mb-1">Or test with a local project</h2>
          <p className="text-sm text-slate-500 mb-4">
            Creates a project with no repository URL. The backend then analyzes its built-in
            local sample project (<span className="font-mono">backend/tests/fixtures/sample-project</span>) —
            perfect for end-to-end testing without GitHub/SonarQube tokens.
          </p>
          {connectError && (
            <div role="alert" className="mb-4 px-3 py-2 rounded-md bg-red-50 border border-red-200 text-red-700 text-sm">
              {connectError}
            </div>
          )}
          <div className="flex gap-2 flex-wrap items-end">
            <label className="block flex-1 min-w-52">
              <span className="block text-sm font-medium text-slate-700 mb-1.5">Project name</span>
              <input
                value={localName}
                onChange={(e) => setLocalName(e.target.value)}
                placeholder="Mon projet local"
                className="w-full px-3 py-2 border border-slate-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary focus:border-blue-primary"
              />
            </label>
            <Button variant="primary" onClick={handleCreateLocal} disabled={creatingLocal}>
              {creatingLocal ? 'Creating…' : 'Create local project'}
            </Button>
          </div>

          <div className="flex gap-2 flex-wrap items-end mt-4 pt-4 border-t border-slate-100">
            <label className="block flex-1 min-w-52">
              <span className="block text-sm font-medium text-slate-700 mb-1.5">…or a real GitHub repository</span>
              <input
                value={repoUrl}
                onChange={(e) => setRepoUrl(e.target.value)}
                placeholder="https://github.com/owner/repo"
                className="w-full px-3 py-2 border border-slate-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary focus:border-blue-primary"
              />
            </label>
            <Button variant="primary" onClick={handleCreateFromUrl} disabled={creatingLocal}>
              Create from GitHub URL
            </Button>
          </div>
          <p className="text-xs text-slate-400 mt-2">
            Real analysis (GitHub files + SonarQube quality gate) — backend token must have access to this repo.
          </p>
        </div>
      )}

      {/* Step 2 */}
      {step === 2 && (
        <div className="bg-white border border-slate-200 rounded-lg p-6">
          <h2 className="text-base font-semibold text-slate-800 mb-1">Select Repository</h2>
          <p className="text-sm text-slate-500 mb-4">Real repositories from GitHub (via MCP, read-only).</p>
          <input
            value={repoSearch}
            onChange={e => setRepoSearch(e.target.value)}
            placeholder="Search repositories..."
            className="w-full px-3 py-2 border border-slate-200 rounded-md text-sm mb-4 focus:outline-none focus:ring-2 focus:ring-blue-primary"
          />
          {reposLoading && <p className="text-sm text-slate-500 py-4">Loading repositories from GitHub MCP…</p>}
          {reposError && (
            <div role="alert" className="mb-4 px-3 py-2 rounded-md bg-red-50 border border-red-200 text-red-700 text-sm">
              {reposError}{' '}
              <button type="button" className="underline font-medium" onClick={() => void loadRepos()}>Retry</button>
            </div>
          )}
          {!reposLoading && !reposError && filteredRepos.length === 0 && (
            <p className="text-sm text-slate-500 py-4">No repositories found for this token. Check GITHUB_TOKEN permissions.</p>
          )}
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {filteredRepos.map(r => (
              <button
                key={r.full_name}
                onClick={() => setSelectedRepo(r.full_name)}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg border text-left transition-colors ${
                  selectedRepo === r.full_name
                    ? 'border-blue-primary bg-blue-50'
                    : 'border-slate-200 hover:border-slate-300 bg-white'
                }`}
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill={selectedRepo === r.full_name ? '#0077B6' : '#94a3b8'}>
                  <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.101.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z" />
                </svg>
                <div className="flex-1 min-w-0">
                  <div className="text-sm font-medium text-slate-800 font-mono">{r.full_name}</div>
                  <div className="text-xs text-slate-500">
                    {r.language ?? '—'}{r.updated_at ? ` · Updated ${new Date(r.updated_at).toLocaleDateString()}` : ''}
                    {r.description ? ` · ${r.description.slice(0, 80)}` : ''}
                  </div>
                </div>
                <span className={`text-xs px-2 py-0.5 rounded ${r.private ? 'bg-amber-50 text-amber-700' : 'bg-slate-100 text-slate-500'}`}>
                  {r.private ? 'Private' : 'Public'}
                </span>
              </button>
            ))}
          </div>
          <div className="flex justify-between mt-4">
            <Button variant="ghost" onClick={() => setStep(1)}>← Back</Button>
            <Button variant="primary" onClick={() => setStep(3)} disabled={!selectedRepo}>
              Continue →
            </Button>
          </div>
        </div>
      )}

      {/* Step 3 */}
      {step === 3 && selectedRepo && (
        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <h2 className="text-base font-semibold text-slate-800 mb-4">Repository Configuration</h2>
            <div className="grid grid-cols-2 gap-4 mb-4">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Repository</label>
                <div className="text-sm font-mono text-slate-800 bg-slate-50 px-3 py-2 rounded border border-slate-200">{selectedRepo}</div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1.5">Branch</label>
                <select
                  value={selectedBranch}
                  onChange={e => setSelectedBranch(e.target.value)}
                  className="w-full text-sm border border-slate-200 rounded px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-primary"
                >
                  <option>main</option>
                  <option>develop</option>
                  <option>feature/payment</option>
                </select>
              </div>
            </div>

            <div className="mb-4">
              <label className="block text-xs font-medium text-slate-600 mb-2">Detected Technology</label>
              <div className="flex flex-wrap gap-1.5">
                {detectedTech.map(t => (
                  <span key={t} className="px-2.5 py-1 bg-cyan-pale border border-blue-light text-blue-primary text-xs font-medium rounded-md">{t}</span>
                ))}
              </div>
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-lg p-5">
            <h2 className="text-sm font-semibold text-slate-800 mb-3">Analysis Options</h2>
            <div className="space-y-3">
              {analysisList.map(a => (
                <label key={a.id} className="flex items-start gap-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={enabledAnalysis[a.id]}
                    onChange={e => setEnabledAnalysis(prev => ({ ...prev, [a.id]: e.target.checked }))}
                    className="mt-0.5 rounded border-slate-300 text-blue-primary focus:ring-blue-primary"
                  />
                  <div>
                    <div className="text-sm font-medium text-slate-800">{a.label}</div>
                    <div className="text-xs text-slate-500">{a.desc}</div>
                  </div>
                </label>
              ))}
            </div>
          </div>

          {connectError && (
            <div role="alert" className="mb-4 px-3 py-2 rounded-md bg-red-50 border border-red-200 text-red-700 text-sm">
              {connectError}
            </div>
          )}

          <div className="flex justify-between">
            <Button variant="ghost" onClick={() => setStep(2)}>← Back</Button>
            <Button
              variant="primary"
              size="lg"
              onClick={handleConnect}
              disabled={connecting}
              icon={connecting ? (
                <svg className="animate-spin" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5"><path d="M21 12a9 9 0 1 1-6.219-8.56" /></svg>
              ) : undefined}
            >
              {connecting ? 'Connecting...' : 'Connect Repository'}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
