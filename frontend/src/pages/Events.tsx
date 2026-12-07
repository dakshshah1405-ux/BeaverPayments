import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ACCOUNT_LABEL, api, money, toCents, type EventSheet, type MoneyTotals, type SummaryRow } from '../api'
import { useSession } from '../App'
import { StatusPill } from './Reimbursements'

const SOURCES = ['tickets', 'sponsorship', 'donation', 'merch', 'dues', 'other']
const cap = (s: string) => s[0].toUpperCase() + s.slice(1)

/** URL piece for a summary row: an event id, "general", or "other~<typed name>". */
export const sheetPath = (r: { event_id: number | null; other?: string | null }) =>
  `/events/${r.event_id ?? (r.other ? `other~${encodeURIComponent(r.other)}` : 'general')}`

function Net({ cents }: { cents: number }) {
  return <span style={{ color: cents < 0 ? 'var(--bad)' : cents > 0 ? 'var(--ok)' : undefined }}>{money(cents)}</span>
}

export function EventSummary() {
  const [rows, setRows] = useState<SummaryRow[]>([])
  const [showEmpty, setShowEmpty] = useState(false)
  useEffect(() => { api.get<SummaryRow[]>('/event-summary').then(setRows) }, [])
  const hasMoney = (r: SummaryRow) => r.cost_cents || r.revenue_cents || r.pending_cents
  const shown = showEmpty ? rows : rows.filter((r) => hasMoney(r) || r.event_id)
  const sum = (k: keyof MoneyTotals) => rows.reduce((n, r) => n + r[k], 0)

  return (
    <>
      <div className="page-head">
        <div><h1>Events</h1><div className="muted">Income and spending for each event. Spending counts once it is approved.</div></div>
        <label className="row small muted"><input type="checkbox" checked={showEmpty} onChange={(e) => setShowEmpty(e.target.checked)} /> Show rows with no money yet</label>
      </div>
      <div className="grid cols-3">
        <div className="card stat"><div className="l">Revenue</div><div className="v">{money(sum('revenue_cents'))}</div></div>
        <div className="card stat"><div className="l">Spent (club funds / UPAC)</div><div className="v">{money(sum('cost_cents'))}</div>
          <div className="muted small">{money(sum('club_cents'))} club · {money(sum('upac_cents'))} UPAC</div></div>
        <div className="card stat"><div className="l">Net to the club</div><div className="v"><Net cents={sum('net_cents')} /></div>
          <div className="muted small">revenue minus club-paid spending</div></div>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>Event</th><th className="num">Revenue</th><th className="num">Club paid</th><th className="num">UPAC paid</th>
            <th className="num">Net</th><th className="num">Budget</th><th className="num">Pending</th></tr></thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.key}>
                <td><Link to={sheetPath(r)}>{r.label}</Link>
                  <div className="small muted">{cap(r.kind)}{r.event_date ? ` · ${r.event_date}` : ''}{!r.active ? ' · archived' : ''}</div></td>
                <td className="num">{money(r.revenue_cents)}</td>
                <td className="num">{money(r.club_cents)}{r.club_unpaid_cents > 0 && <div className="small muted">{money(r.club_unpaid_cents)} not paid yet</div>}</td>
                <td className="num">{money(r.upac_cents)}</td>
                <td className="num"><Net cents={r.net_cents} /></td>
                <td className="num">{r.planned_cents != null ? <>{money(r.planned_cents)}
                  {r.cost_cents > r.planned_cents && <div><span className="pill bad">over</span></div>}</> : '—'}</td>
                <td className="num">{r.pending_cents ? money(r.pending_cents) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function AddRevenue({ eventId, onDone }: { eventId: number | null; onDone: () => void }) {
  const [amount, setAmount] = useState('')
  const [source, setSource] = useState('tickets')
  const [to, setTo] = useState<'asa' | 'bank'>('asa')
  const [on, setOn] = useState(new Date().toLocaleDateString('en-CA'))
  const [desc, setDesc] = useState('')
  const [err, setErr] = useState('')
  const save = async () => {
    setErr('')
    try {
      await api.post('/revenue', { amount_cents: toCents(amount), event_id: eventId, source, deposited_to: to, received_on: on, description: desc })
      setAmount(''); setDesc('')
      onDone()
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  return (
    <div style={{ marginTop: 12 }}>
      {err && <div className="banner err">{err}</div>}
      <div className="form-grid">
        <label className="field"><span>Amount received ($)</span><input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
        <label className="field"><span>Source</span>
          <select value={source} onChange={(e) => setSource(e.target.value)}>{SOURCES.map((s) => <option key={s} value={s}>{cap(s)}</option>)}</select>
        </label>
        <label className="field"><span>Deposited to</span>
          <select value={to} onChange={(e) => setTo(e.target.value as 'asa' | 'bank')}><option value="asa">ASA account</option><option value="bank">Bank account</option></select>
        </label>
        <label className="field"><span>Date received</span><input type="date" value={on} onChange={(e) => setOn(e.target.value)} /></label>
        <label className="field"><span>Note</span><input value={desc} placeholder="e.g. Venmo ticket sales" onChange={(e) => setDesc(e.target.value)} /></label>
      </div>
      <button className="primary" disabled={toCents(amount) <= 0} onClick={save}>Add revenue</button>
    </div>
  )
}

export function EventSheetPage() {
  const { me } = useSession()
  const { key = 'general' } = useParams()
  const [s, setS] = useState<EventSheet | null>(null)
  const [err, setErr] = useState('')
  const [adding, setAdding] = useState(false)
  const query = key === 'general' ? '' : key.startsWith('other~') ? `?other=${encodeURIComponent(key.slice(6))}` : `?event_id=${key}`
  const load = () => { api.get<EventSheet>(`/event-sheet${query}`).then(setS).catch((e) => setErr((e as Error).message)) }
  useEffect(load, [query])

  const remove = async (id: number) => {
    if (!confirm('Delete this revenue entry?')) return
    await api.del(`/revenue/${id}`)
    load()
  }

  if (err) return <div className="banner err">{err}</div>
  if (!s) return <span className="spinner" />
  const t = s.totals
  const counted = s.spending.filter((x) => x.status === 'approved' || x.status === 'paid')
  const pending = s.spending.filter((x) => x.status === 'pending' || x.status === 'waiting_adviser')
  const isTreasurer = me.role === 'treasurer'

  return (
    <>
      <div className="page-head">
        <div>
          <Link to="/events" className="small">← All events</Link>
          <h1>{s.label}</h1>
          <div className="muted">{s.event?.event_date ? `${s.event.event_date} · ` : ''}{s.event ? cap(s.event.kind) : 'Not tied to one event'}</div>
        </div>
      </div>
      <div className="grid cols-3">
        <div className="card stat"><div className="l">Revenue</div><div className="v">{money(t.revenue_cents)}</div>
          <div className="muted small">{money(t.revenue_asa_cents)} to ASA · {money(t.revenue_bank_cents)} to bank</div></div>
        <div className="card stat"><div className="l">Total cost</div><div className="v">{money(t.cost_cents)}</div>
          <div className="muted small">{money(t.club_cents)} club funds · {money(t.upac_cents)} UPAC
            {s.planned_cents != null && <> · budget {money(s.planned_cents)}</>}</div></div>
        <div className="card stat"><div className="l">Net to the club</div><div className="v"><Net cents={t.net_cents} /></div>
          <div className="muted small">club paid {money(t.club_asa_cents)} from ASA · {money(t.club_bank_cents)} from bank
            {t.club_unpaid_cents > 0 && ` · ${money(t.club_unpaid_cents)} still to pay`}</div></div>
      </div>
      {s.planned_cents != null && (
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between' }}><strong>Budget used</strong>
            <span className="small muted">{money(t.cost_cents)} of {money(s.planned_cents)}</span></div>
          <div className={`bar ${t.cost_cents > s.planned_cents ? 'over' : ''}`} style={{ marginTop: 8 }}>
            <span style={{ width: `${Math.min(100, s.planned_cents ? (t.cost_cents / s.planned_cents) * 100 : 0)}%` }} />
          </div>
        </div>
      )}
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <h2 style={{ margin: 0 }}>Revenue</h2>
          {isTreasurer && !s.other && !adding && <button onClick={() => setAdding(true)}>Add revenue…</button>}
        </div>
        {adding && <AddRevenue eventId={s.event?.id ?? null} onDone={() => { setAdding(false); load() }} />}
        <table style={{ marginTop: 10 }}>
          <thead><tr><th>Date</th><th>Source</th><th>Note</th><th>Deposited to</th><th className="num">Amount</th>{isTreasurer && <th></th>}</tr></thead>
          <tbody>
            {s.revenue.map((r) => (
              <tr key={r.id}>
                <td>{r.received_on}</td><td>{cap(r.source)}</td><td>{r.description}</td><td>{ACCOUNT_LABEL[r.deposited_to]}</td>
                <td className="num">{money(r.amount_cents)}</td>
                {isTreasurer && <td><button className="danger" onClick={() => remove(r.id)}>Delete</button></td>}
              </tr>
            ))}
            {!s.revenue.length && <tr><td colSpan={6} className="muted">No revenue recorded.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="card">
        <h2>Spending</h2>
        <table>
          <thead><tr><th>Date</th><th>Paid to</th><th>What</th><th>Funding</th><th className="num">Amount</th><th>Status</th></tr></thead>
          <tbody>
            {counted.map((x) => (
              <tr key={x.id}>
                <td>{x.date}</td>
                <td>{x.payee}<div className="small muted">{x.kind === 'vendor' ? 'Vendor bill' : 'Reimbursement'} #{x.id}</div></td>
                <td>{x.description}{x.line_item && <div className="small muted">Budget line: {x.line_item}</div>}</td>
                <td>{x.funding_source === 'upac' ? 'UPAC' : 'Club funds'}{x.paid_from && x.funding_source === 'club' && <div className="small muted">from {ACCOUNT_LABEL[x.paid_from]}</div>}</td>
                <td className="num">{money(x.amount_cents)}</td>
                <td><StatusPill s={x.status} /></td>
              </tr>
            ))}
            {!counted.length && <tr><td colSpan={6} className="muted">No approved spending yet.</td></tr>}
          </tbody>
        </table>
        {!!pending.length && (
          <>
            <h3 style={{ marginTop: 16 }}>Waiting for approval ({money(t.pending_cents)}, not counted above)</h3>
            <table>
              <tbody>
                {pending.map((x) => (
                  <tr key={x.id}>
                    <td>{x.date}</td><td>{x.payee}</td><td>{x.description}</td>
                    <td>{x.funding_source === 'upac' ? 'UPAC' : 'Club funds'}</td>
                    <td className="num">{money(x.amount_cents)}</td><td><StatusPill s={x.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </div>
      {!!s.upac_requests.length && (
        <div className="card">
          <h2>UPAC funding requests for this event</h2>
          {s.upac_requests.map((q) => (
            <div key={q.id} className="row"><Link to={`/requests/${q.id}`}>{q.event_name}</Link>
              <span className="muted small">{money(q.requested_cents)} requested · {q.status}</span></div>
          ))}
        </div>
      )}
    </>
  )
}
