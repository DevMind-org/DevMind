import { useEffect, useState } from "react"
import { Link } from "react-router"

type Row = Record<string, number | null>
const names:Record<string,string>={
  "fp16-compact":"Qwen Coder 0.5B · FP16", "4-compact":"Qwen Coder 0.5B · NF4", "8-compact":"Qwen Coder 0.5B · INT8",
  "16-compact":"Qwen Coder 0.5B · Windows", "phi-compact":"Phi-4 Mini", "llama-compact":"Llama 3.2 1B", "general-compact":"Qwen 2.5 7B",
  "team-base":"Qwen Coder 3B · Base", "team-t2_ft":"Qwen Coder 3B · T2 LoRA",
  "4-labels":"Base · 4 bit", "calibration-compact":"QLoRA · 4 bit",
  "16-matched":"Single agent · compact", "16-full":"Full context", "16-standard":"Standard prompt",
  "16-review":"Developer + reviewer", "16-batch":"Batch of two", "16-no_cache":"Cache off", "16-eager":"Eager attention",
}
const sets=[
  {title:"Model comparison",keys:["fp16-compact","4-compact","8-compact","phi-compact","llama-compact","general-compact"],caption:"Nine Python exercises, two seeds each. The label checks include safe controls. A correct test must detect a mutant."},
  {title:"Test adapters",keys:["team-base","team-t2_ft"],caption:"Two pytest tasks, two seeds each. Success requires passing the reference and failing a deliberately incorrect implementation."},
  {title:"Label calibration",keys:["4-labels","calibration-compact"],caption:"The same four classification tasks before and after a small supervised training run."},
  {title:"Inference settings",keys:["16-matched","16-standard","16-full","16-review","16-batch","16-no_cache","16-eager"],caption:"Four code tasks with two seeds on Windows. Batch throughput counts both outputs. The quality bar scores the first item."},
]
const columns:Record<string,string>={n:"Runs",score:"Success %",code:"Code %",pass2:"Pass@2 %",mutant:"Mutants %",f1:"Bug F1",seconds:"Mean s",ttft:"TTFT s",tps:"Tok/s",gpu:"GPU MiB",joules:"GPU J"}
export default function Evaluation(){
  const [data,setData]=useState<Record<string,Row>>({})
  const [index,select]=useState(0)
  const [error,setError]=useState(false)
  useEffect(()=>{fetch("/study.json").then(r=>r.json()).then(setData).catch(()=>setError(true))},[])
  const set=sets[index], keys=set.keys.filter(k=>data[k])
  const max=Math.max(1,...keys.map(k=>data[k].seconds??0))
  return <div className="mx-auto max-w-[1330px] space-y-5 p-7 text-slate-800">
    <div className="flex flex-wrap justify-between gap-4"><div>
      <p className="mb-1 text-xs font-bold tracking-widest text-sky-700">HELD-OUT STUDY / V1</p>
      <h1 className="text-2xl font-bold">Experimental results</h1>
      <p className="mt-2 text-sm text-slate-600">Saved measurements · RTX 3070 Laptop GPU · Seeds 137 and 941</p>
    </div><Link to="/llmops" className="text-sm font-semibold text-sky-700">Live run telemetry →</Link></div>
    <div className="flex flex-wrap gap-2">{sets.map((s,i)=><button key={i} onClick={()=>select(i)} aria-pressed={i===index} className={"rounded-lg px-4 py-2 text-sm font-medium "+(i===index?"bg-sky-700 text-white":"border border-slate-200 bg-white text-slate-700")}>{s.title}</button>)}</div>
    <section className="space-y-6 rounded-xl border border-slate-200 bg-white p-6">
      <p className="text-sm">{set.caption}</p>
      {!keys.length&&<p role="status">{error?"Measurement file unavailable.":"No measurements loaded."}</p>}
      {!!keys.length&&<><div className="grid grid-cols-[1.2fr_1fr_1fr] gap-4 text-xs font-semibold uppercase tracking-wide text-slate-500"><span>Condition</span><span>Checks passed</span><span>Wall time</span></div>
      {keys.map(k=><div key={k} className="grid grid-cols-[1.2fr_1fr_1fr] items-center gap-4 text-sm font-medium">
        <span>{names[k]}</span>
        {["score","seconds"].map((f,i)=><div key={f} className="flex items-center gap-2"><div className="h-4 flex-1 rounded bg-slate-100"><div className={"h-full rounded "+(i?"bg-blue-500":"bg-teal-600")} style={{width:((data[k][f]??0)/(i?max:100)*100)+"%"}}/></div><span className="min-w-14 text-right tabular-nums">{data[k][f]?.toFixed(1)??"—"}{i?" s":"%"}</span></div>)}
      </div>)}</>}
    </section>
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-4">
      <table className="w-full whitespace-nowrap text-right text-xs tabular-nums"><thead><tr><th className="text-left">Condition</th>{Object.values(columns).map(c=><th key={c} className="px-2 py-3">{c}</th>)}</tr></thead>
      <tbody>{keys.map(k=><tr key={k} className="border-t border-slate-100"><td className="py-4 text-left">{names[k]}</td>{Object.keys(columns).map(f=><td key={f} className="px-2">{data[k][f]??"—"}</td>)}</tr>)}</tbody></table>
      <p className="mt-3 text-xs text-slate-500">A dash means unavailable or inapplicable. Small samples and different serving stacks limit comparisons. See the report for denominators, timing boundaries and cost assumptions.</p>
    </div>
  </div>
}
