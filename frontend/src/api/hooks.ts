import { useEffect, useState } from "react";

import { useSearchParams } from "react-router";
import { api, type AnalysisRun as ApiRun, type FinalReport, type TargetAgent } from "./client";
import { adaptProject, isRealProjectId } from "./adapters";
// (mock projects removed during audit wave 2: API-only, honest empties)
import type { Project as MockProject } from "../types";

export interface ProjectsState {
  projects: MockProject[];
  /** True when the list comes from the real API, false when mock data is used. */
  isReal: boolean;
  loading: boolean;
}

/** Real projects (adapted) when the API answers, mock projects otherwise. */
export function useProjects(): ProjectsState {
  const [state, setState] = useState<ProjectsState>({
    projects: [],
    isReal: false,
    loading: true,
  });

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const client = api();
        const [projects, runs] = await Promise.all([
          client.listProjects(),
          client.listRuns(),
        ]);
        if (cancelled) return;
        if (projects.length === 0) {
          setState({ projects: [], isReal: true, loading: false });
          return;
        }
        const lastRunByProject = new Map<string, ApiRun>();
        for (const run of runs) {
          if (!lastRunByProject.has(run.project_id)) lastRunByProject.set(run.project_id, run);
        }
        setState({
          projects: projects.map((p) => adaptProject(p, lastRunByProject.get(p.id))),
          isReal: true,
          loading: false,
        });
      } catch {
        if (!cancelled) setState({ projects: [], isReal: false, loading: false });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}

/** Find one project (real or mock) by id from the hybrid list. */
export function findProject(projects: MockProject[], projectId: string | undefined): MockProject | undefined {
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
