import type { Severity, PipelineStatus, AgentStatus } from '../../types';

// ─── MetricCard ───────────────────────────────────────────────────────────────
interface MetricCardProps {
  label: string;
  value: string | number;
  sub?: string;
  accent?: boolean;
  trend?: 'up' | 'down' | 'neutral';
  color?: string;
}

export function MetricCard({ label, value, sub, accent, color }: MetricCardProps) {
  return (
    <div className={`bg-white border border-slate-200 rounded-lg p-4 ${accent ? 'border-cyan-accent/40' : ''}`}>
      <div className="text-xs font-medium text-slate-500 uppercase tracking-wider mb-1">{label}</div>
      <div className={`text-2xl font-bold leading-tight ${color || 'text-slate-800'}`}>{value}</div>
      {sub && <div className="text-xs text-slate-400 mt-1">{sub}</div>}
    </div>
  );
}

// ─── StatusBadge ─────────────────────────────────────────────────────────────
interface StatusBadgeProps {
  status: PipelineStatus | AgentStatus | 'active' | 'analyzing' | 'needs_attention' | 'open' | 'merged' | 'changes_requested' | 'closed' | 'passed' | 'failed' | 'pending' | 'running' | 'skipped' | 'available' | 'loading' | 'unavailable' | 'ready' | 'completed' | string;
  size?: 'sm' | 'md';
}

const statusConfig: Record<string, { label: string; color: string }> = {
  success: { label: 'Success', color: 'bg-emerald-50 text-emerald-700 border border-emerald-200' },
  passed: { label: 'Passed', color: 'bg-emerald-50 text-emerald-700 border border-emerald-200' },
  active: { label: 'Active', color: 'bg-emerald-50 text-emerald-700 border border-emerald-200' },
  available: { label: 'Available', color: 'bg-emerald-50 text-emerald-700 border border-emerald-200' },
  ready: { label: 'Ready', color: 'bg-emerald-50 text-emerald-700 border border-emerald-200' },
  completed: { label: 'Completed', color: 'bg-emerald-50 text-emerald-700 border border-emerald-200' },
  open: { label: 'Open', color: 'bg-blue-50 text-blue-primary border border-blue-200' },
  merged: { label: 'Merged', color: 'bg-purple-50 text-purple-700 border border-purple-200' },
  failed: { label: 'Failed', color: 'bg-red-50 text-red-600 border border-red-200' },
  needs_attention: { label: 'Needs Attention', color: 'bg-amber-50 text-amber-700 border border-amber-200' },
  analyzing: { label: 'Analyzing', color: 'bg-cyan-accent/10 text-cyan-hover border border-cyan-accent/30' },
  running: { label: 'Running', color: 'bg-blue-50 text-blue-primary border border-blue-200' },
  pending: { label: 'Pending', color: 'bg-slate-100 text-slate-600 border border-slate-200' },
  skipped: { label: 'Skipped', color: 'bg-slate-100 text-slate-500 border border-slate-200' },
  changes_requested: { label: 'Changes Requested', color: 'bg-amber-50 text-amber-700 border border-amber-200' },
  closed: { label: 'Closed', color: 'bg-slate-100 text-slate-600 border border-slate-200' },
  loading: { label: 'Loading', color: 'bg-amber-50 text-amber-700 border border-amber-200' },
  unavailable: { label: 'Unavailable', color: 'bg-red-50 text-red-600 border border-red-200' },
  in_progress: { label: 'In Progress', color: 'bg-blue-50 text-blue-primary border border-blue-200' },
  resolved: { label: 'Resolved', color: 'bg-emerald-50 text-emerald-700 border border-emerald-200' },
  ignored: { label: 'Ignored', color: 'bg-slate-100 text-slate-500 border border-slate-200' },
};

export function StatusBadge({ status, size = 'sm' }: StatusBadgeProps) {
  const cfg = statusConfig[status] || { label: status, color: 'bg-slate-100 text-slate-600 border border-slate-200' };
  const sz = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-sm';
  return (
    <span className={`inline-flex items-center rounded-md font-medium ${sz} ${cfg.color}`}>
      {cfg.label}
    </span>
  );
}

// ─── SeverityBadge ───────────────────────────────────────────────────────────
interface SeverityBadgeProps {
  severity: Severity;
  size?: 'sm' | 'md';
}

const severityConfig: Record<Severity, { color: string }> = {
  critical: { color: 'bg-red-600 text-white' },
  high: { color: 'bg-red-100 text-red-700 border border-red-200' },
  medium: { color: 'bg-amber-100 text-amber-700 border border-amber-200' },
  low: { color: 'bg-slate-100 text-slate-600 border border-slate-200' },
  info: { color: 'bg-blue-50 text-blue-primary border border-blue-200' },
};

export function SeverityBadge({ severity, size = 'sm' }: SeverityBadgeProps) {
  const cfg = severityConfig[severity];
  const sz = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-sm';
  return (
    <span className={`inline-flex items-center rounded font-semibold uppercase tracking-wide ${sz} ${cfg.color}`}>
      {severity}
    </span>
  );
}

