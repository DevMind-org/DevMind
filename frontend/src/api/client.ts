import type { components } from "./schema";

/**
 * Typed API client. Entity types come from the OpenAPI schema generated into
 * `./schema.d.ts` (regenerate with `npm run gen:api`).
 */
export type Schemas = components["schemas"];
export type Project = Schemas["ProjectResponse"];
export type AnalysisRun = Schemas["AnalysisRunResponse"];
export type Approval = Schemas["ApprovalResponse"];
export type AuditLog = Schemas["AuditLogResponse"];
export type FinalReport = Schemas["FinalReport"];
export type AgentStep = Schemas["AgentStepResponse"];
export type GitHubRepo = Schemas["GitHubRepoResponse"];
export type TargetAgent = NonNullable<Schemas["AnalysisRunCreate"]["target_agent"]>;

/** Token storage shared by the app shell, pages and hooks. */
export const TOKEN_KEY = "access_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function storeToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearStoredToken(): void {
  localStorage.removeItem(TOKEN_KEY);
  window.dispatchEvent(new Event("devmind:session-ended"));
}

/** Convenience client bound to the stored token. */
export function api(): ApiClient {
  return new ApiClient(getStoredToken());
}

export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function parseError(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (body !== null && typeof body === "object") {
      const detail = (body as { detail?: unknown }).detail;
      if (typeof detail === "string") return detail;
      if (Array.isArray(detail)) {
        return detail
          .map((item) =>
            item !== null && typeof item === "object"
              ? String((item as { msg?: unknown }).msg ?? "Validation error")
              : "Validation error",
          )
          .join("; ");
      }
    }
  } catch {
    // Fall through to the status-based message below.
  }
  return `Request failed (${response.status})`;
}

export class ApiClient {
  readonly #token: string | null;

  constructor(token: string | null) {
    this.#token = token;
  }

  async #request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    if (init.body !== undefined) headers.set("Content-Type", "application/json");
    if (this.#token) headers.set("Authorization", `Bearer ${this.#token}`);
    const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
    if (response.status === 401 && this.#token && this.#token === getStoredToken()) clearStoredToken();
    if (!response.ok) {
      throw new ApiError(response.status, await parseError(response));
    }
    return (await response.json()) as T;
  }

  async #requestText(path: string): Promise<string> {
    const headers = new Headers();
    if (this.#token) headers.set("Authorization", `Bearer ${this.#token}`);
    const response = await fetch(`${API_BASE_URL}${path}`, { headers });
    if (!response.ok) {
      throw new ApiError(response.status, await parseError(response));
    }
    return response.text();
  }

  // -- Auth ---------------------------------------------------------------
  me(): Promise<Schemas["UserResponse"]> {
    return this.#request("/auth/me");
  }

  register(email: string, password: string): Promise<Schemas["UserResponse"]> {
    return this.#request<Schemas["UserResponse"]>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  }

  async login(email: string, password: string): Promise<string> {
    const data = await this.#request<Schemas["TokenResponse"]>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    return data.access_token;
  }

  // -- Projects -----------------------------------------------------------
  listProjects(): Promise<Project[]> {
    return this.#request<Project[]>("/projects");
  }

  async createProject(name: string, repoUrl: string | null, localFiles?: Schemas["LocalFile"][]): Promise<Project> {
    const project = await this.#request<Project>("/projects", {
      method: "POST",
      body: JSON.stringify({ name, repo_url: repoUrl || null, local_files: localFiles }),
    });
    window.dispatchEvent(new Event("devmind:projects"));
    return project;
  }

