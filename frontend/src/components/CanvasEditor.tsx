import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  addEdge,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
  type OnConnect,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, type Workflow } from '../api'
import { FlowNodeView, type FlowNodeData } from './FlowNode'
import { NodePalette } from './NodePalette'
import { RunView } from './RunView'
import { SidePanel } from './SidePanel'

const nodeTypes = { flow: FlowNodeView }

function toFlowNodes(nodes: Workflow['nodes']): Node[] {
  return nodes.map((n) => ({
    id: n.id,
    type: 'flow',
    position: n.position || { x: 0, y: 0 },
    data: {
      type: (n.data?.type as string) || n.type || 'manual',
      label: (n.data?.label as string) || n.type || n.id,
      config: (n.data?.config as Record<string, unknown>) || {},
      retries: (n.data?.retries as number) ?? 2,
    } satisfies FlowNodeData,
  }))
}

function toFlowEdges(edges: Workflow['edges']): Edge[] {
  return edges.map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    sourceHandle: e.sourceHandle || undefined,
    targetHandle: e.targetHandle || undefined,
  }))
}

type Props = {
  workflow: Workflow
  onBack: () => void
  onSaved: (wf: Workflow) => void
}

export function CanvasEditor({ workflow, onBack, onSaved }: Props) {
  const [name, setName] = useState(workflow.name)
  const [nodes, setNodes, onNodesChange] = useNodesState(toFlowNodes(workflow.nodes))
  const [edges, setEdges, onEdgesChange] = useEdgesState(toFlowEdges(workflow.edges))
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [showRuns, setShowRuns] = useState(false)
  const [activeRunId, setActiveRunId] = useState<number | null>(null)
  const [types, setTypes] = useState<{ type: string; label: string; category: string }[]>([])
  const [payloadText, setPayloadText] = useState('{"message":"need help with billing refund"}')

  useEffect(() => {
    api.nodeTypes().then(setTypes).catch(() => undefined)
  }, [])

  const selected = useMemo(
    () => nodes.find((n) => n.id === selectedId) || null,
    [nodes, selectedId],
  )

  const onConnect: OnConnect = useCallback(
    (connection: Connection) => setEdges((eds) => addEdge(connection, eds)),
    [setEdges],
  )

  function addNode(type: string, label: string, position?: { x: number; y: number }) {
    const id = `${type}_${Math.random().toString(36).slice(2, 7)}`
    const pos = position || { x: 120 + nodes.length * 24, y: 120 + nodes.length * 18 }
    const config: Record<string, unknown> =
      type === 'http'
        ? { url: 'https://httpbin.org/get', method: 'GET' }
        : type === 'if'
          ? { condition: 'trigger.flag == true' }
          : type === 'slack'
            ? { channel: '#general', text: 'hello from {{ trigger }}' }
            : type === 'delay'
              ? { seconds: 1 }
              : type === 'transform'
                ? { expression: 'trigger' }
                : type === 'llm'
                  ? { text: '{{ trigger.message }}' }
                  : type === 'email'
                    ? { to: 'you@example.com', subject: 'Flowcraft', body: '{{ trigger }}' }
                    : type === 'schedule'
                      ? { cron: '*/5 * * * *' }
                      : {}
    setNodes((ns) => [
      ...ns,
      {
        id,
        type: 'flow',
        position: pos,
        data: { type, label, config, retries: 2 },
      },
    ])
    setSelectedId(id)
  }

  async function save() {
    setError('')
    try {
      const body = {
        name,
        description: workflow.description || '',
        nodes: nodes.map((n) => {
          const d = n.data as FlowNodeData
          return {
            id: n.id,
            type: d.type,
            position: n.position,
            data: {
              type: d.type,
              label: d.label,
              config: d.config || {},
              retries: d.retries ?? 2,
            },
          }
        }),
        edges: edges.map((e) => ({
          id: e.id,
          source: e.source,
          target: e.target,
          sourceHandle: e.sourceHandle || undefined,
          targetHandle: e.targetHandle || undefined,
        })),
      }
      const saved = await api.updateWorkflow(workflow.id, body)
      onSaved(saved)
      setMessage('Saved.')
      setTimeout(() => setMessage(''), 1500)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  async function runNow() {
    setError('')
    try {
      await save()
      let payload: Record<string, unknown> = {}
      try {
        payload = JSON.parse(payloadText || '{}')
      } catch {
        setError('Trigger payload must be JSON')
        return
      }
      const run = await api.startRun(workflow.id, payload)
      setActiveRunId(run.id)
      setShowRuns(true)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  async function makeWebhook() {
    try {
      const wh = await api.createWebhook(workflow.id)
      setMessage(`Webhook ${wh.url_path} secret=${wh.secret}`)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
          <button type="button" className="btn btn-ghost" onClick={onBack}>
            ← Back
          </button>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            style={{ border: 'none', background: 'transparent', fontWeight: 650, fontSize: '1.05rem' }}
          />
        </div>
        <div className="topbar-actions">
          {message && <span className="muted">{message}</span>}
          {error && <span className="error">{error}</span>}
          <button type="button" className="btn" onClick={() => setShowRuns((v) => !v)}>
            Runs
          </button>
          <button type="button" className="btn" onClick={() => void makeWebhook()}>
            Webhook
          </button>
          <button type="button" className="btn" onClick={() => void save()}>
            Save
          </button>
          <button type="button" className="btn btn-primary" onClick={() => void runNow()}>
            Run
          </button>
        </div>
      </header>
      <div className="editor" style={showRuns ? { gridTemplateColumns: '200px 1fr 300px 340px' } : undefined}>
        <NodePalette types={types.length ? types : undefined} onAdd={addNode} />
        <div
          className="canvas-wrap"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            const raw = e.dataTransfer.getData('application/flowcraft')
            if (!raw) return
            const t = JSON.parse(raw) as { type: string; label: string }
            const bounds = (e.target as HTMLElement).closest('.canvas-wrap')?.getBoundingClientRect()
            const position = bounds
              ? { x: e.clientX - bounds.left - 60, y: e.clientY - bounds.top - 20 }
              : undefined
            addNode(t.type, t.label, position)
          }}
        >
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            nodeTypes={nodeTypes}
            onSelectionChange={({ nodes: ns }) => setSelectedId(ns[0]?.id || null)}
            fitView
          >
            <Background gap={18} size={1} />
            <MiniMap pannable zoomable />
            <Controls />
          </ReactFlow>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <SidePanel
            nodeId={selectedId}
            data={(selected?.data as FlowNodeData) || null}
            onChange={(patch) => {
              if (!selectedId) return
              setNodes((ns) =>
                ns.map((n) =>
                  n.id === selectedId
                    ? { ...n, data: { ...(n.data as FlowNodeData), ...patch } }
                    : n,
                ),
              )
            }}
            onDelete={() => {
              if (!selectedId) return
              setNodes((ns) => ns.filter((n) => n.id !== selectedId))
              setEdges((es) =>
                es.filter((e) => e.source !== selectedId && e.target !== selectedId),
              )
              setSelectedId(null)
            }}
          />
          <div className="side" style={{ borderTop: '1px solid var(--line)', flex: '0 0 auto' }}>
            <h3>Trigger payload</h3>
            <textarea
              rows={4}
              value={payloadText}
              onChange={(e) => setPayloadText(e.target.value)}
              style={{ width: '100%', fontFamily: 'var(--mono)', fontSize: '0.78rem' }}
            />
          </div>
        </div>
        {showRuns && (
          <RunView
            workflowId={workflow.id}
            activeRunId={activeRunId}
            onClose={() => setShowRuns(false)}
          />
        )}
      </div>
    </div>
  )
}