/**
 * Structural types for the nested FinalReport payload.
 *
 * The top-level report shape comes from the generated OpenAPI schema
 * (`FinalReport`); its nested sections are free-form dictionaries in the
 * API, so they are narrowed here into the shapes the backend agents emit.
 */

export interface Finding {
  source: string;
  category: string;
  ruleId?: string;
  explanation?: string;
  file: string;
  line: number;
  severity: string;
  message: string;
}

export interface ReviewComment extends Finding {}

export interface TestSection {
  generated_test_files?: string[];
  passed?: number;
  failed?: number;
  failing_test_names?: string[];
  stdout?: string;
  stderr?: string;
  coverage_percent?: number | null;
}

export interface FixSuggestion {
  file: string;
  patch?: string;
  explanation?: string;
  fixed_content?: string | null;
}

export interface FixesSection {
  fixes?: FixSuggestion[];
  attempts?: number;
  test_results?: unknown;
}

export interface ReadinessItem {
  item: string;
  status: string;
  notes?: string;
}

export interface DevOpsSection {
  ci_workflow_suggestions?: string[];
  dockerfile_observations?: string[];
  deployment_readiness?: ReadinessItem[];
  proposed_pr_comment?: string;
}

export interface ReadmeSection {
  title: string;
  content: string;
}

export interface DocstringSuggestion {
  file: string;
  symbol?: string;
  suggestion?: string;
}

export interface DocumentationSection {
  readme_sections?: ReadmeSection[];
  docstring_suggestions?: DocstringSuggestion[];
  api_notes?: string[];
}

export interface StepUsage {
  step: string;
  agent: string;
  model?: string | null;
  prompt_version?: string | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  latency_ms?: number | null;
}

export interface ReportError {
  step: string;
  message: string;
}

/** Narrow an unknown JSON value to a string list, dropping non-strings. */
export function stringList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is string => typeof item === "string");
}

/** Narrow an unknown JSON value to a record, or an empty object. */
export function record(value: unknown): Record<string, unknown> {
  if (value !== null && typeof value === "object" && !Array.isArray(value)) {
    return value as Record<string, unknown>;
  }
  return {};
}

/** Read a number field that may be missing or mistyped. */
export function numberOr(value: unknown, fallback: number): number {
  return typeof value === "number" && Number.isFinite(value) ? value : fallback;
}

/** Read a string field that may be missing or mistyped. */
export function stringOr(value: unknown, fallback: string): string {
  return typeof value === "string" ? value : fallback;
}

/** Normalize an unknown list of finding-like objects. */
export function asFindings(value: unknown): Finding[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => record(item))
    .map((item) => ({
      source: stringOr(item.source, "Unknown"),
      category: stringOr(item.category, ""),
      ruleId: stringOr(item.rule_id, "") || undefined,
      explanation: stringOr(item.ai_explanation, "") || undefined,
      file: stringOr(item.file, "unknown"),
      line: numberOr(item.line, 1),
      severity: stringOr(item.severity, "medium"),
      message: stringOr(item.message, ""),
    }));
}
