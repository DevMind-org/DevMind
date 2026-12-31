import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { api, type AnalysisRun, type TargetAgent } from "../../api/client";
import { isRealProjectId } from "../../api/adapters";
import { PageHeader, StatusBadge } from "../../components/common";

type Agent = { name: string; description: string; inputs: TargetAgent[] };
const agents: Record<TargetAgent, Agent> = {
  code_analysis: { name: "Code Analysis", description: "Analyze the project and locate issues in its source files.", inputs: [] },
  test_generation: { name: "Test Generation", description: "Generate regression tests and run them in the sandbox.", inputs: ["code_analysis"] },
  debug: { name: "Debug", description: "Investigate failing tests and suggest fixes.", inputs: ["test_generation", "code_analysis"] },
  review: { name: "Code Review", description: "Review correctness and maintainability.", inputs: ["code_analysis"] },
  quality: { name: "Quality", description: "Check the available SonarQube quality gate.", inputs: [] },
  documentation: { name: "Documentation", description: "Draft project documentation and usage notes.", inputs: ["code_analysis", "review"] },
  devops: { name: "DevOps", description: "Assess CI and deployment readiness. Suggestions stay local.", inputs: ["code_analysis", "review", "test_generation"] },
};
const ids = Object.keys(agents) as TargetAgent[];
type Selections = Partial<Record<TargetAgent, string>>;
const field = "mt-1.5 block w-full rounded-lg border border-slate-300 bg-white p-2.5 text-sm font-normal text-slate-800";

export default function Agents() {
  const { projectId } = useParams();
  const [query, setQuery] = useSearchParams();
  const target = ids.find(id => id === query.get("agent")) ?? "code_analysis";
  if (!projectId || !isRealProjectId(projectId)) return <p role="alert" className="p-6">Project not found.</p>;
  return <><Link className="block px-6 pt-4 text-sm font-semibold text-sky-700" to={'/verification?project='+projectId}>Run the connected workflow with Adapter Lab →</Link><Workspace key={projectId + query.toString()} projectId={projectId} target={target}
    source={query.get("source")} requested={query.get("run")} choose={agent => setQuery({agent})} /></>;
}