  async deleteProject(projectId: string): Promise<void> {
    const headers = new Headers();
    if (this.#token) headers.set("Authorization", `Bearer ${this.#token}`);
    const response = await fetch(`${API_BASE_URL}/projects/${projectId}`, {
      method: "DELETE",
      headers,
    });
    if (!response.ok) {
      throw new ApiError(response.status, await parseError(response));
    }
    window.dispatchEvent(new Event("devmind:projects"));
  }

  // -- GitHub (MCP, read-only) --------------------------------------------
  githubStatus(): Promise<Schemas["GitHubStatus"]> {
    return this.#request("/github/status");
  }

  listGithubRepos(query = "user:@me"): Promise<GitHubRepo[]> {
    return this.#request<GitHubRepo[]>(`/github/repos?query=${encodeURIComponent(query)}`);
  }

  // -- Runs ---------------------------------------------------------------
  startAdapterTask(projectId: string, task: Schemas["AdapterTask"]): Promise<AnalysisRun> {
    return this.#request<AnalysisRun>("/runs", {
      method: "POST",
      body: JSON.stringify({project_id: projectId, engine: "adapter", adapter_task: task}),
    });
  }

  listRuns(projectId?: string): Promise<AnalysisRun[]> {
    const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    return this.#request<AnalysisRun[]>(`/runs${query}`);
  }

  outputs(projectId: string, agent?: TargetAgent, runId?: string, limit = 50): Promise<AnalysisRun[]> {
    const query = new URLSearchParams({ project_id: projectId, limit: String(limit) });
    if (agent) query.set("output_agent", agent);
    if (runId) query.set("run_id", runId);
    return this.#request("/runs?" + query);
  }

  promptOptions(): Promise<Record<TargetAgent, Record<string,string>>> {
    return this.#request("/runs/prompt-options");
  }

  createRun(projectId: string, targetAgent: TargetAgent, promptOption: string, handoffs: Partial<Record<TargetAgent, string>>): Promise<AnalysisRun> {
    return this.#request<AnalysisRun>("/runs", {
      method: "POST",
      body: JSON.stringify({
        project_id: projectId,
        target_agent: targetAgent, prompt_option: promptOption, input_handoffs: handoffs,
      }),
    });
  }

  startWorkspace(projectId: string, agent: TargetAgent | "", preview: boolean, handoffs: Partial<Record<TargetAgent, string>>, route: string): Promise<AnalysisRun> {
    return this.#request<AnalysisRun>("/runs", {method:"POST", body: JSON.stringify({
      project_id: projectId, target_agent:agent || null, engine:"adapter", preview:!agent && preview,
      test_route:route, input_handoffs:agent ? handoffs : null,
    })});
  }

  getRun(runId: string): Promise<AnalysisRun> {
    return this.#request<AnalysisRun>(`/runs/${runId}`);
  }

  getReport(runId: string): Promise<FinalReport> {
    return this.#request<FinalReport>(`/runs/${runId}/report`);
  }

  getTrace(runId: string): Promise<AgentStep[]> {
    return this.#request<AgentStep[]>(`/runs/${runId}/trace`);
  }

  getReportMarkdown(runId: string): Promise<string> {
    return this.#requestText(`/runs/${runId}/report.md`);
  }

  cancelRun(runId: string): Promise<AnalysisRun> {
    return this.#request<AnalysisRun>(`/runs/${runId}/cancel`, { method: "POST" });
  }

  runEventsUrl(runId: string): string {
    const wsBase = API_BASE_URL.replace(/^http/, "ws");
    const token = this.#token ? `?access_token=${encodeURIComponent(this.#token)}` : "";
    return `${wsBase}/runs/${runId}/events${token}`;
  }

  // -- Approvals ----------------------------------------------------------
  listApprovals(): Promise<Approval[]> {
    return this.#request<Approval[]>("/approvals");
  }

  approve(approvalId: string): Promise<Approval> {
    return this.#request<Approval>(`/approvals/${approvalId}/approve`, {
      method: "POST",
    });
  }

  reject(approvalId: string): Promise<Approval> {
    return this.#request<Approval>(`/approvals/${approvalId}/reject`, {
      method: "POST",
    });
  }

  // -- Audit --------------------------------------------------------------
  listAudit(runId?: string, limit = 200): Promise<AuditLog[]> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (runId) params.set("run_id", runId);
    return this.#request<AuditLog[]>(`/audit?${params.toString()}`);
  }
}
