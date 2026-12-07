import { useEffect, useState } from 'react'
import { api, money, type BudgetView, type ExpenseView } from '../api'
import { useSession } from '../App'
import { EventPicker, FundingPicker, type EventChoice } from './EventPicker'
import { PaidNote, StatusPill } from './Reimbursements'

const KIND = { reimbursement: 'Reimbursement', vendor: 'Vendor bill' }

function Title({ e }: { e: ExpenseView }) {
  return (
    <div>
      <h3 style={{ margin: 0 }}>
        #{e.id} · {money(e.amount_cents)} · {e.event_label}{' '}
        <span className={`pill ${e.kind === 'vendor' ? 'warn' : ''}`}>{KIND[e.kind]}</span>{' '}
        <span className={`pill ${e.funding_source === 'upac' ? 'agent' : ''}`}>{e.funding_source === 'upac' ? 'UPAC' : 'Club funds'}</span>
      </h3>
      <div className="muted small">
        {e.kind === 'vendor'
          ? <>Pay <strong>{e.payee_name}</strong>{e.due_date ? ` · due ${e.due_date}` : ''} · entered by {e.submitted_by.name}</>
          : <>Repay <strong>{e.submitted_by.name}</strong> · {e.receipt?.store ?? 'no store'} · {e.receipt?.purchase_date ?? ''}</>}
        {e.description ? ` · ${e.description}` : ''}
        {e.line_item ? ` · budget line: ${e.line_item.category}` : ''}
      </div>
    </div>
  )
}

/** Treasurer fixes the event, who pays (UPAC or club) and the budget line before approving. */
function EditDetails({ e, onSaved, onCancel }: { e: ExpenseView; onSaved: () => void; onCancel: () => void }) {
  const [event, setEvent] = useState<EventChoice>({ event_id: e.event?.id ?? null, event_other: e.event ? null : e.event_other })
  const [funding, setFunding] = useState(e.funding_source)
  const [line, setLine] = useState(e.line_item ? String(e.line_item.id) : '')
  const [budget, setBudget] = useState<BudgetView | null>(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    api.get<BudgetView[]>('/budgets').then((bs) => setBudget(bs.find((b) => b.status === 'active') ?? null))
  }, [])
  const save = async () => {
    setErr('')
    try {
      await api.put(`/expenses/${e.id}`, { ...event, funding_source: funding, line_item_id: line ? Number(line) : null })
      onSaved()
    } catch (x) {
      setErr((x as Error).message)
    }
  }
  return (
    <div style={{ marginTop: 12 }}>
      {err && <div className="banner err">{err}</div>}
      <div className="form-grid">
        <EventPicker value={event} onChange={setEvent} />
        <FundingPicker value={funding} onChange={setFunding} />
        <label className="field"><span>Semester budget line (optional)</span>
          <select value={line} onChange={(x) => setLine(x.target.value)}>
            <option value="">None</option>
            {budget?.line_items.map((l) => <option key={l.id} value={l.id}>{l.category} ({money(l.remaining_cents)} left)</option>)}
          </select>
        </label>
      </div>
      <div className="row"><button className="primary" onClick={save}>Save details</button><button onClick={onCancel}>Cancel</button></div>
    </div>
  )
}

function Row({ e, onChange }: { e: ExpenseView; onChange: () => void }) {
  const { me } = useSession()
  const [rejecting, setRejecting] = useState(false)
  const [editing, setEditing] = useState(false)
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
  const sendsToAdviser = me.org.require_adviser_signoff && e.amount_cents > me.org.adviser_limit_cents

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <Title e={e} />
        <StatusPill s={e.status} />
      </div>
      {(e.audit_flags ?? []).map((f, i) => (
        <div key={i} className="banner agent" style={{ margin: '10px 0 0' }}><span className="pill agent">Audit Agent</span> {f}</div>
      ))}
      {me.role === 'treasurer' && e.status === 'pending' && sendsToAdviser && (
        <p className="small muted" style={{ marginTop: 8 }}>Over the {money(me.org.adviser_limit_cents)} adviser limit: approving sends it to the adviser for sign-off.</p>
      )}
      {me.role === 'officer' && <p className="small muted" style={{ marginTop: 8 }}>This is the treasurer's own reimbursement, so an officer decides on it.</p>}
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
      {editing ? (
        <EditDetails e={e} onCancel={() => setEditing(false)} onSaved={() => { setEditing(false); onChange() }} />
      ) : (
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
          {me.role === 'treasurer' && <button onClick={() => setEditing(true)}>Change event / funding…</button>}
          {e.receipt && !receiptUrl && <button onClick={showReceipt}>{e.kind === 'vendor' ? 'View invoice' : 'View receipt'}</button>}
        </div>
      )}
    </div>
  )
}

