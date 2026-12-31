import { Link, useParams } from "react-router";
import { useLastReport } from "../../api/hooks";
import { reportToIssues } from "../../api/adapters";
import { record } from "../../api/types";
import DemoBadge from "../../components/DemoBadge";
import { MetricCard, PageHeader, SeverityBadge } from "../../components/common";

export default function Security() {
  const { projectId } = useParams();
  const { report, loading, error, runId } = useLastReport(projectId, "code_analysis");
  const findings = report ? reportToIssues(report, projectId ?? "") : [];
  const security = findings.filter(issue => issue.category === "security");
  const scanned = record(report?.semgrep).available === true;

  return <div className="p-6 max-w-[1200px] mx-auto">
    <PageHeader title="Security" subtitle="Findings classified as security by the analysis tools"
      badge={report && <DemoBadge isReal={report.source !== "fixture"}/>}
      actions={<Link className="text-blue-primary text-sm font-semibold" to={`/projects/${projectId}/agents?agent=code_analysis`}>Choose Code Analysis</Link>} />
    {loading || error || !report ? (
      <p role={error ? "alert" : "status"} className="bg-white rounded-lg border border-slate-200 p-5 text-sm">
        {loading ? "Loading analysis…" : error || "No matching analysis report. Choose Code Analysis to scan this project."}
      </p>
    ) : <>
      <div className="mb-4 flex flex-wrap justify-between gap-3 text-sm">
        <p className="text-slate-600">Analysis #{runId?.slice(0,8)} · {scanned ? "Semgrep available" : "Semgrep results unavailable"}</p>
        <Link className="text-blue-primary" to={`/projects/${projectId}/issues?run=${runId}`}>All findings ({findings.length})</Link>
      </div>
      {security.length > 0 && <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5">
        {["critical","high","medium","low"].map(severity =>
          <MetricCard key={severity} label={severity[0].toUpperCase()+severity.slice(1)}
            value={security.filter(issue => issue.severity === severity).length} />)}
      </div>}
      <section className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <h2 className="font-semibold text-slate-800">Security findings</h2>
        {!security.length && <p className="text-sm text-slate-600">
          No security labels in this report. Older reports may lack categories. Check all findings or run a new analysis.
        </p>}
        {security.map(issue => <article key={issue.id} className="border-t border-slate-100 py-3">
          <div className="flex flex-wrap gap-2 items-center text-xs text-slate-500">
            <SeverityBadge severity={issue.severity} />
            <span className="font-mono break-all">{issue.file} · line {issue.line}</span>
            <span>{issue.source} {issue.ruleId}</span>
          </div>
          <p className="mt-2 text-sm text-slate-800">{issue.description}</p>
          {issue.aiExplanation && <p className="mt-2 text-sm text-slate-600">AI explanation · {issue.aiExplanation}</p>}
        </article>)}
      </section>
    </>}
  </div>;
}
