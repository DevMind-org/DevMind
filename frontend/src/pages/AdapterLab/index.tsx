import { useEffect, useState } from "react";
import { Link } from "react-router";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import "./lab.css";

const sample = `import logging
from fastapi import FastAPI

app = FastAPI(debug=True)

def normalize_tag(value: str) -> str:
    return value.strip().lower()

@app.get("/tag")
def get_tag(value: str):
    return {"tag": normalize_tag(value)}
`;
const labels: Record<string, string> = {
  guardrail: "Input guard",
  stage1: "Architecture",
  stage2: "Code candidates",
  stage3: "Patch review",
  stage4: "API routes",
  t1: "Test scenarios",
  t2: "Generate tests",
  t2_v4: "Context-only tests (experimental)",
  t3: "Diagnose failure",
  t4: "Extend coverage",
  devops_v1: "CI workflow",
  approval: "Human review",
};
const views = ["Input", "Pipeline", "Results", "Benchmarks & limits"] as const;
type View = (typeof views)[number];
type FileInput = { name: string; content: string };
type Step = {
  stage: string;
  status: string;
  message?: string;
  latency_s?: number;
  time?: number;
};
type Run = {
  id: string;
  status: string;
  steps: Record<string, Step>;
  outputs: Record<string, unknown>;
  events: Step[];
  proposals: string[];
  error: string;
};
type Bench = { name: string; content: unknown };
type Mode = "Snippet" | "Files" | "GitHub URL";
const asText = (value: unknown) =>
  typeof value === "string" ? value : JSON.stringify(value, null, 2);

async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    "/api/lab/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!response.headers.get("content-type")?.includes("application/json"))
    throw Error("Demo API unavailable.");
  const data = await response.json();
  if (!response.ok)
    throw Error(
      typeof data.detail === "string" ? data.detail : asText(data.detail),
    );
  return data;
}

