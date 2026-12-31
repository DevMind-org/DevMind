export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info';
export type Status = 'open' | 'in_progress' | 'resolved' | 'ignored';
export type PipelineStatus = 'success' | 'failed' | 'running' | 'pending' | 'skipped';
export type AgentStatus = 'ready' | 'running' | 'completed' | 'failed';
export type ModelStatus = 'available' | 'loading' | 'unavailable';

export interface User {
  id: string;
  name: string;
  email: string;
  avatar?: string;
  role: string;
}

export interface Project {
  id: string;
  name: string;
  repo: string;
  language: string;
  framework: string;
  branch?: string;
  quality?: number;
  coverage?: number;
  securityFindings?: number;
  lastAnalysis: string;
  status: 'active' | 'analyzing' | 'needs_attention';
  description?: string;
  technologies: string[];
  lastCommit: string;
  pipelineStatus: PipelineStatus;
}

export interface Issue {
  id: string;
  projectId: string;
  title: string;
  file: string;
  line: number;
  severity: Severity;
  source: string;
  status?: Status;
  ruleId?: string;
  category: 'uncategorized' | 'bug' | 'security' | 'code_quality' | 'testing' | 'ai_finding';
  description: string;
  aiExplanation?: string;
  suggestedFix?: string;
  createdAt: string;
}

export interface TestRun {
  id: string;
  projectId: string;
  name: string;
  status: 'passed' | 'failed' | 'running' | 'pending';
  totalTests: number;
  passed: number;
  failed: number;
  skipped: number;
  coverage: number;
  duration: string;
  environment: string;
  command: string;
  timestamp: string;
  aiGenerated: boolean;
  coverageImprovement?: number;
  logs: string[];
  failedTests: FailedTest[];
}

export interface FailedTest {
  name: string;
  file: string;
  error: string;
  stack?: string;
}

export interface AgentRun {
  id: string;
  projectId: string;
  agentType: string;
  status: AgentStatus;
  model: string;
  prompt?: string;
  inputTokens: number;
  outputTokens: number;
  latency: number;
  toolCalls: number;
  timestamp: string;
  nodes: AgentNode[];
}

export interface AgentNode {
  id: string;
  name: string;
  type: string;
  status: AgentStatus;
  model?: string;
  inputTokens?: number;
  outputTokens?: number;
  latency?: number;
  toolCalls?: number;
  input?: string;
  output?: string;
  children?: string[];
}

export interface Agent {
  id: string;
  projectId: string;
  name: string;
  description: string;
  status: AgentStatus;
  model: string;
  lastRun: string;
  toolCalls: number;
  avgLatency: number;
  totalRuns: number;
}

export interface Model {
  id: string;
  name: string;
  type: 'SLM' | 'LLM';
  baseModel?: string;
  quantization: string;
  status: ModelStatus;
  parameters: string;
  contextLength: number;
  finetuned: boolean;
  trainingMethod?: string;
  dataset?: string;
  latency: number;
  ttft: number;
  tokensPerSec: number;
  memoryGB: number;
  codeCorrectness: number;
  testPassRate: number;
  bugDetection: number;
  securityDetection: number;
  isDefault?: boolean;
}

export interface Evaluation {
  id: string;
  name: string;
  description: string;
  status: 'completed' | 'running' | 'pending';
  createdAt: string;
  models: string[];
  metrics: EvaluationMetric[];
}

export interface EvaluationMetric {
  model: string;
  codeCorrectness: number;
  testPassRate: number;
  bugDetection: number;
  securityDetection: number;
  latency: number;
  ttft: number;
  tokensPerSec: number;
  memoryGB: number;
  tokenConsumption: number;
}

export interface Pipeline {
  id: string;
  projectId: string;
  number: number;
  status: PipelineStatus;
  branch: string;
  commit: string;
  duration: string;
  timestamp: string;
  stages: PipelineStage[];
}

export interface PipelineStage {
  name: string;
  status: PipelineStatus;
  duration: string;
  startedAt?: string;
}

export interface PullRequest {
  id: string;
  projectId: string;
  number: number;
  title: string;
  status: 'open' | 'merged' | 'changes_requested' | 'closed';
  sourceBranch: string;
  targetBranch: string;
  aiReview: 'passed' | 'failed' | 'pending';
  tests: 'passed' | 'failed' | 'pending';
  security: 'passed' | 'failed' | 'pending';
  ci: 'passed' | 'failed' | 'pending';
  author: string;
  createdAt: string;
  additions: number;
  deletions: number;
}

export interface Notification {
  id: string;
  type: 'analysis' | 'security' | 'test' | 'pr' | 'ci' | 'deployment' | 'agent';
  title: string;
  message: string;
  timestamp: string;
  read: boolean;
  projectId?: string;
  severity?: Severity;
}

export interface LLMOpsRun {
  id: string;
  agentType: string;
  model: string;
  promptVersion: string;
  inputTokens: number;
  outputTokens: number;
  ttft: number;
  latency: number;
  toolCalls: number;
  status: 'success' | 'failed' | 'timeout';
  timestamp: string;
  cost: number;
}
