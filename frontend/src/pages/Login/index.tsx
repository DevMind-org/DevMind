import { useState } from 'react';
import { useNavigate } from 'react-router';
import { ApiClient, ApiError, storeToken } from '../../api/client';

const icons = {
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z',
  shield: 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z',
  test: 'M9 11l3 3L22 4M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11',
  zap: 'M13 2L3 14h9l-1 8 10-12h-9l1-8z',
}

const Icon = ({ d, size = 25 }: { d: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);
export default function Login() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    if (mode === 'register' && new TextEncoder().encode(password).length > 72) {
      setError('Password must be at most 72 UTF-8 bytes.');
      return;
    }
    setError(null);
    setLoading(true);
    const client = new ApiClient(null);
    try {
      if (mode === 'register') {
        await client.register(email.trim(), password);
        // If signing in fails, retry login without creating the account twice.
        setMode('login');
      }
      const token = await client.login(email.trim(), password);
      storeToken(token);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? mode === 'login' && err.status === 401
            ? 'Invalid email or password. New here? Select Register.'
            : `${err.message} (HTTP ${err.status})`
          : 'Cannot reach the DevMind API. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-white">
      {/* Left panel */}
      <div className="hidden lg:flex flex-col justify-center w-[480px] bg-navy px-12 py-14 flex-shrink-0">
        <div>
          <div className="flex items-center gap-3 mb-16">
            <div className="w-9 h-9 rounded-lg bg-cyan-accent flex items-center justify-center">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#03045E" strokeWidth="2.5">
                <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" />
              </svg>
            </div>
            <div>
              <div className="text-white font-bold text-xl leading-tight">DevMind</div>
              <div className="text-sidebar-muted text-xs">AI Software Engineering Platform</div>
            </div>
          </div>
          <h2 className="text-3xl font-bold text-white leading-tight mb-4">
            AI-powered<br />software engineering
          </h2>
          <p className="text-sidebar-text text-base leading-relaxed mb-10">
            Choose an agent and a prompt. Reuse a previous report or start from your project files.
          </p>

          {/* Feature list */}
          <div className="space-y-5">
            {[
              { icon: <Icon d={icons.grid} />, title: 'Code Analysis', desc: 'Inspect source files and identify issues' },
              { icon: <Icon d={icons.shield} />, title: 'Code Review', desc: 'Review findings and read comments by file' },
              { icon: <Icon d={icons.test} />, title: 'Test Generation', desc: 'Generate tests from a code analysis report' },
              { icon: <Icon d={icons.zap} />, title: 'DevOps', desc: 'Review build and deployment configuration' },
            ].map(f => (
              <div key={f.title} className="flex items-start gap-3">
                <span className="text-cyan-accent text-lg flex-shrink-0 mt-0.5">{f.icon}</span>
                <div>
                  <div className="text-white text-sm font-semibold">{f.title}</div>
                  <div className="text-sidebar-muted text-xs mt-0.5">{f.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Right panel */}
      <div className="flex-1 flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          {/* Mobile logo */}
          <div className="flex items-center gap-2 mb-8 lg:hidden">
            <div className="w-8 h-8 rounded-md bg-navy flex items-center justify-center">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#00B4D8" strokeWidth="2.5">
                <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" />
              </svg>
            </div>
            <span className="font-bold text-navy text-lg">DevMind</span>
          </div>

          <h1 className="text-2xl font-bold text-slate-900 mb-1">
            {mode === 'login' ? 'Welcome back' : 'Create your account'}
          </h1>
          <p className="text-slate-500 text-sm mb-8">
            {mode === 'login' ? 'Sign in to your workspace' : 'Register to start analyzing repositories'}
          </p>

          <div className="grid grid-cols-2 gap-2 mb-6">
            <button
              type="button"
              disabled={loading}
              aria-pressed={mode === 'login'}
              onClick={() => { setMode('login'); setError(null); }}
              className={`py-2 rounded-md text-sm font-semibold border ${mode === 'login' ? 'bg-blue-primary text-white border-blue-primary' : 'bg-white text-slate-600 border-slate-300 hover:bg-slate-50'}`}
            >
              Login
            </button>
            <button
              type="button"
              disabled={loading}
              aria-pressed={mode === 'register'}
              onClick={() => { setMode('register'); setError(null); }}
              className={`py-2 rounded-md text-sm font-semibold border ${mode === 'register' ? 'bg-blue-primary text-white border-blue-primary' : 'bg-white text-slate-600 border-slate-300 hover:bg-slate-50'}`}
            >
              Register
            </button>
          </div>

          <form onSubmit={handleLogin} aria-busy={loading} className="space-y-4">
            <div>
              <label htmlFor="email" className="block text-sm font-medium text-slate-700 mb-1.5">Email</label>
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="username"
                required
                disabled={loading}
                value={email}
                onChange={e => setEmail(e.target.value)}
                className="w-full px-3 py-2.5 border border-slate-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary focus:border-blue-primary transition-all"
                placeholder="Email address"
              />
            </div>
            <div>
              <label htmlFor="password" className="block text-sm font-medium text-slate-700 mb-1.5">Password</label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
                minLength={mode === 'register' ? 12 : 1}
                aria-describedby={mode === 'register' ? 'password-hint' : undefined}
                required
                disabled={loading}
                value={password}
                onChange={e => setPassword(e.target.value)}
                className="w-full px-3 py-2.5 border border-slate-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary focus:border-blue-primary transition-all"
                placeholder="••••••••"
              />
              {mode === 'register' && (
                <p id="password-hint" className="text-xs text-slate-500 mt-1.5">
                  Use at least 12 characters, up to 72 UTF-8 bytes.
                </p>
              )}
            </div>

            {error && (
              <div role="alert" className="px-3 py-2 rounded-md bg-red-50 border border-red-200 text-red-700 text-sm">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 bg-blue-primary hover:bg-blue-hover text-white font-semibold text-sm rounded-md transition-colors flex items-center justify-center gap-2 disabled:opacity-70"
            >
              {loading ? (
                <>
                  <svg className="animate-spin" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5"><path d="M21 12a9 9 0 1 1-6.219-8.56" /></svg>
                  {mode === 'register' ? 'Creating account…' : 'Signing in…'}
                </>
              ) : mode === 'register' ? 'Create account' : 'Sign In'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
