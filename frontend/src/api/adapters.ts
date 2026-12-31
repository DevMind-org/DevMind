import type { AnalysisRun as ApiRun, FinalReport, Project as ApiProject } from "./client";
import { asFindings, numberOr, record, stringList, stringOr } from "./types";
import type {
  AgentNode,
  AgentStatus,
  Issue,
  LLMOpsRun,
  PipelineStatus,
  Project as MockProject,
  Severity,
  TestRun,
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

/** Adapt a real API project (+ its latest run, if any) to the mock Project shape. */
export function adaptProject(project: ApiProject, lastRun?: ApiRun): MockProject {
  const repo = project.repo_url ?? "local fixture";
  return {
    id: project.id,
    name: project.name,
    repo,
    language: project.repo_url ? "GitHub repo" : "Python (fixture)",
    framework: project.repo_url ? "—" : "Sample project",
    branch: "main",
    quality: 0,
    coverage: 0,
    securityFindings: 0,
    lastAnalysis: lastRun ? lastRun.created_at : "never",
    status:
      lastRun?.status === "running" || lastRun?.status === "pending"
        ? "analyzing"
        : "active",
    description: project.repo_url
      ? `Connected repository: ${project.repo_url}`
      : "Local fixture project (no repository URL configured).",
    technologies: project.repo_url ? ["GitHub"] : ["Fixture", "Python"],
    lastCommit: "—",
    pipelineStatus: pipelineStatusOf(lastRun),
  };
}

/** Adapt report findings to mock Issue cards. */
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
    source: "AI Analysis",
    status: "open",
    category: "ai_finding",
    description: finding.message,
    aiExplanation: finding.message,
    createdAt: report.generated_at ?? new Date().toISOString(),
  }));
}

/** Adapt a report's test section to a mock TestRun. */
export function reportToTestRuns(report: FinalReport, projectId: string): TestRun[] {
  const tests = record(report.tests);
  const passed = numberOr(tests.passed, 0);
  const failed = numberOr(tests.failed, 0);
  return [
    {
      id: report.run_id,
      projectId,
      name: "Pipeline tests (Docker sandbox)",
      status: failed > 0 ? "failed" : passed > 0 ? "passed" : "pending",
      totalTests: passed + failed,
      passed,
      failed,
      skipped: 0,
      coverage: numberOr(tests.coverage_percent, 0),
      duration: "—",
      environment: "Docker Sandbox",
      command: "python -m pytest -q",
      timestamp: report.generated_at ?? new Date().toISOString(),
      aiGenerated: true,
      logs: [stringOr(tests.stdout, ""), stringOr(tests.stderr, "")].filter(Boolean),
      failedTests: stringList(tests.failing_test_names).map((name) => ({
        name,
        file: name.split("::")[0] ?? name,
        error: "Failed in sandbox run (see report).",
      })),
    },
  ];
}

/** Adapt per-step usage (tokens/latency) to mock LLMOps rows. */
export function reportToLLMOpsRuns(report: FinalReport): LLMOpsRun[] {
  const usage = Array.isArray(report.step_usage) ? report.step_usage : [];
  return usage.map((step, index) => ({
    id: `${report.run_id}-${step.agent}-${index}`,
    agentType: step.agent,
    model: step.model ?? "",
    promptVersion: step.prompt_version ?? "",
    inputTokens: step.prompt_tokens ?? 0,
    outputTokens: step.completion_tokens ?? 0,
    ttft: 0,
    latency: (step.latency_ms ?? 0) / 1000,
    toolCalls: 0,
    status: "success",
    timestamp: report.generated_at ?? new Date().toISOString(),
    cost: 0,
  }));
}

const AGENT_ORDER = [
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
    const agent = step.agent.split(".")[0];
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
    node.inputTokens = (node.inputTokens ?? 0) + (step.prompt_tokens ?? 0);
    node.outputTokens = (node.outputTokens ?? 0) + (step.completion_tokens ?? 0);
    node.latency = (node.latency ?? 0) + (step.latency_ms ?? 0) / 1000;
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
    verdict: stringOr(review.verdict, "comment"),
    comments: asFindings(review.comments),
    notes: stringList(review.maintainability_notes),
  };
}
