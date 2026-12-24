import { Handle, Position, type NodeProps } from '@xyflow/react'

export type FlowNodeData = {
  type: string
  label: string
  config?: Record<string, unknown>
  retries?: number
}

const KIND_COLOR: Record<string, string> = {
  manual: '#0f766e',
  schedule: '#0369a1',
  webhook: '#7c3aed',
  http: '#c2410c',
  transform: '#0f766e',
  if: '#a16207',
  delay: '#475569',
  email: '#be123c',
  slack: '#1164a3',
  llm: '#0f766e',
}

export function FlowNodeView({ data, selected }: NodeProps) {
  const d = data as FlowNodeData
  const color = KIND_COLOR[d.type] || '#334155'
  const isIf = d.type === 'if'

  return (
    <div className={`flow-node ${selected ? 'selected' : ''}`} style={{ borderColor: color }}>
      <Handle type="target" position={Position.Left} />
      <div className="kind" style={{ color }}>
        {d.type}
      </div>
      <div className="label">{d.label || d.type}</div>
      {isIf ? (
        <>
          <Handle type="source" position={Position.Right} id="true" style={{ top: '30%' }} />
          <Handle type="source" position={Position.Right} id="false" style={{ top: '70%' }} />
        </>
      ) : (
        <Handle type="source" position={Position.Right} />
      )}
    </div>
  )
}