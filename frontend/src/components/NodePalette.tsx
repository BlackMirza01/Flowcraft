const DEFAULT_TYPES = [
  { type: 'manual', label: 'Manual Trigger', category: 'trigger' },
  { type: 'schedule', label: 'Schedule', category: 'trigger' },
  { type: 'webhook', label: 'Webhook', category: 'trigger' },
  { type: 'http', label: 'HTTP Request', category: 'action' },
  { type: 'transform', label: 'Transform', category: 'action' },
  { type: 'if', label: 'If / Branch', category: 'logic' },
  { type: 'delay', label: 'Delay', category: 'logic' },
  { type: 'email', label: 'Email (outbox)', category: 'action' },
  { type: 'slack', label: 'Slack (log)', category: 'action' },
  { type: 'llm', label: 'LLM Classifier', category: 'action' },
]

type Props = {
  types?: { type: string; label: string; category: string }[]
  onAdd: (type: string, label: string) => void
}

export function NodePalette({ types = DEFAULT_TYPES, onAdd }: Props) {
  return (
    <aside className="palette">
      <h3>Palette</h3>
      {types.map((t) => (
        <button
          key={t.type}
          type="button"
          className="palette-item"
          draggable
          onDragStart={(e) => {
            e.dataTransfer.setData('application/flowcraft', JSON.stringify(t))
          }}
          onClick={() => onAdd(t.type, t.label)}
        >
          {t.label}
        </button>
      ))}
      <p className="muted" style={{ fontSize: '0.8rem', marginTop: '0.8rem' }}>
        Click or drag onto the canvas.
      </p>
    </aside>
  )
}