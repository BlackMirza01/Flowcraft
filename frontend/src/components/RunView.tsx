import { useEffect, useState } from 'react'
import { api, type Run } from '../api'

type Props = {
  workflowId: number
  activeRunId: number | null
  onClose: () => void
}

export function RunView({ workflowId, activeRunId, onClose }: Props) {
  const [runs, setRuns] = useState<Run[]>([])
  const [selected, setSelected] = useState<Run | null>(null)
  const [error, setError] = useState('')

  async function refresh() {
    try {
      const list = await api.listRuns(workflowId)
      setRuns(list)
      if (activeRunId) {
        const detail = await api.getRun(activeRunId)
        setSelected(detail)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  useEffect(() => {
    void refresh()
    const t = setInterval(() => {
      void refresh()
    }, 1500)
    return () => clearInterval(t)
  }, [workflowId, activeRunId])

  return (
    <aside className="side" style={{ width: 340, borderLeft: '1px solid var(--line)' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h3>Runs</h3>
        <button type="button" className="btn btn-ghost" onClick={onClose}>
          Close
        </button>
      </div>
      {error && <p className="error">{error}</p>}
      <div className="runs-list">
        {runs.map((r) => (
          <button
            key={r.id}
            type="button"
            className="run-row"
            onClick={() => setSelected(r)}
          >
            <strong>#{r.id}</strong>{' '}
            <span className={`status-pill ${r.status}`}>{r.status}</span>
            <div className="muted" style={{ fontSize: '0.8rem' }}>
              {r.trigger_type}
            </div>
          </button>
        ))}
      </div>
      {selected && (
        <div style={{ marginTop: '1rem' }}>
          <div style={{ display: 'flex', gap: '0.4rem', marginBottom: '0.6rem' }}>
            <span className={`status-pill ${selected.status}`}>{selected.status}</span>
            <button
              type="button"
              className="btn"
              onClick={async () => {
                const r = await api.rerun(selected.id)
                setSelected(r)
                await refresh()
              }}
            >
              Re-run
            </button>
          </div>
          {selected.error && <p className="error">{selected.error}</p>}
          {(selected.steps || []).map((s) => (
            <div key={s.id} style={{ marginBottom: '0.7rem' }}>
              <div>
                <strong>{s.node_id}</strong> <span className="muted">{s.node_type}</span>{' '}
                <span className={`status-pill ${s.status}`}>{s.status}</span>
                {s.duration_ms != null && (
                  <span className="muted"> {Math.round(s.duration_ms)}ms</span>
                )}
              </div>
              {s.error && <div className="error">{s.error}</div>}
              <div className="mono">{s.output_json}</div>
            </div>
          ))}
        </div>
      )}
    </aside>
  )
}