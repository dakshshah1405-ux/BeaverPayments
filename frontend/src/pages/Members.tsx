import { useEffect, useState } from 'react'
import { api } from '../api'

interface MemberView { id: number; user_id: number; name: string; email: string; role: string; status: string }
interface Data { members: MemberView[]; history: { action: string; detail: string; at: string }[] }

const ROLES = ['officer', 'member', 'adviser']

export default function Members() {
  const [data, setData] = useState<Data>({ members: [], history: [] })
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [role, setRole] = useState('member')
  const [msg, setMsg] = useState<{ kind: 'ok' | 'warn' | 'err'; text: string } | null>(null)

  const load = () => api.get<Data>('/members').then(setData)
  useEffect(() => { load() }, [])

  const invite = async () => {
    setMsg(null)
    try {
      const r = await api.post<MemberView & { warning: string | null }>('/members', { name, email, role })
      setMsg(r.warning ? { kind: 'warn', text: `Invite saved. ${r.warning}` } : { kind: 'ok', text: `${r.name} was invited as ${r.role}.` })
      setName('')
      setEmail('')
      load()
    } catch (e) {
      setMsg({ kind: 'err', text: (e as Error).message })
    }
  }
  const change = async (m: MemberView, newRole: string) => {
    setMsg(null)
    try {
      await api.put(`/members/${m.id}`, { role: newRole })
      load()
    } catch (e) {
      setMsg({ kind: 'err', text: (e as Error).message })
    }
  }
  const remove = async (m: MemberView) => {
    if (!confirm(`Remove ${m.name} from the organization?`)) return
    try {
      await api.del(`/members/${m.id}`)
      load()
    } catch (e) {
      setMsg({ kind: 'err', text: (e as Error).message })
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Members</h1>
          <div className="muted">Invite people and set their roles. The treasurer role changes only through the Year-End Handoff.</div>
        </div>
      </div>

      <div className="card">
        <h2>Invite someone</h2>
        <div className="form-grid">
          <label className="field"><span>Name</span><input value={name} onChange={(e) => setName(e.target.value)} /></label>
          <label className="field"><span>Penn State email</span><input value={email} placeholder="abc1234@psu.edu" onChange={(e) => setEmail(e.target.value)} /></label>
          <label className="field"><span>Role</span>
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              {ROLES.map((r) => <option key={r}>{r}</option>)}
            </select>
          </label>
        </div>
        {email && !email.trim().toLowerCase().endsWith('@psu.edu') && (
          <div className="banner warn">This is not a psu.edu address. Members should use their Penn State email.</div>
        )}
        {msg && <div className={`banner ${msg.kind}`}>{msg.text}</div>}
        <button className="primary" disabled={!name.trim() || !email.trim()} onClick={invite}>Send invite</button>
        <p className="muted small">For now the invite shows up in the app (the person joins the first time they sign in). Email invites come with Penn State sign-in.</p>
      </div>

      <div className="card">
        <table>
          <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th /></tr></thead>
          <tbody>
            {data.members.map((m) => {
              const fixed = m.role === 'treasurer' || m.role === 'viewer'
              return (
                <tr key={m.id}>
                  <td>{m.name}</td>
                  <td className="muted">{m.email}</td>
                  <td>
                    {fixed ? <span className="pill">{m.role === 'viewer' ? 'former treasurer (read-only)' : 'treasurer'}</span> : (
                      <select aria-label={`Role for ${m.name}`} value={m.role} onChange={(e) => change(m, e.target.value)}>
                        {ROLES.map((r) => <option key={r}>{r}</option>)}
                      </select>
                    )}
                  </td>
                  <td><span className="pill">{m.status}</span></td>
                  <td>{!fixed && <button className="danger" onClick={() => remove(m)}>Remove</button>}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {data.history.length > 0 && (
        <div className="card">
          <h2>Role changes</h2>
          {data.history.map((h, i) => (
            <div key={i} className="small" style={{ padding: '4px 0' }}>
              <span className="muted">{new Date(h.at).toLocaleString()}</span> · {h.detail}
            </div>
          ))}
        </div>
      )}
    </>
  )
}
