import { useCallback, useEffect, useRef, useState } from "react";

import type { AnalysisRun, ApiClient } from "../api/client";
import { record, stringOr } from "../api/types";
import { EmptyState, ErrorBox, Loading, Section, formatDate, statusClass } from "../components/ui";

interface RunDetailPageProps {
  client: ApiClient;
  runId: string;
  onOpenReport: (runId: string) => void;
  onOpenAudit: (runId: string) => void;
}

interface StepEvent {
  event: string;
  step?: string;
  status?: string;
  raw: string;
}

const PIPELINE_STEPS: { key: string; label: string }[] = [
  { key: "code_analysis", label: "Ingestion + code analysis" },
  { key: "review", label: "Review" },
  { key: "test_generation", label: "Test generation + sandbox" },
  { key: "debug", label: "Debug (only on failure)" },
  { key: "quality_assessment", label: "Quality assessment" },
  { key: "devops", label: "DevOps" },
  { key: "documentation", label: "Documentation" },
  { key: "report", label: "Final report" },
];

/** Collapse fine-grained sub-step events into one status per pipeline agent. */
function stepStatesFrom(array: StepEvent[]): Map<string, string> {
  const states = new Map<string, string>();
  for (const entry of array) {
    if (!entry.step) continue;
    const agent = entry.step.split(".")[0];
    if (entry.status === "running") states.set(agent, "running");
    else if (entry.status === "completed") states.set(agent, "completed");
    else if (entry.status === "failed") states.set(agent, "failed");
    else if (entry.event === "approval_required") states.set(agent, "approval_required");
  }
  return states;
}

const TERMINAL = new Set(["completed", "failed", "cancelled"]);

export function RunDetailPage({ client, runId, onOpenReport, onOpenAudit }: RunDetailPageProps) {
  const [run, setRun] = useState<AnalysisRun | null>(null);
  const [events, setEvents] = useState<StepEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [socketState, setSocketState] = useState("connecting");
  const [cancelling, setCancelling] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);

  const refreshRun = useCallback(async () => {
    try {
      const data = await client.getRun(runId);
      setRun(data);
      return data;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load run");
      return null;
    }
  }, [client, runId]);

  // Initial load + polling fallback (also covers WebSocket downtime).
  useEffect(() => {
    let cancelled = false;
    void refreshRun();
    const timer = window.setInterval(() => {
      if (cancelled) return;
      void refreshRun();
    }, 5000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [refreshRun]);

  // Live events over WebSocket.
  useEffect(() => {
    const socket = new WebSocket(client.runEventsUrl(runId));
    socketRef.current = socket;
    socket.onopen = () => setSocketState("connected");
    socket.onclose = () => setSocketState("disconnected");
    socket.onerror = () => setSocketState("error");
    socket.onmessage = (message) => {
      let parsed: Record<string, unknown> = {};
      try {
        parsed = record(JSON.parse(String(message.data)) as unknown);
      } catch {
        parsed = {};
      }
      const eventName = stringOr(parsed.event, "message");
      setEvents((previous) => [
        ...previous.slice(-200),
        {
          event: eventName,
          step: typeof parsed.step === "string" ? parsed.step : undefined,
          status: typeof parsed.status === "string" ? parsed.status : undefined,
          raw: String(message.data),
        },
      ]);
      if (eventName === "run_completed" || eventName === "run_cancelled" || eventName === "run_failed") {
        void refreshRun();
      }
    };
    return () => {
      socket.close();
      socketRef.current = null;
    };
  }, [client, runId, refreshRun]);

  async function cancel() {
    setCancelling(true);
    setError(null);
    try {
      const updated = await client.cancelRun(runId);
      setRun(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to cancel run");
    } finally {
      setCancelling(false);
    }
  }

  if (!run) {
    return (
      <main>
        {error ? <ErrorBox message={error} /> : <Loading label="Loading run…" />}
      </main>
    );
  }

  const stepStates = stepStatesFrom(events);
  const isTerminal = TERMINAL.has(run.status);

  return (
    <main>
      <div className="row space-between">
        <h1>
          Run <span className="mono">{run.id.slice(0, 8)}…</span>
        </h1>
        <span className={`badge large ${statusClass(run.status)}`}>{run.status}</span>
      </div>
      <p className="muted">
        Created {formatDate(run.created_at)} · Finished {formatDate(run.finished_at)} · Live
        socket: {socketState}
      </p>
      {error && <ErrorBox message={error} />}

      <div className="row">
        <button type="button" onClick={() => onOpenReport(run.id)}>
          View report
        </button>
        <button type="button" onClick={() => onOpenAudit(run.id)}>
          Audit log for this run
        </button>
        {!isTerminal && (
          <button type="button" className="danger" disabled={cancelling} onClick={() => void cancel()}>
            {cancelling ? "Cancelling…" : "Cancel run"}
          </button>
        )}
      </div>

      <Section title="Pipeline">
        <ol className="pipeline">
          {PIPELINE_STEPS.map(({ key, label }) => {
            const state = stepStates.get(key) ?? "pending";
            return (
              <li key={key} className={`pipeline-step ${state}`}>
                <span className="dot" aria-hidden />
                <span>{label}</span>
                <span className="muted">{state}</span>
              </li>
            );
          })}
        </ol>
        {run.status === "approval_required" && (
          <p className="error" role="alert">
            This run is waiting for a human approval. Decide in the Approvals page.
          </p>
        )}
      </Section>

      <Section title="Live events">
        {events.length === 0 ? (
          <EmptyState>
            No events received yet. Polling still refreshes the run status.
          </EmptyState>
        ) : (
          <ul className="events">
            {events.map((entry, index) => (
              <li key={index} className="mono">
                {entry.event}
                {entry.step ? ` · ${entry.step}` : ""}
                {entry.status ? ` · ${entry.status}` : ""}
              </li>
            ))}
          </ul>
        )}
      </Section>
    </main>
  );
}
