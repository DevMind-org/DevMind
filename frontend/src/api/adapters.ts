import type { AnalysisRun as ApiRun, FinalReport, Project as ApiProject } from "./client";
import { asFindings, numberOr, record, stringList, stringOr } from "./types";
import type {
  AgentNode,
  AgentStatus,
  Issue,
  PipelineStatus,
  Project,
  Severity,
} from "../types";

const SEVERITIES: Severity[] = ["critical", "high", "medium", "low", "info"];

function severityOf(value: unknown): Severity {
  const text = stringOr(value, "medium").toLowerCase();
  return (SEVERITIES as string[]).includes(text) ? (text as Severity) : "medium";
}

/** True for real backend UUIDs (mock projects use ids like `proj-1`). */
export function isRealProjectId(projectId: string | undefined): boolean {
  return !!projectId && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(projectId);
}

function pipelineStatusOf(run: ApiRun | undefined): PipelineStatus {
  if (!run) return "pending";
  switch (run.status) {
    case "completed":
      return "success";
    case "failed":
    case "cancelled":
      return "failed";
    case "running":
    case "pending":
      return "running";
    default:
      return "pending";
  }
}

/** Honest Semgrep aggregates from a report (null when Semgrep did not run). */
export interface SemgrepMetrics {
  available: boolean;
  total: number;
  highCritical: number;
  filesAffected: number;
}

export function reportSemgrepMetrics(report: FinalReport | null): SemgrepMetrics | null {
  if (!report) return null;
  const semgrep = record(report.semgrep);
  if (semgrep.available !== true) return null;
  const findings = Array.isArray(semgrep.findings) ? (semgrep.findings as unknown[]) : [];
  const rows = findings.map((item) => record(item));
  return {
    available: true,
    total: rows.length,
    highCritical: rows.filter((r) => {
      const s = stringOr(r.severity, '').toLowerCase();
      return s === 'high' || s === 'critical';
    }).length,
    filesAffected: new Set(rows.map((r) => stringOr(r.file, ''))).size,
  };
}

/** Pass-rate helper: null when no test ran (never a fake 0%). */
export function reportPassRate(report: FinalReport | null): number | null {
  if (!report) return null;
  const tests = record(report.tests);
  const raw = tests.pass_rate_percent;
  if (typeof raw === 'number' && Number.isFinite(raw)) return raw;
  const passed = numberOr(tests.passed, 0);
  const failed = numberOr(tests.failed, 0);
  const total = passed + failed;
  return total > 0 ? Math.round((passed / total) * 1000) / 10 : null;
}

/** Only expose measurements provided by the backend. */
export function adaptProject(project: ApiProject, lastRun?: ApiRun): Project {
  const count = project.local_paths?.length ?? 0;
  const languages = [...new Set(project.local_paths?.map(p => p.split(".").pop()?.toUpperCase() ?? ""))];
  const repo = project.repo_url ?? (count ? `Local folder · ${count} files` : "local fixture");
  return {
    id: project.id,
    name: project.name,
    repo,
    language: count ? languages.join(", ") : project.repo_url ? "Not detected" : "Python (fixture)",
    framework: count ? "—" : project.repo_url ? "—" : "Sample project",
    lastAnalysis: lastRun ? lastRun.created_at : "never",
    status:
      lastRun?.status === "running" || lastRun?.status === "pending"
        ? "analyzing"
        : "active",
    description: count ? repo : project.repo_url
      ? `Connected repository: ${project.repo_url}`
      : "Local fixture project (no repository URL configured).",
    technologies: count ? languages : project.repo_url ? ["GitHub"] : ["Fixture", "Python"],
    lastCommit: "—",
    pipelineStatus: pipelineStatusOf(lastRun),
  };
}

function categoryOf(category: string, source: string): Issue["category"] {
  switch (category) {
    case "bug": case "security": case "code_quality": case "testing": return category;
    default: return source === "ai" ? "ai_finding" : "uncategorized";
  }
}

