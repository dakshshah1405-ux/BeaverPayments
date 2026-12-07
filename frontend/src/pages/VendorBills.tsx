import { useEffect, useState } from 'react'
import { api, money, toCents, type ExpenseView } from '../api'
import { EventPicker, FundingPicker, GENERAL, type EventChoice } from './EventPicker'
import { PaidNote, StatusPill } from './Reimbursements'

const today = () => new Date().toLocaleDateString('en-CA')

function NewBill({ onDone }: { onDone: () => void }) {
  const [payee, setPayee] = useState('')
  const [amount, setAmount] = useState('')
  const [event, setEvent] = useState<EventChoice>(GENERAL)
  const [funding, setFunding] = useState<'club' | 'upac'>('club')
  const [due, setDue] = useState('')
  const [desc, setDesc] = useState('')
  const [invoice, setInvoice] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')

  const upload = async (f: File | null) => {
    setInvoice(null)
    if (!f) return
    setBusy(true); setErr('')
    try {
      const r = await api.upload<{ receipt_id: number; fields: { total: number | null } | null }>('/receipts', f)
      setInvoice(r.receipt_id)
      if (r.fields?.total != null && !amount) setAmount(String(r.fields.total))
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const cents = toCents(amount)
  const ok = payee.trim() && cents > 0 && !(event.event_other !== null && !event.event_other.trim()) && !busy

  const save = async () => {
    setBusy(true); setErr('')
    try {
      await api.post('/vendor-bills', { payee_name: payee, amount_cents: cents, ...event, funding_source: funding,
                                        due_date: due || null, description: desc, receipt_id: invoice })
      onDone()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card">
      <h2>New vendor bill</h2>
      {err && <div className="banner err">{err}</div>}
      <div className="form-grid">
        <label className="field"><span>Vendor</span><input value={payee} onChange={(e) => setPayee(e.target.value)} placeholder="e.g. Choolaah, DJ Sound Co." /></label>
        <label className="field"><span>Amount owed ($)</span><input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
        <EventPicker value={event} onChange={setEvent} />
        <FundingPicker value={funding} onChange={setFunding} />
        <label className="field"><span>Due date (optional)</span><input type="date" value={due} onChange={(e) => setDue(e.target.value)} /></label>
        <label className="field"><span>Invoice or quote (optional)</span>
          <input type="file" accept="image/jpeg,image/png,image/webp,image/gif,application/pdf" onChange={(e) => upload(e.target.files?.[0] ?? null)} />
        </label>
      </div>
      <label className="field" style={{ marginBottom: 12 }}><span>What is it for?</span>
        <input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="e.g. Catering deposit, 300 guests" />
      </label>
      <button className="primary" disabled={!ok} onClick={save}>Send to the treasurer</button>
    </div>
  )
}

type Filter = 'unpaid' | 'overdue' | 'paid' | 'all'

export default function VendorBills() {
  const [rows, setRows] = useState<ExpenseView[]>([])
  const [adding, setAdding] = useState(false)
  const [done, setDone] = useState(false)
  const [filter, setFilter] = useState<Filter>('unpaid')
  const load = () => { api.get<ExpenseView[]>('/vendor-bills').then(setRows) }
  useEffect(load, [])

  const unpaid = (e: ExpenseView) => ['pending', 'waiting_adviser', 'approved'].includes(e.status)
  const shown = rows.filter((e) =>
    filter === 'all' ? true
      : filter === 'paid' ? e.status === 'paid'
        : filter === 'overdue' ? unpaid(e) && !!e.due_date && e.due_date < today()
          : unpaid(e))
  const owed = rows.filter(unpaid).reduce((n, e) => n + e.amount_cents, 0)

  return (
    <>
      <div className="page-head">
        <div><h1>Vendor bills</h1><div className="muted">Money we owe caterers, DJs, venues and other vendors. {money(owed)} not paid yet.</div></div>
        {!adding && <button className="primary" onClick={() => { setAdding(true); setDone(false) }}>New vendor bill</button>}
      </div>
      {done && <div className="banner ok">Saved. It is in the treasurer's approval queue.</div>}
      {adding && <NewBill onDone={() => { setAdding(false); setDone(true); load() }} />}
      <div className="card">
        <div className="row" style={{ marginBottom: 10 }}>
          {(['unpaid', 'overdue', 'paid', 'all'] as Filter[]).map((f) => (
            <button key={f} className={filter === f ? 'primary' : ''} onClick={() => setFilter(f)}>{f[0].toUpperCase() + f.slice(1)}</button>
          ))}
        </div>
        <table>
          <thead><tr><th>#</th><th>Vendor</th><th>Event</th><th>Due</th><th className="num">Amount</th><th>Status</th></tr></thead>
          <tbody>
            {shown.map((e) => (
              <tr key={e.id}>
                <td>{e.id}</td>
                <td>{e.payee_name}<div className="small muted">{e.description}</div></td>
                <td>{e.event_label}<div className="small muted">{e.funding_source === 'upac' ? 'UPAC' : 'Club funds'}</div></td>
                <td>{e.due_date ?? '—'}{unpaid(e) && e.due_date && e.due_date < today() && <div><span className="pill bad">overdue</span></div>}</td>
                <td className="num">{money(e.amount_cents)}</td>
                <td><StatusPill s={e.status} /><PaidNote e={e} />{e.reject_reason && <div className="small muted">{e.reject_reason}</div>}</td>
              </tr>
            ))}
            {!shown.length && <tr><td colSpan={6} className="muted">Nothing here.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  )
}