// ─── PipelineStageIcon ────────────────────────────────────────────────────────
export function PipelineIcon({ status }: { status: PipelineStatus }) {
  if (status === 'success') return (
    <span className="w-5 h-5 rounded-full bg-emerald-100 border border-emerald-300 flex items-center justify-center flex-shrink-0">
      <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#059669" strokeWidth="3"><polyline points="20 6 9 17 4 12" /></svg>
    </span>
  );
  if (status === 'failed') return (
    <span className="w-5 h-5 rounded-full bg-red-100 border border-red-300 flex items-center justify-center flex-shrink-0">
      <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#dc2626" strokeWidth="3"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg>
    </span>
  );
  if (status === 'running') return (
    <span className="w-5 h-5 rounded-full bg-blue-100 border border-blue-300 flex items-center justify-center flex-shrink-0 animate-spin-slow">
      <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="#0077B6" strokeWidth="3"><path d="M21 12a9 9 0 1 1-6.219-8.56" /></svg>
    </span>
  );
  if (status === 'skipped') return (
    <span className="w-5 h-5 rounded-full bg-slate-100 border border-slate-200 flex items-center justify-center flex-shrink-0">
      <svg width="8" height="8" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" strokeWidth="3"><line x1="5" y1="12" x2="19" y2="12" /></svg>
    </span>
  );
  return (
    <span className="w-5 h-5 rounded-full bg-slate-100 border border-slate-200 flex-shrink-0" />
  );
}

// ─── EmptyState ───────────────────────────────────────────────────────────────
export function EmptyState({ title, description, icon }: { title: string; description: string; icon?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 px-6 text-center">
      {icon && <div className="mb-4 text-slate-300">{icon}</div>}
      <h3 className="text-base font-semibold text-slate-700 mb-1">{title}</h3>
      <p className="text-sm text-slate-500 max-w-xs">{description}</p>
    </div>
  );
}

// ─── LoadingState ─────────────────────────────────────────────────────────────
export function LoadingState({ message = 'Loading...' }: { message?: string }) {
  return (
    <div className="flex items-center justify-center py-16">
      <div className="flex items-center gap-3 text-slate-500">
        <svg className="animate-spin" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M21 12a9 9 0 1 1-6.219-8.56" />
        </svg>
        <span className="text-sm">{message}</span>
      </div>
    </div>
  );
}

// ─── PageHeader ───────────────────────────────────────────────────────────────
interface PageHeaderProps {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  badge?: React.ReactNode;
}

export function PageHeader({ title, subtitle, actions, badge }: PageHeaderProps) {
  return (
    <div className="flex items-start justify-between mb-6">
      <div>
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-bold text-slate-900">{title}</h1>
          {badge}
        </div>
        {subtitle && <p className="text-sm text-slate-500 mt-0.5">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2 flex-shrink-0">{actions}</div>}
    </div>
  );
}

// ─── Button ───────────────────────────────────────────────────────────────────
interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  icon?: React.ReactNode;
  children: React.ReactNode;
}

const btnVariants = {
  primary: 'bg-blue-primary hover:bg-blue-hover text-white border border-blue-primary hover:border-blue-hover shadow-sm',
  secondary: 'bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 shadow-sm',
  ghost: 'bg-transparent hover:bg-slate-100 text-slate-600 border border-transparent',
  danger: 'bg-red-600 hover:bg-red-700 text-white border border-red-600 shadow-sm',
};

const btnSizes = {
  sm: 'px-3 py-1.5 text-xs rounded-md',
  md: 'px-4 py-2 text-sm rounded-md',
  lg: 'px-5 py-2.5 text-sm rounded-md',
};

export function Button({ variant = 'secondary', size = 'md', icon, children, className = '', ...props }: ButtonProps) {
  return (
    <button
      {...props}
      className={`inline-flex items-center gap-1.5 font-medium transition-colors duration-150 disabled:opacity-50 disabled:cursor-not-allowed ${btnVariants[variant]} ${btnSizes[size]} ${className}`}
    >
      {icon}
      {children}
    </button>
  );
}

// ─── Tabs ─────────────────────────────────────────────────────────────────────
interface TabsProps {
  tabs: { id: string; label: string; count?: number }[];
  active: string;
  onChange: (id: string) => void;
}

export function Tabs({ tabs, active, onChange }: TabsProps) {
  return (
    <div className="flex border-b border-slate-200 gap-0">
      {tabs.map(tab => (
        <button
          key={tab.id}
          onClick={() => onChange(tab.id)}
          className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors duration-150 flex items-center gap-2 ${
            active === tab.id
              ? 'border-blue-primary text-blue-primary'
              : 'border-transparent text-slate-500 hover:text-slate-700 hover:border-slate-300'
          }`}
        >
          {tab.label}
          {tab.count !== undefined && (
            <span className={`px-1.5 py-0.5 rounded-full text-xs font-semibold ${active === tab.id ? 'bg-blue-primary/10 text-blue-primary' : 'bg-slate-100 text-slate-500'}`}>
              {tab.count}
            </span>
          )}
        </button>
      ))}
    </div>
  );
}

// ─── Card ─────────────────────────────────────────────────────────────────────
export function Card({ children, className = '' }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`bg-white border border-slate-200 rounded-lg ${className}`}>
      {children}
    </div>
  );
}

// ─── Score ring ───────────────────────────────────────────────────────────────
export function ScoreRing({ score, size = 64, label }: { score: number; size?: number; label?: string }) {
  const r = (size - 8) / 2;
  const circ = 2 * Math.PI * r;
  const pct = score / 100;
  const color = score >= 80 ? '#059669' : score >= 60 ? '#d97706' : '#dc2626';
  return (
    <div className="flex flex-col items-center gap-1">
      <svg width={size} height={size}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#f1f5f9" strokeWidth="6" />
        <circle
          cx={size / 2} cy={size / 2} r={r} fill="none"
          stroke={color} strokeWidth="6"
          strokeDasharray={circ}
          strokeDashoffset={circ * (1 - pct)}
          strokeLinecap="round"
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
        <text x={size / 2} y={size / 2 + 5} textAnchor="middle" fontSize="14" fontWeight="700" fill={color}>{score}</text>
      </svg>
      {label && <span className="text-xs text-slate-500">{label}</span>}
    </div>
  );
}
