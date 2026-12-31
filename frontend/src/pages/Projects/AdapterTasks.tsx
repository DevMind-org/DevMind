import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import {
  api,
  type AnalysisRun,
  type Project,
  type Schemas,
} from "../../api/client";

type Task = Schemas["AdapterTask"];
type Key = Task["key"];
const catalog: Record<Key, [string, string, string]> = {
  stage1: [
    "Architecture",
    "Identify languages, services and entry points.",
    "Project context",
  ],
  stage2: [
    "Dependency review",
    "Find unused dependencies, dead code and patterns.",
    "Candidates to check",
  ],
  stage3: [
    "Alert review",
    "Assess an alert and suggest a patch for review.",
    "Alert, location and rule",
  ],
  stage4: [
    "API documentation",
    "Describe one endpoint, its parameters and responses.",
    "Referenced types or DTOs",
  ],
  t1: [
    "Test plan",
    "Outline scenarios and expected behaviour.",
    "Requirements",
  ],
  t2: [
    "Unit tests",
    "Generate a test module with the fine-tuned T2 adapter.",
    "Scenarios to cover",
  ],
  t2_v4: [
    "Contextual tests",
    "Generate tests with related code and examples.",
    "Imports and related code",
  ],
  t3: [
    "Failure diagnosis",
    "Explain a failed Python test and suggest a correction.",
    "Environment details",
  ],
  t4: [
    "Coverage gaps",
    "Propose additional cases for an existing suite.",
    "Missing branches",
  ],
  devops_v1: [
    "DevOps",
    "Draft a CI workflow, explain a job failure or repair a Dockerfile.",
    "Request",
  ],
};
const actions = {
  workflow: "CI requirements and build commands",
  diagnose: "Failed job and log excerpt",
  dockerfile: "Dockerfile and lint findings",
};
const field =
  "mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm font-normal text-slate-900 focus:outline-blue-600";
const initial: Task = {
  key: "stage1",
  file: "",
  context: "",
  tests: "",
  traceback: "",
  framework: "pytest",
  devops_task: "workflow",
};

