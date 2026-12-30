import { useState } from 'react';
import { useNavigate } from 'react-router';
import { ApiClient, ApiError, storeToken } from '../../api/client';

const icons = {
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z',
  folder: 'M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z',
  home: 'M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z',
  code: 'M16 18l6-6-6-6M8 6l-6 6 6 6',
  shield: 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z',
  test: 'M9 11l3 3L22 4M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11',
  cpu: 'M18 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2zm-7 13H7v-4h4v4zm0-6H7V7h4v4zm6 6h-4v-4h4v4zm0-6h-4V7h4v4z',
  alert: 'M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0zM12 9v4M12 17h.01',
  gitPr: 'M18 15l-6-6-6 6M6 9v12M18 9v12',
  gitMerge: 'M18 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 12V3M18 15V3M6 9a9 9 0 0 0 9 9',
  zap: 'M13 2L3 14h9l-1 8 10-12h-9l1-8z',
  server: 'M2 2h20v8H2zM2 14h20v8H2zM6 6h.01M6 18h.01',
  box: 'M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z',
  activity: 'M22 12h-4l-3 9L9 3l-3 9H2',
  settings: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z',
  user: 'M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
  chevronLeft: 'M15 18l-6-6 6-6',
  chevronRight: 'M9 18l6-6-6-6',
  brain: 'M9.5 2A2.5 2.5 0 0 1 12 4.5v15a2.5 2.5 0 0 1-4.96-.46 2.5 2.5 0 0 1-1.49-4.72A2.5 2.5 0 0 1 6.5 9.5a2.5 2.5 0 0 1 3-2.47V2zM14.5 2A2.5 2.5 0 0 0 12 4.5v15a2.5 2.5 0 0 0 4.96-.46 2.5 2.5 0 0 0 1.49-4.72A2.5 2.5 0 0 0 17.5 9.5a2.5 2.5 0 0 0-3-2.47V2z',
  flask: 'M9 3h6M10 3v6l-4 7a2 2 0 0 0 1.73 3h8.54A2 2 0 0 0 18 16l-4-7V3',
  gitBranch: 'M6 3v12M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 9a9 9 0 0 1-9 9',
  layers: 'M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5',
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
    setError(null);
    setLoading(true);
    const client = new ApiClient(null);
    try {
      if (mode === 'register') {
        await client.register(email, password);
      }
      const token = await client.login(email, password);
      storeToken(token);
      navigate('/dashboard');
    } catch (err) {
      setError(
        err instanceof ApiError
          ? mode === 'login' && err.status === 401
            ? 'Invalid email or password. New here? Switch to “Create account” below.'
            : `${err.message} (HTTP ${err.status})`
          : 'Cannot reach the API. Is the backend running on http://localhost:8000?'
      );
    } finally {
      setLoading(false);
    }
  };

  const handleGitHub = () => {
    setError('GitHub SSO is not configured yet — sign in with email and password.');
  };

  return (
    <div className="min-h-screen flex bg-white">
      {/* Left panel */}
      <div className="hidden lg:flex flex-col justify-between w-[480px] bg-navy px-12 py-14 flex-shrink-0">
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
            Analyze, test, review and improve your software with intelligent engineering agents.
          </p>

          {/* Feature list */}
          <div className="space-y-5">
            {[
              { icon: <Icon d={icons.grid} />, title: 'Automated Code Analysis', desc: 'Static analysis + AI-powered insights' },
              { icon: <Icon d={icons.shield} />, title: 'Security Scanning', desc: 'Detect vulnerabilities before they ship' },
              { icon: <Icon d={icons.test} />, title: 'AI Test Generation', desc: 'Generate and run tests automatically' },
              { icon: <Icon d={icons.zap} />, title: 'CI/CD Integration', desc: 'Monitor pipelines and deployments' },
            ].map(f => (
              <div key={f.title} className="flex items-start gap-3">
                <span className="text-lg flex-shrink-0 mt-0.5">{f.icon}</span>
                <div>
                  <div className="text-white text-sm font-semibold">{f.title}</div>
                  <div className="text-sidebar-muted text-xs mt-0.5">{f.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="border-t border-white/10 pt-8">
          <div className="flex -space-x-2 mb-3">
            {['M', 'S', 'J', 'A'].map(l => (
              <div key={l} className="w-8 h-8 rounded-full bg-cyan-accent/20 border-2 border-navy flex items-center justify-center text-cyan-accent text-xs font-bold">
                {l}
              </div>
            ))}
          </div>
          <p className="text-sidebar-muted text-xs">Trusted by 1,200+ engineering teams worldwide</p>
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
              onClick={() => { setMode('login'); setError(null); }}
              className={`py-2 rounded-md text-sm font-semibold border ${mode === 'login' ? 'bg-blue-primary text-white border-blue-primary' : 'bg-white text-slate-600 border-slate-300 hover:bg-slate-50'}`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => { setMode('register'); setError(null); }}
              className={`py-2 rounded-md text-sm font-semibold border ${mode === 'register' ? 'bg-blue-primary text-white border-blue-primary' : 'bg-white text-slate-600 border-slate-300 hover:bg-slate-50'}`}
            >
              Register
            </button>
          </div>

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Email</label>
              <input
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                className="w-full px-3 py-2.5 border border-slate-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary focus:border-blue-primary transition-all"
                placeholder="you@company.dev"
              />
            </div>
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="block text-sm font-medium text-slate-700">Password</label>
                <button type="button" className="text-xs text-blue-primary hover:underline">Forgot password?</button>
              </div>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                className="w-full px-3 py-2.5 border border-slate-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-primary focus:border-blue-primary transition-all"
                placeholder="••••••••"
              />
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
                  Signing in...
                </>
              ) : mode === 'register' ? 'Create account' : 'Sign In'}
            </button>
          </form>

          {mode === 'register' && (
            <p className="text-center text-xs text-slate-400 mt-3">
              Password must be at least 12 characters.
            </p>
          )}
          <p className="text-center text-sm text-slate-500 mt-4">
            {mode === 'login' ? (
              <>No account yet?{' '}
                <button type="button" className="text-blue-primary hover:underline font-medium" onClick={() => { setMode('register'); setError(null); }}>
                  Create one
                </button>
              </>
            ) : (
              <>Already registered?{' '}
                <button type="button" className="text-blue-primary hover:underline font-medium" onClick={() => { setMode('login'); setError(null); }}>
                  Sign in
                </button>
              </>
            )}
          </p>

          <div className="flex items-center gap-3 my-5">
            <div className="flex-1 h-px bg-slate-200" />
            <span className="text-xs text-slate-400">or</span>
            <div className="flex-1 h-px bg-slate-200" />
          </div>

          <button
            onClick={handleGitHub}
            className="w-full py-2.5 px-4 bg-slate-900 hover:bg-slate-800 text-white font-medium text-sm rounded-md transition-colors flex items-center justify-center gap-2 disabled:opacity-70"
          >
            {false ? (
              <svg className="animate-spin" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5"><path d="M21 12a9 9 0 1 1-6.219-8.56" /></svg>
            ) : (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="white">
                <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z" />
              </svg>
            )}
            Continue with GitHub
          </button>

          <p className="text-center text-xs text-slate-400 mt-8">
            By signing in you agree to our{' '}
            <span className="text-blue-primary hover:underline cursor-pointer">Terms of Service</span>
            {' '}and{' '}
            <span className="text-blue-primary hover:underline cursor-pointer">Privacy Policy</span>
          </p>
        </div>
      </div>
    </div>
  );
}
