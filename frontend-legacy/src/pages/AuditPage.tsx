import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";

import type { ApiClient, AuditLog } from "../api/client";
import { EmptyState, ErrorBox, Loading, formatDate } from "../components/ui";

interface AuditPageProps {
  client: ApiClient;
  initialRunId?: string;
}

export function AuditPage({ client, initialRunId }: AuditPageProps) {
  const [events, setEvents] = useState<AuditLog[] | null>(null);
  const [runId, setRunId] = useState(initialRunId ?? "");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async (filterRunId: string) => {
      setError(null);
      try {
        setEvents(await client.listAudit(filterRunId.trim() || undefined, 200));
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load audit log");
      }
    },
    [client],
  );

  useEffect(() => {
    void load(initialRunId ?? "");
  }, [load, initialRunId]);

  function submit(event: FormEvent) {
    event.preventDefault();
    void load(runId);
  }

  return (
    <main>
      <h1>Audit log</h1>
      <form className="row-form card" onSubmit={submit}>
        <label>
          Filter by run ID (optional)
          <input
            value={runId}
            onChange={(event) => setRunId(event.target.value)}
            placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
          />
        </label>
        <button type="submit" className="primary">
          Filter
        </button>
      </form>
      {error && <ErrorBox message={error} />}
      {events === null && !error ? (
        <Loading label="Loading audit events…" />
      ) : events && events.length === 0 ? (
        <EmptyState>No audit events for this filter.</EmptyState>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Agent</th>
              <th>Action</th>
              <th>Decision</th>
              <th>Status</th>
              <th>Run</th>
            </tr>
          </thead>
          <tbody>
            {(events ?? []).map((entry) => (
              <tr key={entry.id}>
                <td>{formatDate(entry.created_at)}</td>
                <td>{entry.agent}</td>
                <td className="mono">{entry.action}</td>
                <td>{entry.decision}</td>
                <td>{entry.status}</td>
                <td className="mono">{entry.run_id ? entry.run_id.slice(0, 8) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </main>
  );
}
