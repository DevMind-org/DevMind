import { useCallback, useEffect, useState } from "react";

import { ApiError, type ApiClient, type FinalReport } from "../api/client";
import {
  asFindings,
  numberOr,
  record,
  stringList,
  stringOr,
  type DevOpsSection,
  type DocumentationSection,
  type FixesSection,
  type TestSection,
} from "../api/types";
import { EmptyState, ErrorBox, Loading, Section, statusClass } from "../components/ui";

interface ReportPageProps {
  client: ApiClient;
  runId: string;
  onOpenRun: (runId: string) => void;
}

function FindingsTable({ findings }: { findings: ReturnType<typeof asFindings> }) {
  if (findings.length === 0) return <EmptyState>No findings.</EmptyState>;
  return (
    <table>
      <thead>
        <tr>
          <th>File</th>
          <th>Line</th>
          <th>Severity</th>
          <th>Message</th>
        </tr>
      </thead>
      <tbody>
        {findings.map((finding, index) => (
          <tr key={index}>
            <td className="mono">{finding.file}</td>
            <td>{finding.line}</td>
            <td>
              <span className={`badge ${statusClass(finding.severity === "low" ? "completed" : finding.severity === "medium" ? "approval_required" : "failed")}`}>
                {finding.severity}
              </span>
            </td>
            <td>{finding.message}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function ReportPage({ client, runId, onOpenRun }: ReportPageProps) {
  const [report, setReport] = useState<FinalReport | null>(null);
  const [notReady, setNotReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [markdown, setMarkdown] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const data = await client.getReport(runId);
      setReport(data);
      setNotReady(false);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setNotReady(true);
        return;
      }
      setError(err instanceof Error ? err.message : "Failed to load report");
    }
  }, [client, runId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function loadMarkdown() {
    setError(null);
    try {
      setMarkdown(await client.getReportMarkdown(runId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Markdown export failed");
    }
  }

  if (error) {
    return (
      <main>
        <h1>Report</h1>
        <ErrorBox message={error} />
      </main>
    );
  }
  if (notReady) {
    return (
      <main>
        <h1>Report</h1>
        <EmptyState>
          No report yet — the run has not finished.{" "}
          <button type="button" onClick={() => onOpenRun(runId)}>
            Back to run
          </button>
        </EmptyState>
      </main>
    );
  }
  if (!report) {
    return (
      <main>
        <Loading label="Loading report…" />
      </main>
    );
  }

  const analysis = record(report.analysis);
  const findings = asFindings(analysis.findings ?? report.findings);
  const review = record(report.review);
  const reviewComments = asFindings(review.comments);
  const tests = record(report.tests) as TestSection;
  const fixes = record(report.fixes) as unknown as FixesSection;
  const quality = record(report.quality_gate);
  const devops = record(report.devops) as unknown as DevOpsSection;
  const documentation = record(report.documentation) as unknown as DocumentationSection;
  const stepUsage = Array.isArray(report.step_usage) ? report.step_usage : [];
  const errors = Array.isArray(report.errors) ? report.errors : [];

  return (
    <main>
      <div className="row space-between">
        <h1>Report</h1>
        <span className={`badge large ${statusClass(report.status)}`}>{report.status}</span>
      </div>
      <p className="muted mono">Run {report.run_id}</p>
      <p>{report.summary}</p>
      <div className="row">
        <button type="button" onClick={() => onOpenRun(runId)}>
          Run details
        </button>
        <button type="button" onClick={() => void loadMarkdown()}>
          Markdown export
        </button>
        <button type="button" onClick={() => void load()}>
          Reload
        </button>
      </div>

      {markdown && (
        <Section title="Markdown export">
          <pre className="code-block">{markdown}</pre>
        </Section>
      )}

      <Section title="Code analysis">
        <p>{stringOr(analysis.summary, "No analysis summary.")}</p>
        <FindingsTable findings={findings} />
        {stringList(analysis.complexity_notes).length > 0 && (
          <>
            <h3>Complexity notes</h3>
            <ul>
              {stringList(analysis.complexity_notes).map((note, index) => (
                <li key={index}>{note}</li>
              ))}
            </ul>
          </>
        )}
      </Section>

      <Section title="Review">
        <p>
          Verdict: <strong>{stringOr(review.verdict, "not run")}</strong>
        </p>
        <FindingsTable findings={reviewComments} />
        {stringList(review.maintainability_notes).length > 0 && (
          <>
            <h3>Maintainability notes</h3>
            <ul>
              {stringList(review.maintainability_notes).map((note, index) => (
                <li key={index}>{note}</li>
              ))}
            </ul>
          </>
        )}
      </Section>

      <Section title="Generated tests">
        <p>
          Passed: <strong>{numberOr(tests.passed, 0)}</strong> · Failed:{" "}
          <strong>{numberOr(tests.failed, 0)}</strong> · Coverage:{" "}
          {tests.coverage_percent == null ? "n/a" : `${tests.coverage_percent}%`}
        </p>
        {stringList(tests.generated_test_files).length > 0 && (
          <p className="mono">Files: {stringList(tests.generated_test_files).join(", ")}</p>
        )}
        {stringList(tests.failing_test_names).length > 0 && (
          <>
            <h3>Failing tests</h3>
            <ul className="mono">
              {stringList(tests.failing_test_names).map((name, index) => (
                <li key={index}>{name}</li>
              ))}
            </ul>
          </>
        )}
        {tests.stdout && <pre className="code-block">{tests.stdout}</pre>}
        {tests.stderr && <pre className="code-block">{tests.stderr}</pre>}
      </Section>

      <Section title="Fix suggestions">
        {(fixes.fixes ?? []).length === 0 ? (
          <EmptyState>No fix suggestions (debug runs only when tests fail).</EmptyState>
        ) : (
          <ul>
            {(fixes.fixes ?? []).map((fix, index) => (
              <li key={index}>
                <span className="mono">{fix.file}</span> — {fix.explanation}
                {fix.patch && (
                  <details>
                    <summary>Patch</summary>
                    <pre className="code-block">{fix.patch}</pre>
                  </details>
                )}
                {fix.fixed_content && (
                  <details>
                    <summary>Proposed file content</summary>
                    <pre className="code-block">{fix.fixed_content}</pre>
                  </details>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="Quality gate (SonarQube)">
        <pre className="code-block">{JSON.stringify(quality, null, 2)}</pre>
      </Section>

      <Section title="DevOps recommendations">
        {stringList(devops.ci_workflow_suggestions).length > 0 && (
          <>
            <h3>CI suggestions</h3>
            <ul>
              {stringList(devops.ci_workflow_suggestions).map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          </>
        )}
        {stringList(devops.dockerfile_observations).length > 0 && (
          <>
            <h3>Dockerfile observations</h3>
            <ul>
              {stringList(devops.dockerfile_observations).map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          </>
        )}
        {(devops.deployment_readiness ?? []).length > 0 && (
          <table>
            <thead>
              <tr>
                <th>Item</th>
                <th>Status</th>
                <th>Notes</th>
              </tr>
            </thead>
            <tbody>
              {(devops.deployment_readiness ?? []).map((item, index) => (
                <tr key={index}>
                  <td>{item.item}</td>
                  <td>
                    <span className={`badge ${statusClass(item.status === "ok" ? "completed" : item.status === "partial" ? "approval_required" : "failed")}`}>
                      {item.status}
                    </span>
                  </td>
                  <td>{item.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {devops.proposed_pr_comment && (
          <>
            <h3>Proposed PR comment</h3>
            <pre className="code-block">{devops.proposed_pr_comment}</pre>
          </>
        )}
      </Section>

      <Section title="Documentation suggestions">
        {(documentation.readme_sections ?? []).map((section, index) => (
          <div key={index}>
            <h3>{section.title}</h3>
            <p>{section.content}</p>
          </div>
        ))}
        {(documentation.docstring_suggestions ?? []).length > 0 && (
          <>
            <h3>Docstring suggestions</h3>
            <ul>
              {(documentation.docstring_suggestions ?? []).map((item, index) => (
                <li key={index}>
                  <span className="mono">{item.file}</span>
                  {item.symbol ? ` (${item.symbol})` : ""} — {item.suggestion}
                </li>
              ))}
            </ul>
          </>
        )}
        {stringList(documentation.api_notes).length > 0 && (
          <>
            <h3>API notes</h3>
            <ul>
              {stringList(documentation.api_notes).map((note, index) => (
                <li key={index}>{note}</li>
              ))}
            </ul>
          </>
        )}
        {(documentation.readme_sections ?? []).length === 0 &&
          (documentation.docstring_suggestions ?? []).length === 0 &&
          stringList(documentation.api_notes).length === 0 && (
            <EmptyState>No documentation suggestions in this report.</EmptyState>
          )}
      </Section>

      <Section title="Step usage">
        {stepUsage.length === 0 ? (
          <EmptyState>No per-step usage recorded.</EmptyState>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Agent</th>
                <th>Model</th>
                <th>Prompt version</th>
                <th>Tokens</th>
                <th>Latency</th>
              </tr>
            </thead>
            <tbody>
              {stepUsage.map((usage, index) => (
                <tr key={index}>
                  <td>{usage.agent}</td>
                  <td className="mono">{usage.model ?? "—"}</td>
                  <td className="mono">{usage.prompt_version ?? "—"}</td>
                  <td>
                    {usage.prompt_tokens ?? 0} + {usage.completion_tokens ?? 0}
                  </td>
                  <td>{usage.latency_ms ?? 0} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>

      {errors.length > 0 && (
        <Section title="Errors">
          <ul>
            {errors.map((item, index) => {
              const entry = record(item);
              return (
                <li key={index}>
                  <span className="mono">{stringOr(entry.step, "unknown")}</span>:{" "}
                  {stringOr(entry.message, "")}
                </li>
              );
            })}
          </ul>
        </Section>
      )}
    </main>
  );
}
