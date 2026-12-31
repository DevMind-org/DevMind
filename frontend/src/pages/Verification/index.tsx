import { ReportSections, ResultView } from "../../components/ResultView";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";
import {
  api,
  type AnalysisRun,
  type AgentStep,
  type Project,
  type TargetAgent,
} from "../../api/client";

const agents: Record<TargetAgent, string> = {
  code_analysis: "Analysis",
  review: "Review",
  test_generation: "Tests",
  debug: "Debug",
  quality: "Quality",
  documentation: "Documentation",
  devops: "DevOps",
};
const choices = Object.keys(agents) as TargetAgent[];
const inputs: Record<TargetAgent, TargetAgent[]> = {
  code_analysis: [],
  review: ["code_analysis"],
  test_generation: ["code_analysis", "review"],
  debug: ["test_generation"],
  quality: ["code_analysis", "test_generation"],
  documentation: ["code_analysis", "review", "test_generation", "quality"],
  devops: ["code_analysis", "review", "test_generation", "quality"],
};
const panel = "rounded-xl border border-slate-200 bg-white p-5 shadow-sm";
const button =
  "rounded-lg bg-sky-700 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50 hover:bg-sky-800";
const field =
  "mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900";
type Counts = {
  status: string;
  passed?: number;
  failed?: number;
  coverage?: number;
  errors?: number;
  skipped?: number;
  collection_errors?: number;
};
type Usage = {
  step: string;
  status: string;
  latency_ms: number;
  prompt_tokens?: number;
  completion_tokens?: number;
  telemetry?: { adapter_sha256?: string; truncated?: boolean };
};
type Result = {
  adapter_task?: {
    key: string;
    file?: string;
    output: unknown;
    parameters: unknown;
    warnings?: string[];
  };
  engine: string;
  summary: string;
  status: string;
  paths: string[];
  revision: string;
  source: string;
  approval_id: string;
  tests: {
    before?: Counts;
    after?: Counts;
    contract_original?: Counts;
    model_submitted?: boolean;
    model_executed?: boolean;
    model_cases?: { passed: number; failed: number };
    normalization?: string;
  };
  fixes: { rerun?: Counts; contract_rerun?: Counts };
  step_usage: Usage[];
  quality_gate: { status: string };
  deployment?: { status: string };
  errors: { step: string; message: string }[];
};

function Score({ title, value }: { title: string; value?: Counts }) {
  return (
    <section className="rounded-lg bg-slate-50 p-4">
      <div className="flex items-center justify-between text-sm font-semibold">
        {title}
        <span
          className={
            value?.status === "pass" ? "text-emerald-700" : "text-amber-700"
          }
        >
          {value?.status ?? "—"}
        </span>
      </div>
      <div className="my-2 flex items-baseline gap-2">
        <strong className="text-2xl">
          {value?.coverage == null ? "—" : value.coverage + "%"}
        </strong>
        <span className="text-xs text-slate-500">line coverage</span>
      </div>
      <div className="mb-3 h-1.5 rounded bg-slate-200">
        <div
          className="h-full rounded bg-sky-600"
          style={{ width: (value?.coverage ?? 0) + "%" }}
        />
      </div>
      <p className="text-xs text-slate-600">
        {value?.passed ?? "—"} passed · {value?.failed ?? "—"} failed ·{" "}
        {value?.skipped ?? "—"} skipped
      </p>
      {value && (
        <p className="mt-1 text-xs text-slate-500">
          {value.errors ?? "—"} errors · {value.collection_errors ?? "—"}{" "}
          collection errors
        </p>
      )}
    </section>
  );
}

