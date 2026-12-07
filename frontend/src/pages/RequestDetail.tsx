import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api, money, toCents, type FlagView, type RequestItemView, type RequestView } from '../api'
import { useSession } from '../App'
import { useEvents } from './EventPicker'

const CATEGORIES = ['food', 'performer', 'venue', 'equipment', 'advertising', 'enhancement', 'travel', 'other']

interface Form {
  event_id: string          // SASA event tag ('' = none), so the request shows on that event's sheet
  event_name: string
  event_date: string
  expected_attendance: string
  open_to_all_students: boolean
  total_program_cost: string
  asa_balance: string
  items: (Omit<RequestItemView, 'amount_cents'> & { amount: string })[]
}

const emptyForm = (): Form => ({
  event_id: '', event_name: '', event_date: '', expected_attendance: '', open_to_all_students: true,
  total_program_cost: '', asa_balance: '',
  items: [{ category: 'food', description: '', vendor: '', amount: '', has_quote: false }],
})

const toForm = (r: RequestView): Form => ({
  event_id: r.event_id ? String(r.event_id) : '',
  event_name: r.event_name, event_date: r.event_date, expected_attendance: String(r.expected_attendance),
  open_to_all_students: r.open_to_all_students, total_program_cost: String(r.total_program_cost_cents / 100),
  asa_balance: String(r.asa_balance_cents / 100),
  items: r.items.map((i) => ({ ...i, amount: String(i.amount_cents / 100) })),
})

