const TOKEN_KEY = 'flowcraft_token'

export type Role = 'admin' | 'builder' | 'viewer'

export interface Workflow {
  id: number
  name: string
  description: string
  nodes: FlowNode[]
  edges: FlowEdge[]
  version: number
  is_template: boolean
}

export interface FlowNode {
  id: string
  type?: string
  position: { x: number; y: number }
  data: Record<string, unknown>
}

export interface FlowEdge {
  id: string
  source: string
  target: string
  sourceHandle?: string | null
  targetHandle?: string | null
}

export interface Run {
  id: number
  workflow_id: number
  status: string
  trigger_type: string
  trigger_payload: string
  error: string | null
  started_at: string | null
  finished_at: string | null
  created_at: string | null
  steps: StepRun[]
}

export interface StepRun {
  id: number
  node_id: string
  node_type: string
  status: string
  attempt: number
  input_json: string
  output_json: string
  error: string | null
  duration_ms: number | null
}

function authHeaders(): HeadersInit {
  const token = localStorage.getItem(TOKEN_KEY)
  return token ? { Authorization: `Bearer ${token}` } : {}
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(authHeaders() as Record<string, string>),
    ...((init.headers as Record<string, string>) || {}),
  }
  const res = await fetch(path, { ...init, headers })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = body.detail || JSON.stringify(body)
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  if (res.status === 204) return undefined as T
  return res.json()
}

export const api = {
  tokenKey: TOKEN_KEY,

  async login(email: string, password: string) {
    const data = await req<{ access_token: string; role: Role; email: string }>(
      '/api/auth/login',
      { method: 'POST', body: JSON.stringify({ email, password }) },
    )
    localStorage.setItem(TOKEN_KEY, data.access_token)
    return data
  },

  logout() {
    localStorage.removeItem(TOKEN_KEY)
  },

  me() {
    return req<{ id: number; email: string; role: Role }>('/api/auth/me')
  },

  listWorkflows() {
    return req<Workflow[]>('/api/workflows')
  },

  getWorkflow(id: number) {
    return req<Workflow>(`/api/workflows/${id}`)
  },

  createWorkflow(body: Partial<Workflow> & { name: string }) {
    return req<Workflow>('/api/workflows', {
      method: 'POST',
      body: JSON.stringify({
        name: body.name,
        description: body.description || '',
        nodes: body.nodes || [],
        edges: body.edges || [],
      }),
    })
  },

  updateWorkflow(id: number, body: { name: string; description: string; nodes: FlowNode[]; edges: FlowEdge[] }) {
    return req<Workflow>(`/api/workflows/${id}`, {
      method: 'PUT',
      body: JSON.stringify(body),
    })
  },

  deleteWorkflow(id: number) {
    return req<void>(`/api/workflows/${id}`, { method: 'DELETE' })
  },

  listTemplates() {
    return req<Workflow[]>('/api/templates')
  },

  cloneTemplate(templateId: number) {
    return req<Workflow>(`/api/workflows/clone-template/${templateId}`, { method: 'POST' })
  },

  nodeTypes() {
    return req<{ type: string; label: string; category: string }[]>('/api/node-types')
  },

  startRun(workflowId: number, trigger_payload: Record<string, unknown> = {}) {
    return req<Run>(`/api/workflows/${workflowId}/runs`, {
      method: 'POST',
      body: JSON.stringify({ trigger_payload }),
    })
  },

  listRuns(workflowId: number) {
    return req<Run[]>(`/api/workflows/${workflowId}/runs`)
  },

  getRun(runId: number) {
    return req<Run>(`/api/runs/${runId}`)
  },

  rerun(runId: number) {
    return req<Run>(`/api/runs/${runId}/rerun`, { method: 'POST' })
  },

  createWebhook(workflowId: number) {
    return req<{ id: number; path_token: string; secret: string; url_path: string }>(
      `/api/workflows/${workflowId}/webhooks`,
      { method: 'POST' },
    )
  },

  listWebhooks(workflowId: number) {
    return req<{ id: number; path_token: string; secret: string; url_path: string }[]>(
      `/api/workflows/${workflowId}/webhooks`,
    )
  },
}