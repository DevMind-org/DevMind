import LocalFolder from "./LocalFolder";
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { api, ApiError, type GitHubRepo } from '../../api/client';
import { PageHeader, Button } from '../../components/common';

const inputStyle = 'w-full px-3 py-2 border border-slate-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary';
const cardStyle = 'bg-white border border-slate-200 rounded-lg p-6';

function errorMessage(error: unknown) {
  return error instanceof ApiError ? error.message : 'Could not reach the DevMind API. Please retry.';
}

export default function ConnectRepository() {
  const navigate = useNavigate();
  const [localName, setLocalName] = useState('');
  const [repoUrl, setRepoUrl] = useState('');
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [repos, setRepos] = useState<GitHubRepo[]>([]);
  const [query, setQuery] = useState('');
  const [browse, setBrowse] = useState<'idle' | 'loading' | 'disabled' | 'ready' | 'error'>('idle');
  const [browseError, setBrowseError] = useState('');

  async function loadRepos() {
    setBrowse('loading');
    setQuery('');
    try {
      const client = api();
      const { configured } = await client.githubStatus();
      if (!configured) {
        setBrowse('disabled');
        return;
      }
      setRepos(await client.listGithubRepos());
      setBrowse('ready');
    } catch (err) {
      setBrowseError(errorMessage(err));
      setBrowse('error');
    }
  }

  async function create(name: string, url: string | null) {
    setCreating(true);
    setCreateError(null);
    try {
      const project = await api().createProject(name, url);
      navigate(`/projects/${project.id}`);
    } catch (err) {
      setCreateError(errorMessage(err));
    } finally {
      setCreating(false);
    }
  }

  function createFromUrl(input: string) {
    const url = input.trim().replace(/\/$/, '').replace(/\.git$/, '');
    const match = /^https:\/\/github\.com\/([\w-]+)\/([\w.-]+)$/i.exec(url);
    if (!match || ['.', '..'].includes(match[2])) {
      setCreateError('Enter a repository URL in the form https://github.com/owner/repo.');
      return;
    }
    void create(match[2], url);
  }

  const filtered = repos.filter(repo => repo.full_name.toLowerCase().includes(query.trim().toLowerCase()));

  return (
    <div className="p-6 max-w-2xl mx-auto">
      <PageHeader
        title="Create a project"
        subtitle="Choose your source. Then choose a single adapter task, an agent or a workflow."
      />

      {createError && (
        <div role="alert" className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
          {createError}
        </div>
      )}

      <div className="space-y-4">
        <LocalFolder disabled={creating} onImport={async (name, files) => {
          setCreating(true);
          setCreateError(null);
          try {
            const project = await api().createProject(name, null, files);
            navigate(`/projects/${project.id}`);
          } finally {
            setCreating(false);
          }
        }} />
        <section className={cardStyle}>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="font-semibold text-slate-800">Local sample</h2>
            <span className="rounded bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700">Demo data</span>
          </div>
          <p className="text-sm text-slate-500 mb-4">
            Try the agents on DevMind’s built-in Python sample. No GitHub access is required.
          </p>
          <form
            className="flex gap-2 flex-wrap items-end"
            onSubmit={event => {
              event.preventDefault();
              void create(localName.trim() || 'Local sample', null);
            }}
          >
            <label className="block flex-1 min-w-52">
              <span className="block text-sm font-medium text-slate-700 mb-1.5">Project name</span>
              <input value={localName} onChange={e => setLocalName(e.target.value)} maxLength={150}
                placeholder="Local sample" className={inputStyle} />
            </label>
            <Button type="submit" variant="primary" disabled={creating}>Create local project</Button>
          </form>
        </section>

        <section className={cardStyle}>
          <h2 className="font-semibold text-slate-800 mb-1">GitHub repository URL</h2>
          <p className="text-sm text-slate-500 mb-4">
            You can save a repository now. Agents need server access to GitHub to read its files.
          </p>
          <form
            className="flex gap-2 flex-wrap items-end"
            onSubmit={event => { event.preventDefault(); createFromUrl(repoUrl); }}
          >
            <label className="block flex-1 min-w-52">
              <span className="block text-sm font-medium text-slate-700 mb-1.5">Repository URL</span>
              <input type="url" value={repoUrl} onChange={e => setRepoUrl(e.target.value)}
                placeholder="https://github.com/owner/repo" required className={inputStyle} />
            </label>
            <Button type="submit" variant="primary" disabled={creating}>Create from GitHub URL</Button>
          </form>
        </section>

        <section className={cardStyle}>
          <h2 className="font-semibold text-slate-800 mb-1">Browse GitHub</h2>
          <p className="text-sm text-slate-500 mb-4">
            List repositories accessible through the server’s GitHub connection.
          </p>
          <Button onClick={loadRepos} disabled={browse === 'loading' || creating}>
            {browse === 'loading' ? 'Loading…' : browse === 'idle' ? 'Browse repositories' : 'Refresh'}
          </Button>
          {browse === 'disabled' && (
            <p role="status" className="mt-4 p-3 rounded-lg bg-slate-50 text-sm text-slate-600">
              GitHub browsing requires a server token. You can still enter a public URL or import a folder.
            </p>
          )}
          {browse === 'error' && (
            <p role="alert" className="mt-4 text-sm text-red-700">{browseError}</p>
          )}
          {browse === 'ready' && (
            <div className="mt-4 space-y-3">
              {repos.length > 0 && (
                <input type="search" aria-label="Filter repositories" placeholder="Filter repositories"
                  className={inputStyle} value={query} onChange={e => setQuery(e.target.value)} />
              )}
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {!filtered.length && <p role="status" className="text-sm text-slate-500">
                  {repos.length ? 'No repositories match the filter.' : 'No repositories returned by GitHub.'}
                </p>}
                {filtered.map(repo => (
                  <div key={repo.full_name} className="flex items-center gap-3 px-4 py-3 border border-slate-200 rounded-lg">
                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-medium text-slate-800 break-words">{repo.full_name}</div>
                      <div className="text-xs text-slate-500">
                        {[repo.language, repo.default_branch, repo.description].filter(Boolean).join(' · ')}
                      </div>
                    </div>
                    <Button size="sm" disabled={creating}
                      onClick={() => createFromUrl(repo.html_url || `https://github.com/${repo.full_name}`)}>
                      Create project
                    </Button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