export default function Verification() {
  const [query, setQuery] = useSearchParams();
  const [projects, setProjects] = useState<Project[]>([]);
  const [runs, setRuns] = useState<AnalysisRun[]>([]);
  const [steps, setSteps] = useState<AgentStep[]>([]);
  const [target, choose] = useState<TargetAgent | "">("");
  const [sources, link] = useState<Partial<Record<TargetAgent, string>>>({});
  const [preview, enable] = useState(true);
  const [route, model] = useState("t2");
  const [error, warn] = useState("");
  const [busy, setBusy] = useState(false);
  const project =
    projects.find((p) => p.id === query.get("project")) ?? projects[0];
  const projectId = project?.id;
  const requested = query.get("run");
  const run = requested ? runs.find((r) => r.id === requested) : runs[0];
  const report = (
    run?.report?.engine === "adapter" ? run.report : null
  ) as Result | null;
  const taskMode =
    query.get("mode") === "task" || !!(query.get("run") && run?.adapter_key);
  const task = report?.adapter_task;
  const active = run?.status === "pending" || run?.status === "running";
  const fail = (e: unknown) => warn(e instanceof Error ? e.message : String(e));
  useEffect(() => {
    api().listProjects().then(setProjects).catch(fail);
  }, []);
  useEffect(() => {
    if (!projectId) return;
    let live = true;
    const refresh = () =>
      api()
        .listRuns(projectId)
        .then(async (rows) => {
          const selected = query.get("run");
          if (selected && !rows.some((r) => r.id === selected)) {
            const previous = await api().outputs(
              projectId,
              undefined,
              selected,
              1,
            );
            if (!live) return;
            if (!previous.length) warn("Run unavailable for this project.");
            rows.push(...previous);
          }
          if (live)
            setRuns(
              rows.filter(
                (r) =>
                  r.adapter_key ||
                  r.report?.engine === "adapter" ||
                  r.id === query.get("run") ||
                  r.status === "running" ||
                  r.status === "pending",
              ),
            );
        })
        .catch(fail);
    refresh();
    const timer = setInterval(refresh, active ? 1800 : 6000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [projectId, query, active]);
  useEffect(() => {
    if (!run) return;
    let live = true;
    api()
      .getTrace(run.id)
      .then((x) => {
        if (live) setSteps(x);
      })
      .catch(fail);
    return () => {
      live = false;
    };
  }, [run]);
  function select(id: string, runId = "") {
    setSteps([]);
    warn("");
    link({});
    if (id !== projectId) setRuns([]);
    setQuery({ project: id, run: runId });
  }
  async function act(fn: () => Promise<unknown>) {
    setBusy(true);
    warn("");
    try {
      await fn();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }
  function decide(ok: boolean) {
    if (!report || !run) return;
    void act(async () => {
      await (ok
        ? api().approve(report.approval_id)
        : api().reject(report.approval_id));
      const updated = await api().getRun(run.id);
      setRuns((rows) => rows.map((r) => (r.id === updated.id ? updated : r)));
    });
  }
  function download() {
    if (!run) return;
    void act(async () => {
      const text = await api().getReportMarkdown(run.id);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
      a.download = "devmind-" + run.id + ".md";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });
  }
  return (
    <div className="mx-auto max-w-[1440px] space-y-5 p-5 text-slate-800 md:p-8">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="mb-1 text-xs font-bold tracking-widest text-sky-700">
            ADAPTER LAB / PROJECTS
          </p>
          <h1 className="text-2xl font-bold tracking-tight">
            {taskMode ? "Task result" : "Repository verification"}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Qwen2.5-Coder 3B · Local inference
            {!taskMode && " · Docker isolation"}
          </p>
        </div>
        <Link
          className="text-sm font-semibold text-sky-700"
          to="/projects/connect"
        >
          + Connect project
        </Link>
      </header>
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-800">
          {error}
        </p>
      )}
      {project && (
        <nav className="flex flex-wrap gap-4 text-sm font-semibold text-blue-700">
          <Link to={"/projects/" + project.id}>
            ← {project.name} · Choose one of 10 adapter tasks
          </Link>
          {taskMode && (
            <Link to={"/verification?project=" + project.id + "&mode=workflow"}>
              Agent workflow →
            </Link>
          )}
        </nav>
      )}
      {!taskMode && (
        <div className={panel}>
          <div className="grid items-end gap-4 text-xs font-medium text-slate-600 sm:grid-cols-2 xl:grid-cols-[1fr_1fr_1fr_auto]">
            <label>
              Project
              <select
                className={field}
                value={projectId ?? ""}
                onChange={(e) => select(e.target.value)}
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Workflow
              <select
                className={field}
                value={target}
                onChange={(e) => {
                  choose(e.target.value as TargetAgent | "");
                  link({});
                }}
              >
                <option value="">All seven agents</option>
                {choices.map((id) => (
                  <option key={id} value={id}>
                    {agents[id]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Test model
              <select
                disabled={!!target && target !== "test_generation"}
                className={field}
                value={route}
                onChange={(e) => model(e.target.value)}
              >
                <option value="t2">Base · T2</option>
                <option value="t2_ft">Fine-tuned · T2</option>
              </select>
            </label>
            <button
              disabled={!project || busy || active}
              className={button}
              onClick={() =>
                act(async () => {
                  const r = await api().startWorkspace(
                    project.id,
                    target,
                    preview,
                    sources,
                    route,
                  );
                  setRuns((prev) => [r, ...prev.filter((x) => x.id !== r.id)]);
                  select(project.id, r.id);
                })
              }
            >
              {active ? "Running…" : target ? "Run agent" : "Run workflow"}
            </button>
            {target &&
              inputs[target].map((id) => (
                <label key={id}>
                  {agents[id]} input
                  <select
                    aria-label={agents[id] + " input"}
                    className={field}
                    value={sources[id] ?? ""}
                    onChange={(e) =>
                      link({ ...sources, [id]: e.target.value || undefined })
                    }
                  >
                    <option value="">Source only</option>
                    <option value="latest">Latest completed output</option>
                    {runs
                      .filter(
                        (x) =>
                          !x.adapter_key &&
                          x.status === "completed" &&
                          (!x.target_agent || x.target_agent === id),
                      )
                      .map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.id.slice(0, 8)} ·{" "}
                          {String(r.report?.revision).slice(0, 8)}
                        </option>
                      ))}
                  </select>
                </label>
              ))}
          </div>
          <div className="mt-3 flex flex-wrap justify-between gap-3 text-xs text-slate-600">
            <span>
              {project
                ? (project.repo_url ??
                  (project.local_paths?.length
                    ? "Local folder · " + project.local_paths.length + " files"
                    : "Postage fixture · boundary defect at 50"))
                : "Connect a project to begin."}
            </span>
            {!target && (
              <label>
                <input
                  type="checkbox"
                  checked={preview}
                  onChange={(e) => enable(e.target.checked)}
                />{" "}
                Request approval for isolated deployment preview
              </label>
            )}
          </div>
        </div>
      )}
      {run && (
        <section className={panel + " space-y-4"}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <select
              aria-label="Run history"
              className="max-w-full rounded border border-slate-200 p-2 text-sm"
              value={run.id}
              onChange={(e) => select(project.id, e.target.value)}
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.id.slice(0, 8)} ·{" "}
                  {r.adapter_key ??
                    (r.target_agent
                      ? agents[r.target_agent]
                      : "Full workflow")}{" "}
                  · {r.status.replace("_", " ")} ·{" "}
                  {new Date(r.created_at).toLocaleTimeString()}
                </option>
              ))}
            </select>
            {active ? (
              <button
                className="text-sm font-semibold text-red-700"
                onClick={() => act(() => api().cancelRun(run.id))}
              >
                Cancel run
              </button>
            ) : (
              report && (
                <button
                  className="text-sm font-semibold text-sky-700"
                  onClick={download}
                >
                  Export Markdown ↓
                </button>
              )
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {steps.map((s) => (
              <span
                key={s.id}
                className={
                  "rounded-md px-2.5 py-1.5 text-xs font-medium " +
                  (s.status === "completed"
                    ? "bg-emerald-50 text-emerald-800"
                    : s.status === "running"
                      ? "bg-sky-100 text-sky-800"
                      : "bg-red-50 text-red-700")
                }
              >
                {s.status === "completed"
                  ? "✓ "
                  : s.status === "running"
                    ? "… "
                    : "× "}
                {agents[s.agent as TargetAgent] ?? s.agent}
              </span>
            ))}
          </div>
          {report && (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <div>
                  <strong>{report.summary}</strong>
                  <p className="mt-1 text-xs text-slate-500">
                    {report.source} ·{" "}
                    <code title={report.revision}>
                      {report.revision?.slice(0, 12)}
                    </code>{" "}
                    · Analysis {report.status} · Run {run.status}
                  </p>
                </div>
                {!task && (
                  <span className="font-semibold">
                    Original gate ·{" "}
                    {report.quality_gate?.status ?? "unavailable"}
                  </span>
                )}
              </div>
              {task && (
                <article
                  className="space-y-4 rounded-xl border border-slate-200 p-5 text-sm"
                  aria-label="Task result"
                >
                  <h2 className="text-lg font-bold">
                    Model proposal · {task.key}{" "}
                    {task.file && (
                      <span className="font-mono text-sm font-normal text-slate-500">
                        {" "}
                        / {task.file}
                      </span>
                    )}
                  </h2>
                  {task.output != null && (
                    <>
                      <p className="text-xs text-slate-600">
                        Check this suggestion against the source. Generated
                        tests and changes have not been run or applied.
                      </p>
                      {task.warnings?.map((w) => (
                        <p
                          key={w}
                          className="rounded-lg bg-amber-50 p-3 text-amber-900"
                        >
                          {w}
                        </p>
                      ))}
                      <ResultView value={task.output} section={task.key} />
                    </>
                  )}
                  <details>
                    <summary className="mb-2 cursor-pointer font-semibold">
                      Task inputs
                    </summary>
                    <ResultView value={task.parameters} />
                  </details>
                </article>
              )}
              {(report.tests?.before || report.fixes?.rerun) && (
                <div className="grid gap-3 md:grid-cols-3">
                  {report.tests?.before && (
                    <>
                      <Score
                        title="Existing tests"
                        value={report.tests.before}
                      />
                      <Score
                        title="With generated tests"
                        value={report.tests.after}
                      />
                    </>
                  )}
                  {report.fixes?.rerun && (
                    <Score title="Isolated repair" value={report.fixes.rerun} />
                  )}
                  {report.tests?.contract_original && (
                    <Score
                      title="Contract + existing · original"
                      value={report.tests.contract_original}
                    />
                  )}
                  {report.fixes?.contract_rerun && (
                    <Score
                      title="Contract + existing · repaired"
                      value={report.fixes.contract_rerun}
                    />
                  )}
                </div>
              )}
              {report.tests?.before && (
                <p className="text-xs text-slate-500">
                  {report.tests.after?.collection_errors
                    ? "Collection failed. See the test log below."
                    : report.tests.model_cases
                      ? "Model cases · " +
                        report.tests.model_cases.passed +
                        " passed · " +
                        report.tests.model_cases.failed +
                        " failed."
                      : (report.tests.model_submitted ??
                          report.tests.model_executed)
                        ? "Model module submitted to pytest. Case counts unavailable."
                        : "No model module submitted."}{" "}
                  {report.tests.normalization}{" "}
                  {!project.repo_url &&
                    !project.local_paths?.length &&
                    "Contract cases generated separately."}{" "}
                  The original files are unchanged.
                </p>
              )}
              {run.status === "approval_required" && (
                <div className="flex flex-wrap items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm">
                  <div className="flex-1">
                    <b>Approve a dry run?</b>
                    <p>
                      Compile revision {report.revision?.slice(0, 10)} in a
                      disposable container. Nothing is published.
                    </p>
                  </div>
                  <button
                    disabled={busy}
                    onClick={() => decide(false)}
                    className="px-3 font-semibold text-red-700"
                  >
                    Reject
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => decide(true)}
                    className={button}
                  >
                    Approve preview
                  </button>
                </div>
              )}
              {report.deployment && (
                <p className="rounded-lg bg-sky-50 p-3 text-sm font-semibold text-sky-900">
                  Deployment preview · {report.deployment.status} · No external
                  changes
                </p>
              )}
              {report.errors?.map((e, i) => (
                <p key={i} className="text-xs text-amber-800">
                  {e.step} · {e.message}
                </p>
              ))}
              {report.step_usage?.length > 0 && (
                <div className="overflow-x-auto">
                  <h2 className="mb-2 text-base font-bold">Inference trace</h2>
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs text-slate-500">
                      <tr>
                        {[
                          "Route",
                          "Weights",
                          "Status",
                          "Input",
                          "Output",
                          "Latency",
                        ].map((v) => (
                          <th className="py-2" key={v}>
                            {v}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {report.step_usage.map((c, i) => (
                        <tr key={i} className="border-t border-slate-100">
                          <td className="py-2 font-mono">{c.step}</td>
                          <td>
                            {c.telemetry?.adapter_sha256?.slice(0, 10) ??
                              (c.status === "completed" ? "Base" : "—")}
                          </td>
                          <td>
                            {c.status}
                            {c.telemetry?.truncated ? " · truncated" : ""}
                          </td>
                          <td>{c.prompt_tokens ?? "—"}</td>
                          <td>{c.completion_tokens ?? "—"}</td>
                          <td>{(c.latency_ms / 1000).toFixed(2)} s</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {!task && run.report && <ReportSections report={run.report} />}
            </>
          )}
          {!report && !active && (
            <p className="text-sm">{String(run.report?.error ?? run.status)}</p>
          )}
        </section>
      )}
    </div>
  );
}
