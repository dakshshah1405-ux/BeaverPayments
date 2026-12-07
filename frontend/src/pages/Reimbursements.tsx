import { useEffect, useState } from 'react'
import { ACCOUNT_LABEL, api, money, toCents, type ExpenseView } from '../api'
import { useSession } from '../App'
import { EventPicker, FundingPicker, GENERAL, useEvents, type EventChoice } from './EventPicker'

interface UploadRes {
  receipt_id: number
  mode: 'agent' | 'manual'
  fields: { store: string | null; purchase_date: string | null; total: number | null } | null
  suggestion_id: number | null
  message: string
}

const STATUS: Record<string, [string, string]> = {
  pending: ['warn', 'Pending'], waiting_adviser: ['warn', 'Waiting for adviser'],
  approved: ['ok', 'Approved, not paid yet'], rejected: ['bad', 'Rejected'], paid: ['ok', 'Paid'],
}

export function StatusPill({ s }: { s: string }) {
  const [cls, label] = STATUS[s] ?? ['', s]
  return <span className={`pill ${cls}`}>{label}</span>
}

/** "from Bank account on 2026-11-02 · Zelle" under a status pill. */
export function PaidNote({ e }: { e: ExpenseView }) {
  if (e.status !== 'paid') return null
  return (
    <div className="small muted">
      from {ACCOUNT_LABEL[e.paid_from ?? ''] ?? '—'} {e.paid_at ? `on ${e.paid_at}` : ''}{e.payment_ref ? ` · ${e.payment_ref}` : ''}
    </div>
  )
}

