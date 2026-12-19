import { useEffect, useState } from "react";

import { api, type AnalysisRun as ApiRun, type FinalReport } from "./client";
import { adaptProject, isRealProjectId } from "./adapters";
import { mockProjects } from "../data/mock/projects";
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
    projects: mockProjects,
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
        if (!cancelled) setState({ projects: mockProjects, isReal: false, loading: false });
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
  return (
    projects.find((p) => p.id === projectId) ??
    mockProjects.find((p) => p.id === projectId)
  );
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

/** Latest completed report for a real project (null for mock projects/no runs). */
export function useLastReport(projectId: string | undefined): LastReportState {
  const [state, setState] = useState<LastReportState>({ report: null, runId: null, loading: true });

  useEffect(() => {
    let cancelled = false;
    (async () => {
      if (!isRealProjectId(projectId)) {
        if (!cancelled) setState({ report: null, runId: null, loading: false });
        return;
      }
      try {
        const client = api();
        const runs = await client.listRuns(projectId);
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
  }, [projectId]);

  return state;
}
