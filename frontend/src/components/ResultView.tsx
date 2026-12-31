import { Fragment, useState } from "react";

function title(key: string) {
  const label = key.replace(/_/g, " ");
  return label.charAt(0).toUpperCase() + label.slice(1);
}

function Snippet({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="overflow-hidden rounded-lg bg-slate-900 text-slate-100">
      <div className="flex justify-end px-4 pt-2">
        <button
          type="button"
          className="text-xs text-sky-200"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(text);
              setCopied(true);
              setTimeout(() => setCopied(false), 1500);
            } catch {
              setCopied(false);
            }
          }}
        >
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words p-4 pt-2 font-mono text-xs leading-6">
        {text}
      </pre>
    </div>
  );
}

type Props = { value: unknown; section?: string; depth?: number };
export function ResultView({ value, section = "", depth = 0 }: Props) {
  if (depth > 14) return <span>See the export for deeper details.</span>;
  if (value == null) return <span className="text-slate-500">None</span>;
  if (typeof value === "string") {
    const text = value.replace(/^.*?DM_RESULT\s*=\s*\{.*$/gm, "").trim();
    const clean = text
      .replace(/^\x60\x60\x60(?:json)?\s*([\s\S]*?)\s*\x60\x60\x60$/i, "$1")
      .trim();
    if (/^[\[{]/.test(clean)) {
      try {
        return (
          <ResultView
            section={section}
            value={JSON.parse(clean)}
            depth={depth + 1}
          />
        );
      } catch {
        if (/^\s*[\[{]\s*[{"]/.test(clean))
          return (
            <span className="text-amber-800">
              Incomplete structured output. See the export for details.
            </span>
          );
      }
    }
    const parts = text.split(/(\x60\x60\x60json\s*[\s\S]*?\x60\x60\x60)/gi);
    if (parts.length > 1)
      return (
        <div>
          {parts.map(
            (part, i) =>
              part && <ResultView key={i} value={part} depth={depth + 1} />,
          )}
        </div>
      );
    if (
      [
        "severity",
        "risk",
        "status",
        "confidence",
        "category",
        "verb",
        "cause",
      ].includes(section)
    ) {
      const tone =
        /high|critical|fail|alert|error/i.test(text) && section !== "confidence"
          ? "bg-red-50 text-red-800"
          : /pass|completed|low/i.test(text)
            ? "bg-emerald-50 text-emerald-800"
            : "bg-sky-50 text-sky-800";
      return (
        <span
          className={
            "inline-block rounded-md px-2 py-1 text-xs font-semibold " + tone
          }
        >
          {text.replace(/_/g, " ")}
        </span>
      );
    }
    if (["old", "new"].includes(section))
      return (
        <code
          className={
            "block rounded p-2 " +
            (section === "old"
              ? "bg-red-50 text-red-900"
              : "bg-emerald-50 text-emerald-900")
          }
        >
          {text}
        </code>
      );
    if (
      /^(t2|t2_v4|t4|devops_v1|patch|diff|code|source|logs?|stdout|stderr|traceback|generated_tests|dockerfile|workflow|yaml)$/.test(
        section,
      ) ||
      /^(import |from .+ import |def |@@ |package |public class |name: |FROM )/m.test(
        text,
      )
    )
      return <Snippet text={text} />;
    return (
      <span className="whitespace-pre-wrap break-words">{text || "—"}</span>
    );
  }
  if (Array.isArray(value)) {
    if (!value.length)
      return <span className="text-sm text-slate-500">None</span>;
    const simple = value.every(
      (v) => typeof v === "string" && v.length < 90 && !/^\s*[\[{]/.test(v),
    );
    return (
      <ol className={simple ? "flex flex-wrap gap-2" : "grid gap-3"}>
        {value.map((item, i) => (
          <li
            key={i}
            className={
              simple
                ? "rounded-md bg-sky-50 px-2.5 py-1 text-sm text-sky-900"
                : "min-w-0 rounded-lg border border-slate-200 bg-white p-3"
            }
          >
            {!simple && (
              <div className="mb-2 text-xs font-semibold text-blue-700">
                {section === "t1" ? "Scenario " : "#"}
                {i + 1}
              </div>
            )}
            <ResultView value={item} depth={depth + 1} section={section} />
          </li>
        ))}
      </ol>
    );
  }
  if (typeof value === "object") {
    const fields = Object.entries(value);
    if (!fields.length) return <span className="text-slate-500">None</span>;
    return (
      <dl className="grid min-w-0 gap-x-4 gap-y-3 text-sm leading-6 text-slate-800 [overflow-wrap:anywhere] sm:grid-cols-[minmax(6rem,22%)_minmax(0,1fr)]">
        {fields.map(([key, item]) => (
          <Fragment key={key}>
            <dt className="font-medium text-slate-500">{title(key)}</dt>
            <dd className="min-w-0">
              <ResultView value={item} section={key} depth={depth + 1} />
            </dd>
          </Fragment>
        ))}
      </dl>
    );
  }
  return (
    <span className="font-medium">
      {typeof value === "boolean" ? (value ? "Yes" : "No") : String(value)}
    </span>
  );
}

export function ReportSections({
  report,
}: {
  report: Record<string, unknown>;
}) {
  return (
    <div className="space-y-3">
      {[
        "adapter_task",
        "analysis",
        "review",
        "tests",
        "fixes",
        "quality_gate",
        "documentation",
        "devops",
        "source_run_ids",
        "step_usage",
        "audit_summary",
      ].map((key) => {
        const value = report[key];
        if (!value || (typeof value === "object" && !Object.keys(value).length))
          return null;
        return (
          <details key={key} className="border-t border-slate-200 pt-3">
            <summary className="cursor-pointer text-sm font-semibold capitalize">
              {key.replace(/_/g, " ")}
            </summary>
            <div className="mt-3 overflow-auto rounded-lg bg-slate-50 p-4">
              <ResultView section={key} value={value} />
            </div>
          </details>
        );
      })}
    </div>
  );
}
