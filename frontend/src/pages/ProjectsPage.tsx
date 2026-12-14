import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";

import type { AnalysisRun, ApiClient, Project } from "../api/client";
import { EmptyState, ErrorBox, formatDate, statusClass } from "../components/ui";

interface ProjectsPageProps {
  client: ApiClient;
  onOpenRun: (runId: string) => void;
  onOpenReport: (runId: string) => void;
}

export function ProjectsPage({ client, onOpenRun, onOpenReport }: ProjectsPageProps) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [runs, setRuns] = useState<AnalysisRun[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [repoUrl, setRepoUrl] = useState("");
  const [busyProject, setBusyProject] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [projectData, runData] = await Promise.all([
        client.listProjects(),
        client.listRuns(),
      ]);
      setProjects(projectData);
      setRuns(runData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load projects");
    }
  }, [client]);

  useEffect(() => {
    void load();
  }, [load]);

  async function createProject(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await client.createProject(name.trim(), repoUrl.trim() || null);
      setName("");
      setRepoUrl("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create project");
    }
  }

  async function startRun(project: Project) {
    setBusyProject(project.id);
    setError(null);
    try {
      const run = await client.createRun(project.id);
      onOpenRun(run.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start run");
      setBusyProject(null);
    }
  }

  const runsByProject = new Map<string, AnalysisRun[]>();
  for (const run of runs) {
    const list = runsByProject.get(run.project_id) ?? [];
    list.push(run);
    runsByProject.set(run.project_id, list);
  }

  return (
    <main>
      <h1>Projects</h1>
      {error && <ErrorBox message={error} />}
      <form className="card row-form" onSubmit={createProject}>
        <label>
          Name
          <input
            required
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="My repository"
          />
        </label>
        <label>
          Repository URL (optional)
          <input
            value={repoUrl}
            onChange={(event) => setRepoUrl(event.target.value)}
            placeholder="https://github.com/owner/repo"
          />
        </label>
        <button type="submit" className="primary">
          Create project
        </button>
      </form>

      {projects.length === 0 ? (
        <EmptyState>No projects yet. Create one above to start a run.</EmptyState>
      ) : (
        projects.map((project) => (
          <section className="card" key={project.id}>
            <div className="row space-between">
              <div>
                <h2>{project.name}</h2>
                <p className="muted">
                  {project.repo_url ?? "No repository URL (fixture mode)"} · created{" "}
                  {formatDate(project.created_at)}
                </p>
              </div>
              <button
                type="button"
                className="primary"
                disabled={busyProject === project.id}
                onClick={() => void startRun(project)}
              >
                {busyProject === project.id ? "Starting…" : "New run"}
              </button>
            </div>
            {(runsByProject.get(project.id) ?? []).length === 0 ? (
              <EmptyState>No runs yet for this project.</EmptyState>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>Run</th>
                    <th>Status</th>
                    <th>Created</th>
                    <th>Finished</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {(runsByProject.get(project.id) ?? []).map((run) => (
                    <tr key={run.id}>
                      <td className="mono">{run.id.slice(0, 8)}…</td>
                      <td>
                        <span className={`badge ${statusClass(run.status)}`}>{run.status}</span>
                      </td>
                      <td>{formatDate(run.created_at)}</td>
                      <td>{formatDate(run.finished_at)}</td>
                      <td className="actions">
                        <button type="button" onClick={() => onOpenRun(run.id)}>
                          Details
                        </button>
                        <button type="button" onClick={() => onOpenReport(run.id)}>
                          Report
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        ))
      )}
    </main>
  );
}
