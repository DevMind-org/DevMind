import { useState } from "react";
import type { FormEvent } from "react";

import { ApiClient, ApiError } from "../api/client";
import { ErrorBox } from "../components/ui";

interface LoginPageProps {
  onLoggedIn: (token: string) => void;
}

export function LoginPage({ onLoggedIn }: LoginPageProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    const client = new ApiClient(null);
    try {
      if (mode === "register") {
        await client.register(email, password);
      }
      const token = await client.login(email, password);
      onLoggedIn(token);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? `${err.message} (HTTP ${err.status})`
          : "Cannot reach the API. Is the backend running?",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="centered">
      <form className="card login-card" onSubmit={submit}>
        <h1>Efficient SLM Assistant</h1>
        <div className="row">
          <button
            type="button"
            className={mode === "login" ? "primary" : ""}
            onClick={() => setMode("login")}
          >
            Log in
          </button>
          <button
            type="button"
            className={mode === "register" ? "primary" : ""}
            onClick={() => setMode("register")}
          >
            Register
          </button>
        </div>
        <label>
          Email
          <input
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="email"
          />
        </label>
        <label>
          Password
          <input
            type="password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
          />
        </label>
        {error && <ErrorBox message={error} />}
        <button type="submit" className="primary" disabled={busy}>
          {busy ? "Please wait…" : mode === "login" ? "Log in" : "Create account"}
        </button>
        {mode === "register" && (
          <p className="muted">Password must be at least 12 characters.</p>
        )}
      </form>
    </main>
  );
}