export default function AdapterTasks({ projectId }: { projectId: string }) {
  const navigate = useNavigate();
  const [project, setProject] = useState<Project>();
  const [history, setHistory] = useState<AnalysisRun[]>([]);
  const [task, setTask] = useState<Task>(initial);
  const [busy, setBusy] = useState(false);
  const [error, warn] = useState("");
  useEffect(() => {
    let live = true;
    Promise.all([api().listProjects(), api().listRuns(projectId)])
      .then(([projects, runs]) => {
        if (!live) return;
        setProject(projects.find((p) => p.id === projectId));
        setHistory(runs.filter((r) => r.adapter_key));
      })
      .catch((e) => {
        if (live) warn(e.message);
      });
    return () => {
      live = false;
    };
  }, [projectId]);
  const { key, framework } = task;
  const test = key.startsWith("t");
  const devops = key === "devops_v1";
  const needsContext = devops || key === "stage3";
  const paths = project?.local_paths?.filter(
    (p) => !test || p.endsWith(framework === "pytest" ? ".py" : ".java"),
  );
  const incompatible =
    test &&
    (paths?.length === 0 ||
      (!project?.repo_url && !paths && framework !== "pytest"));
  function change(patch: Partial<Task>) {
    setTask((t) => ({ ...t, ...patch }));
    warn("");
  }
  function area(
    name: "context" | "tests" | "traceback",
    label: string,
    required = false,
  ) {
    return (
      <label className="block">
        {label}
        {!required && (
          <span className="font-normal text-slate-500"> · optional</span>
        )}
        <textarea
          className={field + " font-mono"}
          rows={required ? 4 : 3}
          value={task[name]}
          required={required}
          maxLength={3500}
          onChange={(e) => change({ [name]: e.target.value })}
        />
      </label>
    );
  }
  async function submit() {
    setBusy(true);
    warn("");
    try {
      const run = await api().startAdapterTask(projectId, task);
      navigate(
        "/verification?project=" + projectId + "&run=" + run.id + "&mode=task",
      );
    } catch (e) {
      warn(e instanceof Error ? e.message : "Could not start this task.");
      setBusy(false);
    }
  }
  return (
    <section className="mb-8 text-slate-900" aria-label="Adapter tasks">
      <div className="mb-4">
        <h2 className="text-lg font-bold">
          Choose a task{" "}
          <span className="ml-1 rounded-full bg-sky-100 px-2 py-0.5 text-sm text-sky-800">
            10
          </span>
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Run any task independently. DevMind saves each result in this project.
        </p>
      </div>
      <div className="grid items-start gap-5 xl:grid-cols-[1.65fr_1fr]">
        <div className="grid gap-2.5 sm:grid-cols-2">
          {(Object.keys(catalog) as Key[]).map((id) => (
            <button
              type="button"
              key={id}
              disabled={busy}
              aria-pressed={id === key}
              onClick={() => {
                if (id !== key)
                  change({
                    ...initial,
                    key: id,
                    framework:
                      id !== "t3" &&
                      project?.local_paths?.some((p) => p.endsWith(".java")) &&
                      !project.local_paths.some((p) => p.endsWith(".py"))
                        ? "junit5"
                        : "pytest",
                  });
                if (window.matchMedia("(max-width:1279px)").matches)
                  document
                    .getElementById("task-inputs")
                    ?.scrollIntoView({ block: "start" });
              }}
              className={
                "rounded-xl border p-3.5 text-left transition hover:border-blue-400 " +
                (id === key
                  ? "border-blue-600 bg-blue-50 ring-1 ring-blue-600"
                  : "border-slate-200 bg-white")
              }
            >
              <span className="flex flex-wrap items-center justify-between gap-1">
                <strong className="text-sm">{catalog[id][0]}</strong>
                <span className="font-mono text-[11px] font-bold uppercase text-blue-700">
                  {id.replace(/_/g, " ")}
                </span>
              </span>
              <span className="mt-1 block text-xs leading-5 text-slate-600">
                {catalog[id][1]}
              </span>
            </button>
          ))}
        </div>
        <form
          id="task-inputs"
          className="scroll-mt-20 space-y-4 rounded-xl border border-slate-200 bg-white p-5 text-sm font-medium shadow-sm xl:sticky xl:top-4"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <header>
            <p className="mb-1 text-xs font-semibold uppercase tracking-widest text-blue-700">
              Inputs · {key}
            </p>
            <h3 className="text-lg font-bold">{catalog[key][0]}</h3>
          </header>
          {test && (
            <label className="block">
              Framework
              <select
                disabled={key === "t3"}
                className={field}
                value={framework}
                onChange={(e) =>
                  change({
                    framework: e.target.value as Task["framework"],
                    file: "",
                  })
                }
              >
                <option value="pytest">Python · pytest</option>
                <option value="junit5">Java · JUnit 5</option>
                <option value="junit4">Java · JUnit 4</option>
              </select>
            </label>
          )}
          {devops ? (
            <label className="block">
              Operation
              <select
                className={field}
                value={task.devops_task}
                onChange={(e) =>
                  change({
                    devops_task: e.target.value as Task["devops_task"],
                    context: "",
                  })
                }
              >
                <option value="workflow">Create workflow</option>
                <option value="diagnose">Diagnose job</option>
                <option value="dockerfile">Fix Dockerfile</option>
              </select>
            </label>
          ) : key === "stage1" ? (
            <p className="rounded-lg bg-slate-50 p-3 text-xs leading-5 text-slate-600">
              Uses the project file list and top-level Python definitions. Up to
              3,500 characters of structure.
            </p>
          ) : (
            <label className="block">
              Source file
              {paths ? (
                <select
                  className={field}
                  value={task.file}
                  onChange={(e) => change({ file: e.target.value })}
                >
                  <option value="">Auto-select source</option>
                  {paths.map((p) => (
                    <option key={p}>{p}</option>
                  ))}
                </select>
              ) : (
                <input
                  className={field}
                  maxLength={256}
                  value={task.file}
                  onChange={(e) => change({ file: e.target.value })}
                  placeholder="Auto-select or enter relative path"
                />
              )}
              <span className="mt-1 block text-xs font-normal text-slate-500">
                Uses the first 4,000 characters of the file.
                {project?.repo_url &&
                  " GitHub snapshots include up to eight small files. Tests use the framework language. Other tasks default to Python and accept .java or .js paths."}
              </span>
            </label>
          )}
          {incompatible && (
            <p className="text-amber-800">
              No matching file for this framework.
            </p>
          )}
          {(key === "t3" || key === "t4") &&
            area("tests", "Existing tests", true)}
          {key === "t3" && area("traceback", "Failure traceback", true)}
          {area(
            "context",
            devops ? actions[task.devops_task] : catalog[key][2],
            needsContext,
          )}
          <p className="text-xs font-normal leading-5 text-slate-500">
            Omit secrets. This task generates a proposal only. It never executes
            or applies generated code.
          </p>
          {error && (
            <p role="alert" className="text-sm text-red-700">
              {error}
            </p>
          )}
          <button
            disabled={busy || !project || incompatible}
            className="w-full rounded-lg bg-blue-primary py-3 font-semibold text-white disabled:opacity-50"
          >
            {busy ? "Starting…" : "Run task"}
          </button>
        </form>
      </div>
      {!!history.length && (
        <div className="mt-5 rounded-xl border border-slate-200 bg-white p-4">
          <h3 className="mb-2 font-semibold">Task history · recent runs</h3>
          <div className="max-h-60 overflow-y-auto">
            {history.map((r) => (
              <Link
                key={r.id}
                className="flex flex-wrap justify-between gap-2 border-t border-slate-100 py-3 text-sm text-blue-700 hover:underline"
                to={
                  "/verification?mode=task&project=" +
                  projectId +
                  "&run=" +
                  r.id
                }
              >
                {catalog[r.adapter_key as Key]?.[0] ?? r.adapter_key} ·{" "}
                {r.status}
                <span className="text-slate-500">
                  {new Date(r.created_at).toLocaleString()} →
                </span>
              </Link>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
