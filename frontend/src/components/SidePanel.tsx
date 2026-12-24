import type { FlowNodeData } from './FlowNode'

type Props = {
  nodeId: string | null
  data: FlowNodeData | null
  onChange: (patch: Partial<FlowNodeData> & { config?: Record<string, unknown> }) => void
  onDelete: () => void
}

function configField(type: string): { key: string; label: string; multiline?: boolean }[] {
  switch (type) {
    case 'http':
      return [
        { key: 'url', label: 'URL' },
        { key: 'method', label: 'Method' },
      ]
    case 'transform':
      return [{ key: 'expression', label: 'JMESPath', multiline: true }]
    case 'if':
      return [{ key: 'condition', label: 'Condition (Jinja)', multiline: true }]
    case 'delay':
      return [{ key: 'seconds', label: 'Seconds' }]
    case 'email':
      return [
        { key: 'to', label: 'To' },
        { key: 'subject', label: 'Subject' },
        { key: 'body', label: 'Body', multiline: true },
      ]
    case 'slack':
      return [
        { key: 'channel', label: 'Channel' },
        { key: 'text', label: 'Text', multiline: true },
      ]
    case 'llm':
      return [{ key: 'text', label: 'Text / prompt', multiline: true }]
    case 'schedule':
      return [{ key: 'cron', label: 'Cron' }]
    default:
      return []
  }
}

export function SidePanel({ nodeId, data, onChange, onDelete }: Props) {
  if (!nodeId || !data) {
    return (
      <aside className="side">
        <h3>Inspector</h3>
        <p className="muted">Select a node to edit its config. Expressions use Jinja2 — keep it simple.</p>
      </aside>
    )
  }

  const cfg = data.config || {}
  const fields = configField(data.type)

  return (
    <aside className="side">
      <h3>{data.label || data.type}</h3>
      <div className="field">
        <label>Label</label>
        <input
          value={data.label || ''}
          onChange={(e) => onChange({ label: e.target.value })}
        />
      </div>
      <div className="field">
        <label>Type</label>
        <input value={data.type} disabled />
      </div>
      {fields.map((f) => (
        <div className="field" key={f.key}>
          <label>{f.label}</label>
          {f.multiline ? (
            <textarea
              rows={4}
              value={String(cfg[f.key] ?? '')}
              onChange={(e) =>
                onChange({ config: { ...cfg, [f.key]: e.target.value } })
              }
            />
          ) : (
            <input
              value={String(cfg[f.key] ?? '')}
              onChange={(e) =>
                onChange({ config: { ...cfg, [f.key]: e.target.value } })
              }
            />
          )}
        </div>
      ))}
      <div className="field">
        <label>Retries</label>
        <input
          type="number"
          min={0}
          value={data.retries ?? 2}
          onChange={(e) => onChange({ retries: Number(e.target.value) })}
        />
      </div>
      <button type="button" className="btn btn-danger" onClick={onDelete}>
        Delete node
      </button>
    </aside>
  )
}