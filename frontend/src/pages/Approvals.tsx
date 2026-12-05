import { useEffect, useState } from 'react'
import { api, money, type ExpenseView } from '../api'
import { useSession } from '../App'
import { StatusPill } from './Reimbursements'

function Row({ e, onChange }: { e: ExpenseView; onChange: () => void }) {
  const { me } = useSession()
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const [err, setErr] = useState('')
  const [receiptUrl, setReceiptUrl] = useState('')

  const decide = async (decision: 'approve' | 'reject') => {
    setErr('')
    try {
      await api.post(`/approvals/${e.id}`, { decision, reason: decision === 'reject' ? reason : undefined })
      onChange()
    } catch (x) {
      setErr((x as Error).message)
    }
  }
  const showReceipt = async () => {
    if (!e.receipt) return
    try {
      setReceiptUrl(URL.createObjectURL(await api.blob(`/receipts/${e.receipt.id}/file`)))
    } catch {
      setErr('No receipt file for this expense (seeded demo data).')
    }
  }
  const overLimit = e.amount_cents > me.org.adviser_limit_cents

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <div>
          <h3 style={{ margin: 0 }}>#{e.id} · {money(e.amount_cents)} · {e.line_item.category}</h3>
          <div className="muted small">{e.submitted_by.name} · {e.receipt?.store ?? 'no store'} · {e.receipt?.purchase_date ?? ''} · {e.description}</div>
        </div>
        <StatusPill s={e.status} />
      </div>
      {(e.audit_flags ?? []).map((f, i) => (
        <div key={i} className="banner agent" style={{ margin: '10px 0 0' }}><span className="pill agent">Audit Agent</span> {f}</div>
      ))}
      {me.role === 'treasurer' && e.status === 'pending' && overLimit && (
        <p className="small muted" style={{ marginTop: 8 }}>Over the {money(me.org.adviser_limit_cents)} adviser limit: approving sends it to the adviser for sign-off.</p>
      )}
      {e.adviser_wait && (
        <p className={`small ${e.adviser_wait.days >= 5 ? '' : 'muted'}`} style={{ marginTop: 8 }}>
          Waiting for the adviser for {e.adviser_wait.days} day{e.adviser_wait.days === 1 ? '' : 's'}
          {e.adviser_wait.reminded_at ? ` · reminder sent ${new Date(e.adviser_wait.reminded_at).toLocaleDateString()}` : ''}
        </p>
      )}
      {e.approvals.map((a, i) => (
        <p key={i} className="small muted" style={{ marginTop: 6 }}>{a.decision} by {a.by} ({a.role}){a.reason ? `: ${a.reason}` : ''}</p>
      ))}
      {err && <div className="banner err" style={{ marginTop: 10 }}>{err}</div>}
      {receiptUrl && <img className="receipt-preview" src={receiptUrl} alt="Receipt" style={{ marginTop: 10 }} />}
      <div className="row" style={{ marginTop: 12 }}>
        <button className="ok" onClick={() => decide('approve')}>Approve</button>
        {rejecting ? (
          <>
            <input style={{ flex: 1, minWidth: 200 }} placeholder="Reason (required)" value={reason} onChange={(x) => setReason(x.target.value)} />
            <button className="danger" disabled={!reason.trim()} onClick={() => decide('reject')}>Reject</button>
            <button onClick={() => setRejecting(false)}>Cancel</button>
          </>
        ) : (
          <button className="danger" onClick={() => setRejecting(true)}>Reject…</button>
        )}
        {e.receipt && !receiptUrl && <button onClick={showReceipt}>View receipt</button>}
      </div>
    </div>
  )
}

export default function Approvals() {
  const { me } = useSession()
  const [rows, setRows] = useState<ExpenseView[]>([])
  const load = () => api.get<ExpenseView[]>('/approvals').then(setRows)
  useEffect(() => { load() }, [])

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Approvals</h1>
          <div className="muted">{me.role === 'adviser' ? 'Expenses over the adviser limit waiting for your sign-off' : 'Pending reimbursements. Agents flag problems; only people approve.'}</div>
        </div>
      </div>
      {rows.map((e) => <Row key={e.id} e={e} onChange={load} />)}
      {!rows.length && <div className="card muted">Nothing is waiting.</div>}
    </>
  )
}