export default function AdapterLab() {
  const [view, setView] = useState<View>("Input");
  const [mode, setMode] = useState<Mode>("Snippet");
  const [source, setSource] = useState(sample);
  const [filename, setFilename] = useState("tags.py");
  const [url, setUrl] = useState("");
  const [files, setFiles] = useState<FileInput[]>([]);
  const [language, setLanguage] = useState("python");
  const [framework, setFramework] = useState("pytest");
  const [stages, setStages] = useState([
    "stage1",
    "stage2",
    "stage3",
    "stage4",
    "t1",
    "t2",
    "t3",
    "t4",
  ]);
  const [adapters, setAdapters] = useState<string[]>([]);
  const [runtime, setRuntime] = useState("connecting");
  const [traceback, setTraceback] = useState("");
  const [existing, setExisting] = useState("");
  const [alert, setAlert] = useState("");
  const [runId, setRunId] = useState("");
  const [run, setRun] = useState<Run | null>(null);
  const [selected, setSelected] = useState("");
  const [bench, setBench] = useState<Bench[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    api<{ mode: string; adapters: string[] }>("info")
      .then((info) => {
        setRuntime(info.mode);
        setAdapters(info.adapters);
      })
      .catch((e) => {
        setRuntime("offline");
        setError(e.message);
      });
  }, [refresh]);
  useEffect(() => {
    if (view === "Benchmarks & limits")
      api<Bench[]>("benchmarks")
        .then(setBench)
        .catch((e) => setError(e.message));
  }, [view, refresh]);
  useEffect(() => {
    if (!runId) return;
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const snapshot = await api<Run>("runs/" + runId);
        if (!alive) return;
        setRun(snapshot);
        if (snapshot.status === "running") timer = setTimeout(poll, 200);
      } catch (e) {
        if (alive) setError(String(e));
      }
    };
    void poll();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [runId, refresh]);

  async function start() {
    setBusy(true);
    setError("");
    try {
      const data = await api<{ id: string }>("runs", {
        language,
        framework,
        stages,
        traceback,
        alert,
        existing_tests: existing,
        url: mode === "GitHub URL" ? url : "",
        files:
          mode === "GitHub URL"
            ? []
            : mode === "Files"
              ? files
              : [{ name: filename, content: source }],
      });
      setRun(null);
      setRunId(data.id);
      setSelected("");
      setView("Pipeline");
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  async function decide(decision: string) {
    setBusy(true);
    setError("");
    try {
      await api("runs/" + runId + "/review", { decision });
      setRefresh((n) => n + 1);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  function toggle(stage: string) {
    setStages((current) =>
      current.includes(stage)
        ? current.filter((s) => s !== stage)
        : [
            ...current.filter(
              (s) => !(s.startsWith("t2") && stage.startsWith("t2")),
            ),
            stage,
          ],
    );
  }
  async function readFiles(list: File[]) {
    setError("");
    setFiles([]);
    if (
      list.length > 8 ||
      list.some((f) => f.size > 16000) ||
      list.reduce((n, f) => n + f.size, 0) > 32000
    ) {
      setError(
        "Choose up to eight text files, 16 KB per file and 32 KB total.",
      );
      return;
    }
    try {
      setFiles(
        await Promise.all(
          list.map(async (f) => ({ name: f.name, content: await f.text() })),
        ),
      );
    } catch (e) {
      setError(String(e));
    }
  }
  const resultKeys = Object.keys(run?.outputs || {});
  const stage = selected || run?.proposals[0] || resultKeys[0] || "";
  const output = run?.outputs[stage];
  const patch =
    stage === "stage3" &&
    output &&
    typeof output === "object" &&
    "patch" in output
      ? String(output.patch)
      : "";
  return (
    <main className="adapter-lab">
      <header>
        <Link to="/dashboard">DevMind</Link>
        <span className="lab-mode">{runtime.toUpperCase()} runtime</span>
      </header>
      <div className="lab-body">
        <h1>Adapter lab</h1>
        <nav aria-label="Demo views">
          {views.map((v) => (
            <button
              key={v}
              aria-current={view === v ? "page" : undefined}
              onClick={() => setView(v)}
            >
              {v}
            </button>
          ))}
        </nav>
        {error && (
          <aside role="alert">
            {error}{" "}
            <button
              onClick={() => {
                setError("");
                setRefresh((n) => n + 1);
              }}
            >
              Retry connection
            </button>
          </aside>
        )}
        {view === "Input" && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void start();
            }}
          >
            <div className="lab-panel">
              <h2>Source</h2>
              <div className="lab-switch">
                {(["Snippet", "Files", "GitHub URL"] as Mode[]).map((m) => (
                  <button
                    type="button"
                    key={m}
                    aria-pressed={mode === m}
                    onClick={() => setMode(m)}
                  >
                    {m}
                  </button>
                ))}
              </div>
              {mode === "Snippet" && (
                <>
                  <label>
                    Filename
                    <input
                      required
                      value={filename}
                      onChange={(e) => setFilename(e.target.value)}
                    />
                  </label>
                  <label>
                    Code
                    <textarea
                      className="lab-code"
                      required
                      rows={11}
                      maxLength={16000}
                      value={source}
                      onChange={(e) => setSource(e.target.value)}
                    />
                  </label>
                </>
              )}
              {mode === "Files" && (
                <label>
                  Small project files · first file is focal
                  <input
                    type="file"
                    multiple
                    required
                    onChange={(e) =>
                      void readFiles(Array.from(e.target.files || []))
                    }
                  />
                  {files.map((f) => f.name).join(", ")}
                </label>
              )}
              {mode === "GitHub URL" && (
                <label>
                  Public repository URL
                  <input
                    required
                    type="url"
                    placeholder="https://github.com/owner/repository"
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                  />
                </label>
              )}
              <div className="lab-pair">
                <label>
                  Language
                  <select
                    value={language}
                    onChange={(e) => {
                      const lang = e.target.value;
                      setLanguage(lang);
                      setFramework(
                        {
                          python: "pytest",
                          java: "junit5",
                          javascript: "node:test",
                        }[lang] || "",
                      );
                    }}
                  >
                    {["python", "java", "javascript"].map((l) => (
                      <option key={l}>{l}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Test framework
                  <input
                    required
                    value={framework}
                    onChange={(e) => setFramework(e.target.value)}
                  />
                </label>
              </div>
              <details>
                <summary>Alert, existing tests and traceback</summary>
                <label>
                  Alert
                  <input
                    value={alert}
                    onChange={(e) => setAlert(e.target.value)}
                  />
                </label>
                <label>
                  Existing tests
                  <textarea
                    value={existing}
                    onChange={(e) => setExisting(e.target.value)}
                  />
                </label>
                <label>
                  Python traceback
                  <textarea
                    value={traceback}
                    onChange={(e) => setTraceback(e.target.value)}
                  />
                </label>
              </details>
            </div>
            <section className="lab-panel">
              <h2>Pipeline stages</h2>
              <div className="lab-checks">
                {adapters.map((a) => (
                  <label key={a}>
                    <input
                      type="checkbox"
                      checked={stages.includes(a)}
                      onChange={() => toggle(a)}
                    />
                    {labels[a] || a} <small>{a}</small>
                  </label>
                ))}
              </div>
              <button
                className="lab-primary"
                disabled={
                  busy ||
                  !adapters.length ||
                  (mode === "Files" && !files.length) ||
                  run?.status === "running" ||
                  run?.status === "awaiting_approval"
                }
              >
                Run pipeline
              </button>
            </section>
          </form>
        )}
        {view === "Pipeline" && (
          <section className="lab-panel">
            <h2>
              Pipeline {run && <small>{run.status.replace(/_/g, " ")}</small>}
            </h2>
            {!run ? (
              <p>{runId ? "Starting…" : "Start a run from Input."}</p>
            ) : (
              <>
                <table>
                  <thead>
                    <tr>
                      <th>Node</th>
                      <th>Status</th>
                      <th>Latency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(run.steps).map(([key, s]) => (
                      <tr key={key}>
                        <td>
                          {labels[key]} <small>{key}</small>
                        </td>
                        <td>{s.status}</td>
                        <td>
                          {s.latency_s == null
                            ? "—"
                            : (s.latency_s * 1000).toFixed(1) + " ms"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {run.error && <aside role="alert">{run.error}</aside>}
                <button
                  className="lab-primary"
                  onClick={() => setView("Results")}
                >
                  {run.status === "awaiting_approval"
                    ? "Review proposals"
                    : "View results"}
                </button>
                <details>
                  <summary>Event log ({run.events.length})</summary>
                  <pre>
                    {run.events
                      .map(
                        (e) =>
                          new Date((e.time || 0) * 1000).toLocaleTimeString() +
                          "  " +
                          e.stage +
                          "  " +
                          e.status +
                          "  " +
                          (e.message || ""),
                      )
                      .join("\n")}
                  </pre>
                </details>
              </>
            )}
          </section>
        )}
        {view === "Results" && (
          <section className="lab-panel">
            <h2>Stage results</h2>
            {!resultKeys.length ? (
              <p>Results appear as stages finish.</p>
            ) : (
              <>
                <div className="lab-switch">
                  {resultKeys.map((k) => (
                    <button
                      key={k}
                      aria-pressed={stage === k}
                      onClick={() => setSelected(k)}
                    >
                      {k}
                    </button>
                  ))}
                </div>
                <h3>{labels[stage]}</h3>
                <pre>{asText(output)}</pre>
                {patch && (
                  <>
                    <h3>Proposed diff</h3>
                    <pre>{patch}</pre>
                  </>
                )}
                {run?.status === "awaiting_approval" ? (
                  <div className="lab-review">
                    <p>
                      Review this run’s proposals together ·{" "}
                      {run.proposals.join(", ")}
                    </p>
                    <button
                      className="lab-primary"
                      disabled={busy}
                      onClick={() => void decide("approved")}
                    >
                      Approve
                    </button>
                    <button
                      disabled={busy}
                      onClick={() => void decide("rejected")}
                    >
                      Reject
                    </button>
                  </div>
                ) : (
                  <p>Run status · {run?.status}</p>
                )}
              </>
            )}
          </section>
        )}
        {view === "Benchmarks & limits" && (
          <section className="lab-panel">
            <h2>Benchmarks & limits</h2>
            {bench.map((b) => (
              <article key={b.name}>
                <h3>{b.name}</h3>
                {typeof b.content === "string" ? (
                  <Markdown remarkPlugins={[remarkGfm]}>{b.content}</Markdown>
                ) : (
                  <pre>{asText(b.content)}</pre>
                )}
              </article>
            ))}
          </section>
        )}
      </div>
    </main>
  );
}