/** Record that the money went out, and from which account. */
function PayRow({ e, onChange }: { e: ExpenseView; onChange: () => void }) {
  const upac = e.funding_source === 'upac'
  const [open, setOpen] = useState(false)
  const [from, setFrom] = useState<'asa' | 'bank'>('asa')
  const [paidAt, setPaidAt] = useState(new Date().toLocaleDateString('en-CA'))
  const [ref, setRef] = useState('')
  const [err, setErr] = useState('')
  const pay = async () => {
    setErr('')
    try {
      await api.post(`/expenses/${e.id}/pay`, { paid_from: upac ? 'upac' : from, paid_at: paidAt, payment_ref: ref })
      onChange()
    } catch (x) {
      setErr((x as Error).message)
    }
  }
  const overdue = e.due_date && e.due_date < new Date().toLocaleDateString('en-CA')
  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <Title e={e} />
        {overdue ? <span className="pill bad">Overdue</span> : <StatusPill s={e.status} />}
      </div>
      {err && <div className="banner err" style={{ marginTop: 10 }}>{err}</div>}
      {open ? (
        <div style={{ marginTop: 12 }}>
          <div className="form-grid">
            {upac ? (
              <div className="field"><span>Paid from</span><div className="small">UPAC pays this (funded by UPAC)</div></div>
            ) : (
              <label className="field"><span>Paid from</span>
                <select value={from} onChange={(x) => setFrom(x.target.value as 'asa' | 'bank')}>
                  <option value="asa">ASA account</option>
                  <option value="bank">Bank account (sent directly)</option>
                </select>
              </label>
            )}
            <label className="field"><span>Date paid</span><input type="date" value={paidAt} onChange={(x) => setPaidAt(x.target.value)} /></label>
            <label className="field"><span>Reference (optional)</span>
              <input value={ref} placeholder="Check no., Zelle, ASA form…" onChange={(x) => setRef(x.target.value)} />
            </label>
          </div>
          <div className="row"><button className="primary" onClick={pay}>Mark paid</button><button onClick={() => setOpen(false)}>Cancel</button></div>
        </div>
      ) : (
        <div className="row" style={{ marginTop: 12 }}><button className="primary" onClick={() => setOpen(true)}>Mark paid…</button></div>
      )}
    </div>
  )
}

export default function Approvals() {
  const { me } = useSession()
  const [tab, setTab] = useState<'approve' | 'pay'>('approve')
  const [rows, setRows] = useState<ExpenseView[]>([])
  const [due, setDue] = useState<ExpenseView[]>([])
  const [recent, setRecent] = useState<ExpenseView[]>([])
  const load = () => {
    api.get<ExpenseView[]>('/approvals').then(setRows)
    if (me.role === 'treasurer') {
      api.get<ExpenseView[]>('/payments/due').then(setDue)
      Promise.all([api.get<ExpenseView[]>('/reimbursements'), api.get<ExpenseView[]>('/vendor-bills')]).then(([a, b]) =>
        setRecent([...a, ...b].filter((x) => x.status === 'paid').sort((x, y) => (y.paid_at ?? '').localeCompare(x.paid_at ?? '')).slice(0, 8)))
    }
  }
  useEffect(load, [me.role])

  const subtitle = me.role === 'adviser'
    ? 'Expenses over the adviser limit waiting for your sign-off'
    : me.role === 'officer'
      ? "The treasurer's own reimbursements, which the treasurer can't approve"
      : 'Reimbursements and vendor bills. Agents flag problems; only people approve.'

  return (
    <>
      <div className="page-head">
        <div><h1>Approvals</h1><div className="muted">{subtitle}</div></div>
        {me.role === 'treasurer' && (
          <div className="row">
            <button className={tab === 'approve' ? 'primary' : ''} onClick={() => setTab('approve')}>To approve ({rows.length})</button>
            <button className={tab === 'pay' ? 'primary' : ''} onClick={() => setTab('pay')}>To pay ({due.length})</button>
          </div>
        )}
      </div>
      {tab === 'approve' && (
        <>
          {rows.map((e) => <Row key={e.id} e={e} onChange={load} />)}
          {!rows.length && <div className="card muted">Nothing is waiting.</div>}
        </>
      )}
      {tab === 'pay' && (
        <>
          {due.map((e) => <PayRow key={e.id} e={e} onChange={load} />)}
          {!due.length && <div className="card muted">Everything approved has been paid.</div>}
          {!!recent.length && (
            <div className="card">
              <h2>Recently paid</h2>
              <table>
                <thead><tr><th>#</th><th>To</th><th>Event</th><th className="num">Amount</th><th>Paid</th></tr></thead>
                <tbody>
                  {recent.map((e) => (
                    <tr key={e.id}>
                      <td>{e.id}</td><td>{e.payee_name ?? e.submitted_by.name}</td><td>{e.event_label}</td>
                      <td className="num">{money(e.amount_cents)}</td><td><StatusPill s={e.status} /><PaidNote e={e} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </>
  )
}