/** Keep origin separate from severity and from any optional classification. */
export function reportToIssues(report: FinalReport, projectId: string): Issue[] {
  const analysis = record(report.analysis);
  const findings = asFindings(analysis.findings ?? report.findings);
  return findings.map((finding, index) => ({
    id: `${report.run_id}-finding-${index}`,
    projectId,
    title: finding.message.split("\n")[0]?.slice(0, 90) || "Finding",
    file: finding.file,
    line: finding.line,
    severity: severityOf(finding.severity),
    source: finding.source === "semgrep" ? "Semgrep" : finding.source === "ai" ? "AI analysis" : finding.source,
    ruleId: finding.ruleId,
    aiExplanation: finding.explanation,
    category: categoryOf(finding.category, finding.source),
    description: finding.message,
    createdAt: report.generated_at,
  }));
}

/** Ingest runs for every agent. It is not a new code analysis. */
export function traceGroup(step: string) {
  return step === "code_analysis.ingest_repo" ? "Project input" : step.split(".")[0];
}

const AGENT_ORDER = [
  "Project input",
  "code_analysis",
  "review",
  "test_generation",
  "debug",
  "quality_assessment",
  "devops",
  "documentation",
  "report",
];

function agentStatusOf(status: string): AgentStatus {
  if (status === "completed") return "completed";
  if (status === "failed") return "failed";
  if (status === "running") return "running";
  return "ready";
}

/**
 * Aggregate persisted step statuses into one honest agent status.
 * A later `*.finish: completed` must NOT hide an earlier failed sub-step:
 * failed > running > completed > ready.
 */
export function aggregateAgentStatus(statuses: string[]): AgentStatus {
  const mapped = statuses.map(agentStatusOf);
  if (mapped.includes("failed")) return "failed";
  if (mapped.includes("running")) return "running";
  if (mapped.every((s) => s === "completed") && mapped.length > 0) return "completed";
  if (mapped.includes("completed")) return "completed";
  return "ready";
}

/** Build graph nodes from /runs/{id}/trace rows, one node per pipeline agent. */
export function traceToNodes(
  steps: { agent: string; status: string; model?: string | null; prompt_tokens?: number | null; completion_tokens?: number | null; latency_ms?: number | null }[],
): AgentNode[] {
  const byAgent = new Map<string, AgentNode>();
  const statusesByAgent = new Map<string, string[]>();
  for (const step of steps) {
    const agent = traceGroup(step.agent);
    const existing = byAgent.get(agent);
    const node: AgentNode = existing ?? {
      id: `node-${agent}`,
      name: agent,
      type: "agent",
      status: "ready",
      children: [],
    };
    const list = statusesByAgent.get(agent) ?? [];
    list.push(step.status);
    statusesByAgent.set(agent, list);
    node.status = aggregateAgentStatus(list);
    node.model = step.model ?? node.model;
    if (step.prompt_tokens != null) node.inputTokens = (node.inputTokens ?? 0) + step.prompt_tokens;
    if (step.completion_tokens != null) node.outputTokens = (node.outputTokens ?? 0) + step.completion_tokens;
    if (step.latency_ms != null) node.latency = (node.latency ?? 0) + step.latency_ms / 1000;
    byAgent.set(agent, node);
  }
  const nodes = AGENT_ORDER.filter((agent) => byAgent.has(agent)).map(
    (agent) => byAgent.get(agent) as AgentNode,
  );
  nodes.forEach((node, index) => {
    node.children = index + 1 < nodes.length ? [nodes[index + 1].id] : [];
  });
  return nodes;
}

/** Review comments from a report, adapted to finding shape for display lists. */
export function reportReview(report: FinalReport): {
  verdict: string;
  comments: ReturnType<typeof asFindings>;
  notes: string[];
} {
  const review = record(report.review);
  return {
    verdict: stringOr(review.verdict, "Unavailable"),
    comments: asFindings(review.comments),
    notes: stringList(review.maintainability_notes),
  };
}
