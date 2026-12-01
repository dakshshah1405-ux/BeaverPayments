import { useEffect, useState } from 'react'
import { api, ApiError } from '../api'

export interface HandoffView {
  id: number
  status: 'draft' | 'waiting_accept' | 'done' | 'cancelled'
  summary: string
  from_user: { id: number; name: string }
  to_user: { id: number; name: string } | null
  has_reports: boolean
  sent_at: string | null
}
interface Status { handoff: HandoffView | null; open_items: string[] }
interface MemberView { user_id: number; name: string; role: string; status: string }

export async function download(path: string, name: string) {
  const url = URL.createObjectURL(await api.blob(path))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export default function Handoff() {
  const [st, setSt] = useState<Status | null>(null)
  const [blocked, setBlocked] = useState<string[]>([])
  const [summary, setSummary] = useState('')
  const [members, setMembers] = useState<MemberView[]>([])
  const [toUser, setToUser] = useState<number | ''>('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [mode, setMode] = useState('')

  const load = async () => {
    const s = await api.get<Status>('/handoff')
    setSt(s)
    if (s.handoff) setSummary(s.handoff.summary)
  }
  useEffect(() => {
    load()
    api.get<{ members: MemberView[] }>('/members').then((d) => setMembers(d.members))
  }, [])

  const start = async () => {
    setErr('')
    setBlocked([])
    setBusy(true)
    try {
      const r = await api.post<{ handoff: HandoffView; mode: string }>('/handoff')
      setMode(r.mode)
      await load()
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        try {
          const d = JSON.parse(e.message)
          setBlocked(d.open_items ?? [])
          setErr(d.message ?? e.message)
        } catch {
          setErr(e.message)
        }
      } else setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const approve = async () => {
    if (!st?.handoff || toUser === '') return
    setErr('')
    try {
      await api.post(`/handoff/${st.handoff.id}/approve`, { summary, to_user_id: toUser })
      await load()
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  const cancel = async () => {
    if (!st?.handoff) return
    await api.post(`/handoff/${st.handoff.id}/cancel`)
    setSummary('')
    load()
  }

  const h = st?.handoff
  const candidates = members.filter((m) => m.status === 'active' && (m.role === 'officer' || m.role === 'member'))

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Year-End Handoff</h1>
          <div className="muted">Close out the year and hand the treasurer role to the next person.</div>
        </div>
      </div>
      {err && <div className="banner err">{err}</div>}

      {!h && (
        <div className="card">
          <p>The handoff checks for open items first. Pending reimbursements and approved expenses without a receipt have to be resolved before you can hand off.</p>
          {blocked.length > 0 && (
            <ul>{blocked.map((b, i) => <li key={i}>{b}</li>)}</ul>
          )}
          <button className="primary" disabled={busy} onClick={start}>
            {busy ? <><span className="spinner" /> Checking…</> : 'Start Year-End Handoff'}
          </button>
        </div>
      )}

      {h?.status === 'draft' && (
        <div className="card">
          <div className="banner agent">
            <span className="pill agent">Audit Agent</span>{' '}
            {mode === 'manual' ? 'AI is offline, so this is a template with the numbers filled in. Add the notes yourself.' : 'Drafted this summary from the year\'s records. Check it and edit anything before approving.'}
          </div>
          <label className="field"><span>Handoff summary</span>
            <textarea rows={14} value={summary} onChange={(e) => setSummary(e.target.value)} />
          </label>
          <div className="form-grid" style={{ marginTop: 12 }}>
            <label className="field"><span>Incoming treasurer</span>
              <select value={toUser} onChange={(e) => setToUser(e.target.value ? Number(e.target.value) : '')}>
                <option value="">Pick a member…</option>
                {candidates.map((m) => <option key={m.user_id} value={m.user_id}>{m.name} ({m.role})</option>)}
              </select>
            </label>
          </div>
          <div className="row">
            <button className="primary" disabled={!summary.trim() || toUser === ''} onClick={approve}>Approve summary and hand off</button>
            <button onClick={cancel}>Cancel handoff</button>
          </div>
          <p className="muted small">Approving saves the audit report (PDF and CSV) and asks the incoming treasurer to accept. You stay treasurer until they do.</p>
        </div>
      )}

      {h?.status === 'waiting_accept' && (
        <div className="card">
          <h2>Waiting for {h.to_user?.name} to accept</h2>
          <p className="muted">Sent {h.sent_at && new Date(h.sent_at).toLocaleDateString()}. You stay treasurer until they accept. A reminder goes out if they haven't answered in 7 days.</p>
          <div className="row">
            <button onClick={() => download(`/handoff/${h.id}/report.pdf`, `audit_report_${h.id}.pdf`)}>Download audit report (PDF)</button>
            <button onClick={() => download(`/handoff/${h.id}/report.csv`, `audit_report_${h.id}.csv`)}>Download expenses (CSV)</button>
            <button onClick={cancel}>Cancel handoff</button>
          </div>
          <h3>Summary</h3>
          <div style={{ whiteSpace: 'pre-wrap' }} className="small">{h.summary}</div>
        </div>
      )}
    </>
  )
}
