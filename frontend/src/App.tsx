import { useEffect, useState, type FormEvent } from 'react'
import { api, type Workflow } from './api'
import { CanvasEditor } from './components/CanvasEditor'

type User = { email: string; role: string }

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [email, setEmail] = useState('builder@flowcraft.local')
  const [password, setPassword] = useState('password123')
  const [workflows, setWorkflows] = useState<Workflow[]>([])
  const [templates, setTemplates] = useState<Workflow[]>([])
  const [active, setActive] = useState<Workflow | null>(null)
  const [error, setError] = useState('')
  const [booting, setBooting] = useState(true)

  async function loadHome() {
    const [wfs, tmpls] = await Promise.all([api.listWorkflows(), api.listTemplates()])
    setWorkflows(wfs)
    setTemplates(tmpls)
  }

  useEffect(() => {
    const token = localStorage.getItem(api.tokenKey)
    if (!token) {
      setBooting(false)
      return
    }
    api
      .me()
      .then(async (u) => {
        setUser(u)
        await loadHome()
      })
      .catch(() => api.logout())
      .finally(() => setBooting(false))
  }, [])

  async function onLogin(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      const data = await api.login(email, password)
      setUser({ email: data.email, role: data.role })
      await loadHome()
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    }
  }

  if (booting) {
    return <div className="login-page">Loading…</div>
  }

  if (!user) {
    return (
      <div className="login-page">
        <form className="login-card" onSubmit={onLogin}>
          <h1>
            Flow<span style={{ color: 'var(--accent)' }}>craft</span>
          </h1>
          <p>DIY workflow automation. Canvas, runner, cron, webhooks — the whole engine.</p>
          <div className="field">
            <label>Email</label>
            <input value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" />
          </div>
          <div className="field">
            <label>Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
            />
          </div>
          {error && <p className="error">{error}</p>}
          <button className="btn btn-primary" type="submit" style={{ width: '100%' }}>
            Sign in
          </button>
        </form>
      </div>
    )
  }

  if (active) {
    return (
      <CanvasEditor
        workflow={active}
        onBack={() => {
          setActive(null)
          void loadHome()
        }}
        onSaved={(wf) => setActive(wf)}
      />
    )
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          Flow<span>craft</span>
        </div>
        <div className="topbar-actions">
          <span className="muted">
            {user.email} · {user.role}
          </span>
          <button
            type="button"
            className="btn"
            onClick={async () => {
              const wf = await api.createWorkflow({ name: 'Untitled workflow', nodes: [], edges: [] })
              setActive(wf)
            }}
          >
            New workflow
          </button>
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => {
              api.logout()
              setUser(null)
            }}
          >
            Sign out
          </button>
        </div>
      </header>
      <main className="home">
        <section>
          <h2>Your workflows</h2>
          <div className="wf-grid">
            {workflows.map((w) => (
              <button key={w.id} type="button" className="wf-tile" onClick={() => setActive(w)}>
                <strong>{w.name}</strong>
                <small>{w.description || 'No description'}</small>
              </button>
            ))}
            {!workflows.length && <p className="muted">Nothing here yet — clone a template or start blank.</p>}
          </div>
        </section>
        <section>
          <h2>Templates</h2>
          <div className="wf-grid">
            {templates.map((t) => (
              <button
                key={t.id}
                type="button"
                className="wf-tile"
                onClick={async () => {
                  const wf = await api.cloneTemplate(t.id)
                  setActive(wf)
                }}
              >
                <strong>{t.name}</strong>
                <small>{t.description}</small>
              </button>
            ))}
          </div>
        </section>
      </main>
    </div>
  )
}