function FlagCard({ f, items, canResolve, onResolve }: {
  f: FlagView; items: RequestItemView[]; canResolve: boolean
  onResolve: (f: FlagView, action: 'accept' | 'dismiss', reason?: string) => void
}) {
  const [dismissing, setDismissing] = useState(false)
  const [reason, setReason] = useState('')
  const item = items.find((i) => i.id === f.item_id)
  const done = f.status !== 'open'
  return (
    <div className={`flag ${f.kind === 'question' ? 'question' : ''} ${done ? 'done' : ''}`}>
      <div className="meta">
        <span className={`pill ${f.kind === 'violation' ? 'bad' : 'warn'}`}>{f.kind === 'violation' ? 'Rule problem' : 'Question'}</span>
        {f.handbook_ref ? <span className="cite">UPAC Handbook §{f.handbook_ref}</span> : <span>No handbook section</span>}
        {f.rule_title && <span>· {f.rule_title}</span>}
        <span className={`pill ${f.source === 'agent' ? 'agent' : ''}`}>{f.source === 'agent' ? 'Compliance Agent' : 'Rule check'}</span>
        {item && <span>· {item.description}</span>}
        {done && <span className="pill">{f.status}</span>}
      </div>
      <div>{f.message}</div>
      {f.reason && <div className="small muted" style={{ marginTop: 4 }}>Reason: {f.reason}</div>}
      {canResolve && !done && (
        dismissing ? (
          <div className="row" style={{ marginTop: 8 }}>
            <input placeholder="Why is this OK? (required)" value={reason} onChange={(e) => setReason(e.target.value)} style={{ flex: 1, minWidth: 200 }} />
            <button className="danger" disabled={!reason.trim()} onClick={() => onResolve(f, 'dismiss', reason)}>Dismiss flag</button>
            <button onClick={() => setDismissing(false)}>Cancel</button>
          </div>
        ) : (
          <div className="row" style={{ marginTop: 8 }}>
            <button className="ok" onClick={() => onResolve(f, 'accept')}>Accept (I'll fix it)</button>
            <button onClick={() => setDismissing(true)}>Dismiss…</button>
          </div>
        )
      )}
    </div>
  )
}

export default function RequestDetail() {
  const { id } = useParams()
  const nav = useNavigate()
  const { me } = useSession()
  const isNew = id === 'new'
  const [req, setReq] = useState<RequestView | null>(null)
  const [form, setForm] = useState<Form>(emptyForm())
  const [dirty, setDirty] = useState(isNew)
  const [busy, setBusy] = useState<'' | 'save' | 'validate'>('')
  const [msg, setMsg] = useState<{ kind: string; text: string } | null>(null)
  const canEdit = me.role === 'treasurer' || me.role === 'officer'

  useEffect(() => {
    if (isNew) return
    api.get<RequestView>(`/requests/${id}`).then((r) => { setReq(r); setForm(toForm(r)); setDirty(false) })
  }, [id, isNew])

  const { events } = useEvents()
  const set = (patch: Partial<Form>) => { setForm((f) => ({ ...f, ...patch })); setDirty(true) }
  const setItem = (i: number, patch: Partial<Form['items'][number]>) =>
    set({ items: form.items.map((it, k) => (k === i ? { ...it, ...patch } : it)) })

  const body = () => ({
    event_name: form.event_name, event_date: form.event_date,
    expected_attendance: Number(form.expected_attendance || 0), open_to_all_students: form.open_to_all_students,
    total_program_cost_cents: toCents(form.total_program_cost), asa_balance_cents: toCents(form.asa_balance),
    budget_id: req?.budget_id ?? null,
    event_id: form.event_id ? Number(form.event_id) : null,
    items: form.items.map((i) => ({ category: i.category, description: i.description, vendor: i.vendor, amount_cents: toCents(i.amount), has_quote: i.has_quote })),
  })

  const save = async (): Promise<RequestView | null> => {
    setBusy('save')
    setMsg(null)
    try {
      const r = isNew ? await api.post<RequestView>('/requests', body()) : await api.put<RequestView>(`/requests/${id}`, body())
      setReq(r); setForm(toForm(r)); setDirty(false)
      if (isNew) nav(`/requests/${r.id}`, { replace: true })
      return r
    } catch (e) {
      setMsg({ kind: 'err', text: (e as Error).message })
      return null
    } finally {
      setBusy('')
    }
  }

  const validate = async () => {
    let r = req
    if (dirty) r = await save()
    if (!r) return
    setBusy('validate')
    setMsg(null)
    const t0 = performance.now()
    try {
      const res = await api.post<{ request: RequestView; summary: string; mode: string }>(`/requests/${r.id}/validate`)
      setReq(res.request)
      const secs = ((performance.now() - t0) / 1000).toFixed(1)
      setMsg({ kind: res.mode === 'agent' ? 'agent' : 'warn',
        text: `${res.mode === 'agent' ? 'Compliance Agent' : 'Basic rule check (AI unavailable, no AI review)'}: ${res.summary} (${secs}s)` })
    } catch (e) {
      setMsg({ kind: 'err', text: (e as Error).message })
    } finally {
      setBusy('')
    }
  }

  const resolve = async (f: FlagView, action: 'accept' | 'dismiss', reason?: string) => {
    try {
      setReq(await api.post<RequestView>(`/requests/${req!.id}/flags/${f.id}`, { action, reason }))
    } catch (e) {
      setMsg({ kind: 'err', text: (e as Error).message })
    }
  }

  const exportPdf = async () => {
    try {
      const blob = await api.blob(`/requests/${req!.id}/export`)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `UPAC_request_${req!.event_name.replace(/\W+/g, '_')}.pdf`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      setMsg({ kind: 'err', text: (e as Error).message })
    }
  }

  const requested = form.items.reduce((s, i) => s + toCents(i.amount), 0)
  const openFlags = req?.flags.filter((f) => f.status === 'open') ?? []

  return (
    <>
      <div className="page-head">
        <div>
          <h1>{isNew ? 'New funding request' : form.event_name}</h1>
          {req && <span className={`pill ${req.status === 'ready' ? 'ok' : 'warn'}`}>{req.status === 'ready' ? 'Ready to submit' : 'Draft'}</span>}
        </div>
        {canEdit && (
          <div className="row">
            {dirty && <button onClick={save} disabled={!!busy}>{busy === 'save' && <span className="spinner" />} Save draft</button>}
            <button className="agent" onClick={validate} disabled={!!busy}>{busy === 'validate' && <span className="spinner" />} Validate</button>
            <button className="primary" onClick={exportPdf} disabled={!req?.can_export || dirty} title={req?.can_export ? '' : 'Resolve every flag and validate first'}>Export PDF packet</button>
          </div>
        )}
      </div>
      {msg && <div className={`banner ${msg.kind}`}>{msg.text}</div>}
      {busy === 'validate' && <div className="banner agent"><span className="spinner" /> The Compliance Agent is reading the handbook and checking each line item…</div>}

      <div className="grid" style={{ gridTemplateColumns: 'minmax(0, 3fr) minmax(0, 2fr)' }}>
        <div className="card">
          <h2>Event</h2>
          <div className="form-grid">
            <label className="field"><span>Club event (optional)</span>
              <select value={form.event_id} disabled={!canEdit} onChange={(e) => {
                const ev = events.find((x) => String(x.id) === e.target.value)
                set({ event_id: e.target.value, ...(ev && !form.event_name ? { event_name: ev.name } : {}),
                      ...(ev?.event_date && !form.event_date ? { event_date: ev.event_date } : {}) })
              }}>
                <option value="">Not linked</option>
                {events.map((ev) => <option key={ev.id} value={ev.id}>{ev.name}</option>)}
              </select>
            </label>
            <label className="field"><span>Event name</span><input value={form.event_name} disabled={!canEdit} onChange={(e) => set({ event_name: e.target.value })} /></label>
            <label className="field"><span>Event date</span><input type="date" value={form.event_date} disabled={!canEdit} onChange={(e) => set({ event_date: e.target.value })} /></label>
            <label className="field"><span>Expected attendance</span><input inputMode="numeric" value={form.expected_attendance} disabled={!canEdit} onChange={(e) => set({ expected_attendance: e.target.value })} /></label>
            <label className="field"><span>Total program cost ($)</span><input inputMode="decimal" value={form.total_program_cost} disabled={!canEdit} onChange={(e) => set({ total_program_cost: e.target.value })} /></label>
            <label className="field"><span>ASA account balance ($)</span><input inputMode="decimal" value={form.asa_balance} disabled={!canEdit} onChange={(e) => set({ asa_balance: e.target.value })} /></label>
            <label className="field" style={{ justifyContent: 'flex-end' }}>
              <span className="row" style={{ fontWeight: 400 }}><input type="checkbox" checked={form.open_to_all_students} disabled={!canEdit} onChange={(e) => set({ open_to_all_students: e.target.checked })} /> Open to all UP students</span>
            </label>
          </div>
          <h2>Items requested from UPAC</h2>
          <table>
            <thead><tr><th>Category</th><th>Description</th><th>Vendor</th><th className="num">Amount ($)</th><th>Quote</th><th></th></tr></thead>
            <tbody>
              {form.items.map((it, i) => (
                <tr key={i}>
                  <td><select value={it.category} disabled={!canEdit} onChange={(e) => setItem(i, { category: e.target.value })}>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select></td>
                  <td><input value={it.description} disabled={!canEdit} onChange={(e) => setItem(i, { description: e.target.value })} /></td>
                  <td><input value={it.vendor} disabled={!canEdit} onChange={(e) => setItem(i, { vendor: e.target.value })} /></td>
                  <td style={{ width: 110 }}><input inputMode="decimal" value={it.amount} disabled={!canEdit} onChange={(e) => setItem(i, { amount: e.target.value })} /></td>
                  <td><input type="checkbox" checked={it.has_quote} disabled={!canEdit} onChange={(e) => setItem(i, { has_quote: e.target.checked })} /></td>
                  <td>{canEdit && form.items.length > 1 && <button className="danger" onClick={() => set({ items: form.items.filter((_, k) => k !== i) })}>×</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="row" style={{ justifyContent: 'space-between', marginTop: 10 }}>
            {canEdit ? <button onClick={() => set({ items: [...form.items, { category: 'other', description: '', vendor: '', amount: '', has_quote: false }] })}>+ Add item</button> : <span />}
            <strong>Requested {money(requested)}</strong>
          </div>
        </div>

        <div>
          <div className="card">
            <h2>Compliance check</h2>
            {!req?.validated_at && <p className="muted">Not checked yet. Click <strong>Validate</strong> to check every item against the UPAC rules.</p>}
            {dirty && req?.validated_at && <div className="banner warn">You changed the request. Validate again before exporting.</div>}
            {req?.validated_at && req.flags.length === 0 && <div className="banner ok">No rule problems found. The request is ready to submit.</div>}
            {req && req.flags.length > 0 && (
              <p className="muted small">{openFlags.length} open · fix the request and validate again, or dismiss a flag with a reason.</p>
            )}
            {req?.flags.map((f) => (
              <FlagCard key={f.id} f={f} items={req.items} canResolve={me.role === 'treasurer'} onResolve={resolve} />
            ))}
          </div>
        </div>
      </div>
    </>
  )
}
