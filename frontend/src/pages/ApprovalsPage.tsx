import { useCallback, useEffect, useState } from "react";

import type { ApiClient, Approval } from "../api/client";
import { EmptyState, ErrorBox, Loading, formatDate } from "../components/ui";

interface ApprovalsPageProps {
  client: ApiClient;
  onOpenRun: (runId: string) => void;
}

export function ApprovalsPage({ client, onOpenRun }: ApprovalsPageProps) {
  const [approvals, setApprovals] = useState<Approval[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setApprovals(await client.listApprovals());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load approvals");
    }
  }, [client]);

  useEffect(() => {
    void load();
  }, [load]);

  async function decide(approval: Approval, approve: boolean) {
    setBusyId(approval.id);
    setError(null);
    try {
      if (approve) {
        await client.approve(approval.id);
      } else {
        await client.reject(approval.id);
      }
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to decide approval");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <main>
      <h1>Approvals queue</h1>
      <p className="muted">
        Sensitive actions are never executed automatically. Approving resumes the paused run;
        rejecting cancels it.
      </p>
      {error && <ErrorBox message={error} />}
      {approvals === null && !error ? (
        <Loading label="Loading approvals…" />
      ) : approvals && approvals.length === 0 ? (
        <EmptyState>No pending approvals. 🎉</EmptyState>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Action</th>
              <th>Agent</th>
              <th>Run</th>
              <th>Requested</th>
              <th>Payload</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(approvals ?? []).map((approval) => (
              <tr key={approval.id}>
                <td className="mono">{approval.action}</td>
                <td>{approval.agent}</td>
                <td>
                  {approval.run_id ? (
                    <button type="button" className="link" onClick={() => onOpenRun(approval.run_id as string)}>
                      {approval.run_id.slice(0, 8)}…
                    </button>
                  ) : (
                    "—"
                  )}
                </td>
                <td>{formatDate(approval.created_at)}</td>
                <td>
                  <pre className="code-block mini">{JSON.stringify(approval.payload, null, 2)}</pre>
                </td>
                <td className="actions">
                  <button
                    type="button"
                    className="primary"
                    disabled={busyId === approval.id}
                    onClick={() => void decide(approval, true)}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    className="danger"
                    disabled={busyId === approval.id}
                    onClick={() => void decide(approval, false)}
                  >
                    Reject
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </main>
  );
}