function Submit({ onDone }: { onDone: () => void }) {
  const { events } = useEvents()
  const [event, setEvent] = useState<EventChoice>(GENERAL)
  const [funding, setFunding] = useState<'club' | 'upac'>('club')
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState('')
  const [up, setUp] = useState<UploadRes | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [store, setStore] = useState('')
  const [pdate, setPdate] = useState('')
  const [total, setTotal] = useState('')
  const [desc, setDesc] = useState('')
  const [elapsed, setElapsed] = useState('')

  const choose = async (f: File | null) => {
    setFile(f); setUp(null); setErr('')
    if (preview) URL.revokeObjectURL(preview)
    setPreview(f && f.type.startsWith('image/') ? URL.createObjectURL(f) : '')
    if (!f) return
    setBusy(true)
    const t0 = performance.now()
    try {
      const res = await api.upload<UploadRes>('/receipts', f)
      setElapsed(((performance.now() - t0) / 1000).toFixed(1))
      setUp(res)
      // Only fill what the agent actually read; never wipe what the member already typed.
      if (res.fields?.store) setStore(res.fields.store)
      if (res.fields?.purchase_date) setPdate(res.fields.purchase_date)
      if (res.fields?.total != null) setTotal(String(res.fields.total))
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const ev = events.find((x) => x.id === event.event_id)
  const left = ev && ev.planned_cents != null ? ev.planned_cents - (ev.spent_cents ?? 0) : null
  const amount = toCents(total)
  const over = left != null && amount > left
  const otherMissing = event.event_other !== null && !event.event_other.trim()
  const canSubmit = !!up && amount > 0 && !otherMissing && !busy

  const submit = async () => {
    setBusy(true); setErr('')
    try {
      await api.post('/reimbursements', {
        receipt_id: up!.receipt_id, ...event, funding_source: funding, amount_cents: amount, store: store || null,
        purchase_date: pdate || null, description: desc, suggestion_id: up!.suggestion_id,
      })
      onDone()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card">
      <h2>Request a reimbursement</h2>
      {err && <div className="banner err">{err}</div>}
      <div className="grid cols-2">
        <div>
          <label className="field"><span>1. Receipt photo or PDF</span>
            <input type="file" accept="image/jpeg,image/png,image/webp,image/gif,application/pdf" onChange={(e) => choose(e.target.files?.[0] ?? null)} />
          </label>
          {preview && <img className="receipt-preview" src={preview} alt="Receipt preview" style={{ marginTop: 10 }} />}
          {file && !preview && <p className="muted small" style={{ marginTop: 8 }}>{file.name}</p>}
        </div>
        <div>
          {busy && !up && <div className="banner agent"><span className="spinner" /> The Receipt Agent is reading your receipt…</div>}
          {up && (
            <div className={`banner ${up.fields ? 'agent' : 'warn'}`}>
              {up.fields ? `Receipt Agent filled this in (${elapsed}s). ` : ''}{up.message}
            </div>
          )}
          <div className="form-grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
            <EventPicker label="2. Which event was it for?" value={event} onChange={setEvent} />
            <FundingPicker label="Paid for by" value={funding} onChange={setFunding} />
            <label className="field"><span>Total paid ($)</span><input inputMode="decimal" value={total} onChange={(e) => setTotal(e.target.value)} /></label>
            <label className="field"><span>Store</span><input value={store} onChange={(e) => setStore(e.target.value)} /></label>
            <label className="field"><span>Purchase date</span><input type="date" value={pdate} onChange={(e) => setPdate(e.target.value)} /></label>
          </div>
          <label className="field" style={{ marginBottom: 12 }}><span>What was it for?</span><input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="e.g. Snacks for general body meeting" /></label>
          <p className="small muted">Not sure if UPAC covers it? Leave "Club funds"; the treasurer can change it.</p>
          {over && <div className="banner warn">{ev!.name} only has {money(left)} left in its budget. You can still submit; the treasurer will see a flag.</div>}
          <button className="primary" disabled={!canSubmit} onClick={submit}>3. Confirm and submit</button>
        </div>
      </div>
    </div>
  )
}

export default function Reimbursements() {
  const { me } = useSession()
  const [mine, setMine] = useState<ExpenseView[]>([])
  const [all, setAll] = useState<ExpenseView[]>([])
  const [submitting, setSubmitting] = useState(false)
  const [done, setDone] = useState(false)
  const load = () => {
    api.get<ExpenseView[]>('/reimbursements/mine').then(setMine)
    if (me.role !== 'member') api.get<ExpenseView[]>('/reimbursements').then(setAll)
  }
  useEffect(load, [me.role])

  const list = (rows: ExpenseView[], showWho: boolean) => (
    <table>
      <thead><tr><th>#</th>{showWho && <th>By</th>}<th>Event</th><th>Store</th><th className="num">Amount</th><th>Status</th></tr></thead>
      <tbody>
        {rows.map((e) => (
          <tr key={e.id}>
            <td>{e.id}</td>
            {showWho && <td>{e.submitted_by.name}</td>}
            <td>{e.event_label}<div className="small muted">{e.funding_source === 'upac' ? 'UPAC' : 'Club funds'}</div></td>
            <td>{e.receipt?.store ?? '—'}<div className="small muted">{e.description}</div></td>
            <td className="num">{money(e.amount_cents)}{e.over_budget && <div><span className="pill bad">over budget</span></div>}</td>
            <td><StatusPill s={e.status} /><PaidNote e={e} />{e.reject_reason && <div className="small muted">{e.reject_reason}</div>}</td>
          </tr>
        ))}
        {!rows.length && <tr><td colSpan={6} className="muted">Nothing yet.</td></tr>}
      </tbody>
    </table>
  )

  return (
    <>
      <div className="page-head">
        <div><h1>Reimbursements</h1><div className="muted">Upload a receipt, the Receipt Agent fills the form, you confirm</div></div>
        {!submitting && <button className="primary" onClick={() => { setSubmitting(true); setDone(false) }}>New reimbursement</button>}
      </div>
      {done && <div className="banner ok">Submitted. The treasurer has been notified.</div>}
      {submitting && <Submit onDone={() => { setSubmitting(false); setDone(true); load() }} />}
      <div className="card"><h2>My reimbursements</h2>{list(mine, false)}</div>
      {me.role !== 'member' && <div className="card"><h2>All reimbursements</h2>{list(all, true)}</div>}
    </>
  )
}