function Workspace({projectId, target, source, requested, choose}: {
  projectId: string; target: TargetAgent; source: string | null; requested: string | null;
  choose: (agent: TargetAgent) => void;
}) {
  const navigate = useNavigate();
  const agent = agents[target];
  const [runs, setRuns] = useState<AnalysisRun[]>([]);
  const [prompts, setPrompts] = useState<Record<string,string>>({});
  const [prompt, setPrompt] = useState("default");
  const [outputs, setOutputs] = useState<Partial<Record<TargetAgent,AnalysisRun[]>>>({});
  const [inputs, setInputs] = useState<Selections>(() => source && requested ? {[source]: requested} : {});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const client = api();
    async function load() {
      const [options, history, previous] = await Promise.all([
        client.promptOptions(), client.listRuns(projectId),
        Promise.all(agent.inputs.map(async id => {
          const rows = await client.outputs(projectId, id);
          if (id === source && requested && isRealProjectId(requested) && !rows.some(row => row.id === requested)) {
            rows.push(...await client.outputs(projectId, id, requested));
          }
          return [id, rows] as const;
        })),
      ]);
      if (cancelled) return;
      setRuns(history);
      setPrompts(options[target]);
      setOutputs(Object.fromEntries(previous));
    }
    load().catch(e => { if (!cancelled) setError(String(e)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [projectId, target, agent, requested, source]);

  const missing = (id: TargetAgent) => !!inputs[id] && inputs[id] !== "latest" &&
    !outputs[id]?.some(row => row.id === inputs[id]);

  async function launch() {
    setBusy(true);
    setError("");
    const handoffs = Object.fromEntries(agent.inputs.filter(id => inputs[id]).map(id => [id, inputs[id]!]));
    try {
      const run = await api().createRun(projectId, target, prompt, handoffs);
      navigate(`/projects/${projectId}/agents/${run.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start this agent.");
      setBusy(false);
    }
  }

  return <div className="p-6 max-w-[1200px] mx-auto">
    <PageHeader title="AI Agents" subtitle="Choose an agent and a prompt. Only the selected agent will run." />
    <div className="grid gap-5 md:grid-cols-[minmax(210px,1fr)_2fr] mb-6">
      <div className="grid grid-cols-2 gap-1 bg-white p-2 border border-slate-200 rounded-xl md:grid-cols-1">
        {ids.map(id => <button type="button" key={id} aria-pressed={id === target} disabled={busy}
          onClick={() => choose(id)}
          className={`text-left text-sm font-semibold rounded-lg px-3 py-2.5 ${id === target ? "text-blue-primary bg-blue-50" : "text-slate-700 hover:bg-slate-50"}`}>
          {agents[id].name}
        </button>)}
      </div>
      <section className="bg-white rounded-xl border border-slate-200 p-5 min-w-0">
        <h2 className="font-bold text-lg text-slate-900">{agent.name}</h2>
        <p className="text-sm text-slate-500 mb-5">{agent.description}</p>
        {error && <p role="alert" className="text-sm text-red-700 mb-3">{error}</p>}
        {loading ? <p role="status" className="text-sm text-slate-500">Loading options…</p> :
          <fieldset disabled={busy} className="space-y-4 min-w-0">
            <label className="block text-sm font-semibold">Prompt
              <select value={prompt} onChange={e => setPrompt(e.target.value)} className={field}>
                {Object.entries(prompts).map(([id,label]) => <option key={id} value={id}>{label}</option>)}
              </select>
            </label>
            {agent.inputs.length > 0 && <p className="text-xs text-slate-500">Previous outputs are optional. Reusing one does not rerun its agent.</p>}
            {agent.inputs.map(id => <label key={id} className="block text-sm font-semibold">{agents[id].name} output
              <select value={inputs[id] ?? ""} className={field} onChange={e => setInputs({...inputs, [id]: e.target.value})}>
                <option value="">Do not use a previous output</option>
                {missing(id) && <option disabled value={inputs[id]}>Selected output unavailable</option>}
                <option value="latest" disabled={!outputs[id]?.length}>Use latest available</option>
                {outputs[id]?.map(row => <option key={row.id} value={row.id}>
                  {new Date(row.created_at).toLocaleString()} · #{row.id.slice(0,8)} · {row.prompt_option ?? "default"}{row.report?.status === "partial" ? " (partial)" : ""}
                </option>)}
              </select>
            </label>)}
            <button disabled={!prompts[prompt] || agent.inputs.some(missing)} onClick={() => void launch()}
              className="bg-blue-primary rounded-lg px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50">
              {busy ? "Starting…" : "Run " + agent.name}
            </button>
          </fieldset>}
      </section>
    </div>
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="font-semibold text-slate-900 mb-3">Recent runs</h2>
      {!loading && !error && !runs.length && <p className="text-sm text-slate-500">No runs yet for this project.</p>}
      {runs.map(row => <Link key={row.id} to={`/projects/${projectId}/agents/${row.id}`}
        className="flex flex-wrap gap-3 items-center py-3 text-sm border-t border-slate-100 hover:bg-slate-50">
        <span className="text-blue-primary font-mono">#{row.id.slice(0,8)}</span>
        <span className="font-medium">{row.target_agent ? agents[row.target_agent].name : "Full run"}</span>
        <span className="text-xs text-slate-500">{row.prompt_option}</span>
        <span className="text-xs text-slate-500 ml-auto">{new Date(row.created_at).toLocaleString()}</span>
        <StatusBadge status={row.report?.status === "partial" ? "partial" : row.status}/>
      </Link>)}
    </section>
  </div>;
}
