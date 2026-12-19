import type { LLMOpsRun } from '../../types';

export const mockLLMOpsRuns: LLMOpsRun[] = [
  { id: 'llm-9281', agentType: 'Code Analysis', model: 'Qwen-Finetuned-v3', promptVersion: 'code-review-v7', inputTokens: 2481, outputTokens: 1293, ttft: 0.62, latency: 2.83, toolCalls: 6, status: 'success', timestamp: '2024-01-15T14:02:00Z', cost: 0.0018 },
  { id: 'llm-9280', agentType: 'Test Generation', model: 'Qwen-Finetuned-v3', promptVersion: 'test-gen-v4', inputTokens: 4160, outputTokens: 2107, ttft: 0.71, latency: 4.21, toolCalls: 8, status: 'success', timestamp: '2024-01-15T14:05:00Z', cost: 0.0031 },
  { id: 'llm-9279', agentType: 'Debugging', model: 'Phi-Finetuned-v2', promptVersion: 'debug-v3', inputTokens: 2000, outputTokens: 1000, ttft: 0.41, latency: 1.94, toolCalls: 5, status: 'success', timestamp: '2024-01-15T14:08:00Z', cost: 0.0012 },
  { id: 'llm-9278', agentType: 'Code Review', model: 'Qwen-Finetuned-v3', promptVersion: 'code-review-v7', inputTokens: 3842, outputTokens: 1472, ttft: 0.68, latency: 3.87, toolCalls: 7, status: 'success', timestamp: '2024-01-15T14:11:00Z', cost: 0.0026 },
  { id: 'llm-9277', agentType: 'Code Analysis', model: 'Qwen-Finetuned-v3', promptVersion: 'code-review-v6', inputTokens: 3100, outputTokens: 1580, ttft: 0.74, latency: 3.22, toolCalls: 6, status: 'success', timestamp: '2024-01-15T10:30:00Z', cost: 0.0022 },
  { id: 'llm-9276', agentType: 'Test Generation', model: 'Phi-Finetuned-v2', promptVersion: 'test-gen-v3', inputTokens: 2890, outputTokens: 1420, ttft: 0.38, latency: 2.61, toolCalls: 5, status: 'failed', timestamp: '2024-01-15T09:15:00Z', cost: 0.0009 },
  { id: 'llm-9275', agentType: 'Documentation', model: 'Phi-Finetuned-v2', promptVersion: 'doc-gen-v2', inputTokens: 1820, outputTokens: 3240, ttft: 0.44, latency: 3.12, toolCalls: 4, status: 'success', timestamp: '2024-01-14T16:00:00Z', cost: 0.0014 },
  { id: 'llm-9274', agentType: 'Code Analysis', model: 'Qwen-Base', promptVersion: 'code-review-v5', inputTokens: 4820, outputTokens: 1293, ttft: 0.89, latency: 5.41, toolCalls: 3, status: 'success', timestamp: '2024-01-14T14:30:00Z', cost: 0.0031 },
  { id: 'llm-9273', agentType: 'DevOps Analysis', model: 'Qwen-Base', promptVersion: 'devops-v1', inputTokens: 2140, outputTokens: 840, ttft: 0.92, latency: 4.18, toolCalls: 4, status: 'success', timestamp: '2024-01-14T11:00:00Z', cost: 0.0019 },
  { id: 'llm-9272', agentType: 'Test Generation', model: 'Qwen-Finetuned-v3', promptVersion: 'test-gen-v4', inputTokens: 3920, outputTokens: 2280, ttft: 0.65, latency: 3.94, toolCalls: 7, status: 'success', timestamp: '2024-01-14T09:45:00Z', cost: 0.0028 },
];

export const mockTokenUsageOverTime = Array.from({ length: 14 }, (_, i) => {
  const date = new Date('2024-01-02');
  date.setDate(date.getDate() + i);
  return {
    date: date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    input: Math.floor(18000 + Math.random() * 12000),
    output: Math.floor(8000 + Math.random() * 6000),
  };
});

export const mockLatencyOverTime = Array.from({ length: 14 }, (_, i) => {
  const date = new Date('2024-01-02');
  date.setDate(date.getDate() + i);
  return {
    date: date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    p50: +(2.1 + Math.random() * 0.8).toFixed(2),
    p95: +(3.4 + Math.random() * 1.2).toFixed(2),
    p99: +(4.8 + Math.random() * 1.4).toFixed(2),
  };
});
