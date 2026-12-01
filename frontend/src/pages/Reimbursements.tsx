import { useEffect, useState } from 'react'
import { api, money, toCents, type BudgetView, type ExpenseView } from '../api'
import { useSession } from '../App'

interface UploadRes {
  receipt_id: number
  mode: 'agent' | 'manual'
  fields: { store: string | null; purchase_date: string | null; total: number | null } | null
  suggestion_id: number | null
  message: string
}

const STATUS: Record<string, [string, string]> = {
  pending: ['warn', 'Pending'], waiting_adviser: ['warn', 'Waiting for adviser'],
  approved: ['ok', 'Approved'], rejected: ['bad', 'Rejected'],
}

export function StatusPill({ s }: { s: string }) {
  const [cls, label] = STATUS[s] ?? ['', s]
  return <span className={`pill ${cls}`}>{label}</span>
}

function Submit({ onDone }: { onDone: () => void }) {
  const [budget, setBudget] = useState<BudgetView | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState('')
  const [up, setUp] = useState<UploadRes | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [lineItem, setLineItem] = useState('')
  const [store, setStore] = useState('')
  const [pdate, setPdate] = useState('')
  const [total, setTotal] = useState('')
  const [desc, setDesc] = useState('')
  const [elapsed, setElapsed] = useState('')

  useEffect(() => {
    api.get<BudgetView[]>('/budgets').then((bs) => setBudget(bs.find((b) => b.status === 'active') ?? bs[0] ?? null))
  }, [])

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

  const li = budget?.line_items.find((l) => String(l.id) === lineItem)
  const amount = toCents(total)
  const over = li ? amount > li.remaining_cents : false
  const canSubmit = !!up && !!li && amount > 0 && !busy

  const submit = async () => {
    setBusy(true); setErr('')
    try {
      await api.post('/reimbursements', {
        receipt_id: up!.receipt_id, line_item_id: li!.id, amount_cents: amount, store: store || null,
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
            <label className="field"><span>2. Budget line</span>
              <select value={lineItem} onChange={(e) => setLineItem(e.target.value)}>
                <option value="">Pick one…</option>
                {budget?.line_items.map((l) => <option key={l.id} value={l.id}>{l.category} ({money(l.remaining_cents)} left)</option>)}
              </select>
            </label>
            <label className="field"><span>Total paid ($)</span><input inputMode="decimal" value={total} onChange={(e) => setTotal(e.target.value)} /></label>
            <label className="field"><span>Store</span><input value={store} onChange={(e) => setStore(e.target.value)} /></label>
            <label className="field"><span>Purchase date</span><input type="date" value={pdate} onChange={(e) => setPdate(e.target.value)} /></label>
          </div>
          <label className="field" style={{ marginBottom: 12 }}><span>What was it for?</span><input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="e.g. Snacks for general body meeting" /></label>
          {over && <div className="banner warn">{li!.category} only has {money(li!.remaining_cents)} left. You can still submit; the treasurer will see a flag.</div>}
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
      <thead><tr><th>#</th>{showWho && <th>By</th>}<th>Line</th><th>Store</th><th className="num">Amount</th><th>Status</th></tr></thead>
      <tbody>
        {rows.map((e) => (
          <tr key={e.id}>
            <td>{e.id}</td>
            {showWho && <td>{e.submitted_by.name}</td>}
            <td>{e.line_item.category}</td>
            <td>{e.receipt?.store ?? '—'}<div className="small muted">{e.description}</div></td>
            <td className="num">{money(e.amount_cents)}{e.over_budget && <div><span className="pill bad">over budget</span></div>}</td>
            <td><StatusPill s={e.status} />{e.reject_reason && <div className="small muted">{e.reject_reason}</div>}</td>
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
