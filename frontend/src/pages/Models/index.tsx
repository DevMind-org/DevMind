import {Link} from "react-router"
import {useEffect,useState} from "react"

export default function Models(){
  const [records,save]=useState<Record<string,{sha256:string,r:number,lora_alpha:number}>>({})
  useEffect(()=>{fetch("/registry.json").then(r=>r.json()).then(save).catch(()=>save({}))},[])
  return <div className="mx-auto max-w-[1100px] p-7">
    <h1 className="text-2xl font-bold">Adapter registry</h1>
    <p className="mb-5 mt-2 text-sm text-slate-600">Built with Qwen · Qwen2.5-Coder 3B · 4-bit backbone. The manifest lists expected weights. Check the <Link className="text-sky-700" to="/verification">inference trace</Link> for actual use.</p>
    <div className="rounded-xl border border-slate-200 bg-white p-5">{!Object.keys(records).length&&"Manifest unavailable"}
    {Object.entries(records).map(([route,item])=><div key={route} className="flex flex-wrap items-center gap-4 border-b border-slate-100 py-4 text-sm"><strong className="w-32">{route}</strong><span>Rank {item.r} · α {item.lora_alpha}</span><code className="break-all text-xs text-slate-500">{item.sha256}</code></div>)}</div>
    <p className="mt-4 text-sm">The T2 base route disables LoRA. Select fine-tuned T2 to activate the original adapter. Documentation and review use the base model.</p>
  </div>
}
