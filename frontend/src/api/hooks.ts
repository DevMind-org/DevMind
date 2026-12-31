import { useEffect, useState } from "react";

import { useSearchParams } from "react-router";
import { api, getStoredToken, type AnalysisRun as ApiRun, type FinalReport, type TargetAgent } from "./client";
import { adaptProject, isRealProjectId } from "./adapters";
import type { Project } from "../types";

export interface ProjectsState {
  projects: Project[];
  runs: ApiRun[];
  error: string | null;
  isReal: boolean;
  loading: boolean;
}

// The sidebar, breadcrumbs and active page mount together. Share only in-flight requests.
const initialProjects: ProjectsState = { projects: [], runs: [], isReal: false, loading: true, error: null };
const requests = new Map<string, Promise<ProjectsState>>();

function loadProjects() {
  const key = getStoredToken() ?? "";
  const current = requests.get(key);
  if (current) return current;
  const client = api();
  const request = Promise.all([client.listProjects(), client.listRuns()]).then(([projects, runs]) => {
    const latest = new Map<string, ApiRun>();
    for (const run of runs) {
      if (!latest.has(run.project_id)) latest.set(run.project_id, run);
    }
    return { projects: projects.map(p => adaptProject(p, latest.get(p.id))),
      runs, isReal: true, loading: false, error: null };
  }).finally(() => {
    if (requests.get(key) === request) requests.delete(key);
  });
  requests.set(key, request);
  return request;
}

export function useProjects(): ProjectsState {
  const [state, setState] = useState<ProjectsState>(initialProjects);
  const [version, refresh] = useState(0);
  useEffect(() => {
    const invalidate = () => {
      requests.clear();
      refresh(n => n + 1);
    };
    window.addEventListener("devmind:projects", invalidate);
    return () => window.removeEventListener("devmind:projects", invalidate);
  }, []);
  useEffect(() => {
    let cancelled = false;
    loadProjects().then(data => {
      if (!cancelled) setState(data);
    }).catch(() => {
      if (!cancelled) setState({ ...initialProjects, loading: false, error: "Could not load projects and runs. Please retry." });
    });
    return () => { cancelled = true; };
  }, [version]);
  return state;
}

export function findProject(projects: Project[], projectId: string | undefined): Project | undefined {
  if (!projectId) return undefined;
  return projects.find((p) => p.id === projectId);
}

export interface LastReportState {
  report: FinalReport | null;
  runId: string | null;
  loading: boolean;
}

/** Latest completed report across all projects (for global pages like LLMOps). */
export function useLatestReportAny(): LastReportState {
  const [state, setState] = useState<LastReportState>({ report: null, runId: null, loading: true });
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const client = api();
        const runs = await client.listRuns();
        const done = runs.find((r) => r.status === "completed" && r.report);
        if (!done) {
          if (!cancelled) setState({ report: null, runId: null, loading: false });
          return;
        }
        const report = await client.getReport(done.id);
        if (!cancelled) setState({ report, runId: done.id, loading: false });
      } catch {
        if (!cancelled) setState({ report: null, runId: null, loading: false });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);
  return state;
}

interface OutputState {
  key: string;
  reports: FinalReport[];
  loading: boolean;
  error: string | null;
}

export function useAgentReports(projectId: string | undefined, agent?: TargetAgent, runId?: string, limit = 50) {
  const key = JSON.stringify([projectId, agent, runId, limit]);
  const pending = { key, reports: [], loading: true, error: null };
  const [state, setState] = useState<OutputState>(pending);

  useEffect(() => {
    let cancelled = false;
    if (!projectId || !isRealProjectId(projectId) || (runId !== undefined && !isRealProjectId(runId))) {
      setState({ key, reports: [], loading: false, error: "Invalid project or run ID." });
      return;
    }
    setState({ key, reports: [], loading: true, error: null });
    api().outputs(projectId, agent, runId, limit).then(rows => {
      if (cancelled) return;
      const reports = rows.flatMap(row => {
        if (row.project_id !== projectId || (runId && row.id !== runId) ||
            row.status !== "completed" || !row.report) return [];
        // Older reports may not include IDs. Always use the persisted row identity.
        return [{ ...row.report, project_id: projectId, run_id: row.id,
          generated_at: row.report.generated_at ?? row.finished_at ?? row.created_at } as FinalReport];
      });
      setState({ key, reports, loading: false, error: null });
    }).catch(() => {
      if (!cancelled) setState({ key, reports: [], loading: false, error: "Could not load project reports." });
    });
    return () => { cancelled = true; };
  }, [key, projectId, agent, runId, limit]);

  return state.key === key ? state : pending;
}

export function useLastReport(projectId: string | undefined, agent?: TargetAgent) {
  const [query] = useSearchParams();
  const requested = query.get("run") ?? undefined;
  const { reports, loading, error } = useAgentReports(projectId, agent, requested, agent ? 1 : 50);
  const report = reports[0] ?? null;
  return { report, runId: report?.run_id ?? null, loading, error };
}
