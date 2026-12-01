import { useEffect, useState } from 'react'
import { api, setToken } from '../api'

interface DevUser { id: number; name: string; role: string; org: string; invited?: boolean }

export default function Login({ onLogin }: { onLogin: () => void }) {
  const [users, setUsers] = useState<DevUser[]>([])
  const [err, setErr] = useState('')

  useEffect(() => {
    api.get<DevUser[]>('/auth/dev-users').then(setUsers).catch((e) => setErr(String(e.message || e)))
  }, [])

  const pick = async (id: number) => {
    try {
      const { token } = await api.post<{ token: string }>('/auth/dev-login', { user_id: id })
      setToken(token)
      onLogin()
    } catch (e) {
      setErr(String((e as Error).message))
    }
  }

  return (
    <div className="login">
      <div className="card">
        <div className="row" style={{ marginBottom: 12 }}>
          <img src="/logo.svg" alt="" width={40} height={40} />
          <div>
            <h1>BeaverPayments</h1>
            <div className="muted small">Budgets, UPAC requests and reimbursements for student orgs</div>
          </div>
        </div>
        <p className="muted small">
          Demo sign-in: pick an account. (Penn State Microsoft sign-in needs a university app registration and is
          switched off for the demo.)
        </p>
        {err && <div className="banner err">Can't reach the server: {err}</div>}
        <div className="user-pick">
          {users.map((u) => (
            <button key={u.id} onClick={() => pick(u.id)}>
              <span><strong>{u.name}</strong></span>
              <span className="pill">{u.role === 'viewer' ? 'former treasurer' : u.invited ? `${u.role} (invited)` : u.role}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
