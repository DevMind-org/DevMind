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
type Catalog = Record<string, Record<string, string>>;
type Project = { id: string; name: string };
type Run = {
  id: string;
  agent: string;
  option: string;
  status: string;
  parents: string[];
  output: unknown;
  error: string | null;
  started: number;
  finished: number | null;
};
type Bench = { name: string; content: unknown };
type FileInput = { name: string; content: string };
type Mode = "Snippet" | "Files" | "GitHub URL";
const agentNames: Record<string, string> = {
  code_analysis: "Code Analysis",
  test_generation: "Test Generation",
  debug: "Debug",
  review: "Code Review",
  documentation: "Documentation",
  devops: "DevOps",
};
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

function NewProject({
  onCreate,
  onCancel,
}: {
  onCreate: (p: Project) => void;
  onCancel: () => void;
}) {
  const [name, setName] = useState("Tags API");
  const [mode, setMode] = useState<Mode>("Snippet");
  const [source, setSource] = useState(sample);
  const [filename, setFilename] = useState("tags.py");
  const [url, setUrl] = useState("");
  const [files, setFiles] = useState<FileInput[]>([]);
  const [language, setLanguage] = useState("python");
  const [framework, setFramework] = useState("pytest");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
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

  async function save() {
    setBusy(true);
    setError("");
    try {
      const project = await api<Project>("projects", {
        name,
        language,
        framework,
        files:
          mode === "GitHub URL"
            ? []
            : mode === "Snippet"
              ? [{ name: filename, content: source }]
              : files,
        url: mode === "GitHub URL" ? url : "",
      });
      onCreate(project);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <div className="lab-panel">
        <h2>New project</h2>
        <label>
          Project name
          <input
            required
            maxLength={120}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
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
              onChange={(e) => void readFiles(Array.from(e.target.files || []))}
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
        {error && <aside role="alert">{error}</aside>}
        <button
          className="lab-primary"
          disabled={busy || (mode === "Files" && !files.length)}
        >
          Save project
        </button>{" "}
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
function AgentWorkspace({
  project,
  catalog,
}: {
  project: Project;
  catalog: Catalog;
}) {
  const [agent, setAgent] = useState("code_analysis");
  const [option, setOption] = useState("stage1");
  const [history, setHistory] = useState<Run[]>([]);
  const [parents, setParents] = useState<string[]>([]);
  const [selected, setSelected] = useState("");
  const [alert, setAlert] = useState("");
  const [traceback, setTraceback] = useState("");
  const [tests, setTests] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [loaded, setLoaded] = useState(false);
  const path = "projects/" + project.id + "/runs";
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const runs = await api<Run[]>(path);
        if (!active) return;
        setHistory(runs);
        setLoaded(true);
        if (runs.some((r) => r.status === "running"))
          timer = setTimeout(load, 400);
      } catch (e) {
        if (active) setError(String(e));
      }
    }
    void load();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [path, refresh]);
  async function launch() {
    setBusy(true);
    setError("");
    try {
      const { id } = await api<{ id: string }>(path, {
        agent,
        option,
        parents,
        alert,
        traceback,
        existing_tests: tests,
      });
      setSelected(id);
      setLoaded(false);
      setRefresh((n) => n + 1);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  async function review(id: string, decision: string) {
    setBusy(true);
    setError("");
    try {
      await api(path + "/" + id + "/review", { decision });
      setRefresh((n) => n + 1);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  const run = history.find((r) => r.id === selected) || history[0];
  const eligible = history.filter((r) =>
    ["completed", "approved"].includes(r.status),
  );
  const running = history.some((r) => r.status === "running");
  const describe = (r: Run) =>
    agentNames[r.agent] + " · " + r.option + " · " + r.id.slice(0, 8);
  return (
    <div className="lab-workspace">
      <section className="lab-panel">
        <h2>Run an agent</h2>
        <label>
          Agent
          <select
            value={agent}
            onChange={(e) => {
              const a = e.target.value;
              setAgent(a);
              setOption(Object.keys(catalog[a])[0]);
            }}
          >
            {Object.keys(catalog).map((a) => (
              <option key={a} value={a}>
                {agentNames[a]}
              </option>
            ))}
          </select>
        </label>
        <label>
          Prompt
          <select value={option} onChange={(e) => setOption(e.target.value)}>
            {Object.entries(catalog[agent] || {}).map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {option === "stage3" && (
          <label>
            Alert
            <input
              value={alert}
              maxLength={1000}
              onChange={(e) => setAlert(e.target.value)}
            />
          </label>
        )}
        {option === "t3" && (
          <label>
            Python traceback
            <textarea
              value={traceback}
              maxLength={4000}
              onChange={(e) => setTraceback(e.target.value)}
            />
          </label>
        )}
        {["t3", "t4"].includes(option) && (
          <label>
            Existing test code
            <textarea
              value={tests}
              maxLength={4000}
              onChange={(e) => setTests(e.target.value)}
            />
          </label>
        )}
        <fieldset className="lab-checks">
          <legend>Previous results to use</legend>
          {eligible.length === 0 && <p>No results available yet.</p>}
          {eligible.map((r) => (
            <label key={r.id}>
              <input
                type="checkbox"
                checked={parents.includes(r.id)}
                disabled={!parents.includes(r.id) && parents.length >= 8}
                onChange={() =>
                  setParents((ids) =>
                    ids.includes(r.id)
                      ? ids.filter((id) => id !== r.id)
                      : [...ids, r.id],
                  )
                }
              />
              {describe(r)}
            </label>
          ))}
        </fieldset>
        <button
          className="lab-primary"
          disabled={
            !loaded ||
            busy ||
            running ||
            !catalog[agent] ||
            (option === "t3" && !traceback.trim())
          }
          onClick={() => void launch()}
        >
          {running ? "Agent running…" : "Run " + agentNames[agent]}
        </button>
        {error && (
          <aside role="alert">
            {error}{" "}
            <button
              onClick={() => {
                setError("");
                setRefresh((n) => n + 1);
              }}
            >
              Refresh
            </button>
          </aside>
        )}
      </section>
      <section className="lab-panel">
        <h2>Run history</h2>
        {!history.length ? (
          <p>Choose an agent and a prompt to start.</p>
        ) : (
          <>
            <label>
              Execution
              <select
                value={run.id}
                onChange={(e) => setSelected(e.target.value)}
              >
                {history.map((r) => (
                  <option key={r.id} value={r.id}>
                    {describe(r)} · {r.status}
                  </option>
                ))}
              </select>
            </label>
            <h3>{catalog[run.agent]?.[run.option]}</h3>
            <p role="status">
              {run.status.replace(/_/g, " ")}
              {run.finished
                ? " · " + (run.finished - run.started).toFixed(2) + " s"
                : ""}
            </p>
            <p>
              Inputs ·{" "}
              {run.parents.length
                ? run.parents.map((id) => (
                    <button key={id} onClick={() => setSelected(id)}>
                      {id.slice(0, 8)}
                    </button>
                  ))
                : "Project source only"}
            </p>
            {run.error && <aside role="alert">{run.error}</aside>}
            {run.output != null && <pre>{asText(run.output)}</pre>}
            {run.status === "awaiting_approval" && (
              <div className="lab-review">
                <button
                  disabled={busy}
                  onClick={() => void review(run.id, "approved")}
                >
                  Approve proposal
                </button>
                <button
                  disabled={busy}
                  onClick={() => void review(run.id, "rejected")}
                >
                  Reject proposal
                </button>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}

export default function AdapterLab() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [id, setId] = useState("");
  const [create, setCreate] = useState(false);
  const [agents, setAgents] = useState<Catalog>({});
  const [mode, setMode] = useState("connecting");
  const [error, setError] = useState("");
  const [bench, setBench] = useState<Bench[]>([]);
  const [showBench, setShowBench] = useState(false);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let active = true;
    Promise.all([
      api<Project[]>("projects"),
      api<{ mode: string; agents: Catalog }>("info"),
    ])
      .then(([ps, info]) => {
        if (!active) return;
        setProjects(ps);
        setAgents(info.agents);
        setMode(info.mode);
        const last = localStorage.getItem("devmind.lab.project");
        setId(ps.find((p) => p.id === last)?.id || ps[0]?.id || "");
        setCreate(!ps.length);
      })
      .catch((e) => {
        if (active) setError(String(e));
      });
    return () => {
      active = false;
    };
  }, [refresh]);
  useEffect(() => {
    if (showBench)
      api<Bench[]>("benchmarks")
        .then(setBench)
        .catch((e) => setError(String(e)));
  }, [showBench]);
  function select(id: string) {
    setId(id);
    localStorage.setItem("devmind.lab.project", id);
    setCreate(false);
  }
  const project = projects.find((p) => p.id === id);
  return (
    <main className="adapter-lab">
      <header>
        <Link to="/dashboard">DevMind</Link><Link to="/verification">Run on dashboard projects →</Link>
        <span className="lab-mode">{mode.toUpperCase()} runtime</span>
      </header>
      <div className="lab-body">
        <h1>Agent workspace</h1>
        <nav>
          <button
            aria-current={!showBench ? "page" : undefined}
            onClick={() => setShowBench(false)}
          >
            Agents
          </button>
          <button
            aria-current={showBench ? "page" : undefined}
            onClick={() => setShowBench(true)}
          >
            Benchmarks & limits
          </button>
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
        {showBench ? (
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
        ) : (
          <>
            <div className="lab-projects">
              {projects.length > 0 && (
                <label>
                  Project
                  <select value={id} onChange={(e) => select(e.target.value)}>
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} · {p.id.slice(0, 8)}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {!create && (
                <button onClick={() => setCreate(true)}>New project</button>
              )}
            </div>
            {create ? (
              <NewProject
                onCancel={() => setCreate(false)}
                onCreate={(p) => {
                  setProjects((ps) => [p, ...ps]);
                  select(p.id);
                }}
              />
            ) : (
              project && (
                <AgentWorkspace
                  key={project.id}
                  project={project}
                  catalog={agents}
                />
              )
            )}
          </>
        )}
      </div>
    </main>
  );
}
