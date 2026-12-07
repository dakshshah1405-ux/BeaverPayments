import { useEffect, useState } from 'react'
import { ACCOUNT_LABEL, api, money, type LedgerRow } from '../api'
import { useEvents } from './EventPicker'

const TYPE = { reimbursement: 'Reimbursement', vendor: 'Vendor bill', revenue: 'Revenue' }
const EMPTY = { kind: '', event: '', funding_source: '', account: '', status: '', date_from: '', date_to: '' }

export default function Ledger() {
  const { events } = useEvents(true)
  const [f, setF] = useState(EMPTY)
  const [rows, setRows] = useState<LedgerRow[]>([])
  const [err, setErr] = useState('')
  const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString()

  useEffect(() => {
    let current = true   // ignore an older request that finishes after a newer filter change
    api.get<LedgerRow[]>(`/ledger${qs ? `?${qs}` : ''}`)
      .then((r) => { if (current) setRows(r) })
      .catch((e) => { if (current) setErr((e as Error).message) })
    return () => { current = false }
  }, [qs])

  const set = (k: keyof typeof EMPTY) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const exportCsv = async () => {
    const blob = await api.blob(`/ledger.csv${qs ? `?${qs}` : ''}`)
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `ledger-${new Date().toLocaleDateString('en-CA')}.csv`
    a.click()
    URL.revokeObjectURL(a.href)
  }
  const counted = rows.filter((r) => r.status !== 'rejected' && r.status !== 'pending' && r.status !== 'waiting_adviser')
  const moneyIn = counted.filter((r) => r.amount_cents > 0).reduce((n, r) => n + r.amount_cents, 0)
  const moneyOut = counted.filter((r) => r.amount_cents < 0).reduce((n, r) => n - r.amount_cents, 0)

  return (
    <>
      <div className="page-head">
        <div><h1>Ledger</h1><div className="muted">Every reimbursement, vendor bill and revenue entry in one place</div></div>
        <button className="primary" onClick={exportCsv}>Export CSV</button>
      </div>
      {err && <div className="banner err">{err}</div>}
      <div className="card">
        <div className="form-grid">
          <label className="field"><span>Type</span>
            <select value={f.kind} onChange={set('kind')}><option value="">All</option>
              <option value="reimbursement">Reimbursements</option><option value="vendor">Vendor bills</option><option value="revenue">Revenue</option></select>
          </label>
          <label className="field"><span>Event</span>
            <select value={f.event} onChange={set('event')}><option value="">All</option>
              {events.map((e) => <option key={e.id} value={e.id}>{e.name}{e.active ? '' : ' (archived)'}</option>)}
              <option value="general">General</option></select>
          </label>
          <label className="field"><span>Funding</span>
            <select value={f.funding_source} onChange={set('funding_source')}><option value="">All</option>
              <option value="club">Club funds</option><option value="upac">UPAC</option></select>
          </label>
          <label className="field"><span>Account</span>
            <select value={f.account} onChange={set('account')}><option value="">All</option>
              <option value="asa">ASA account</option><option value="bank">Bank account</option><option value="upac">UPAC</option></select>
          </label>
          <label className="field"><span>Status</span>
            <select value={f.status} onChange={set('status')}><option value="">All</option>
              <option value="pending">Pending</option><option value="approved">Approved, not paid</option><option value="paid">Paid</option>
              <option value="received">Received (revenue)</option><option value="rejected">Rejected</option></select>
          </label>
          <label className="field"><span>From</span><input type="date" value={f.date_from} onChange={set('date_from')} /></label>
          <label className="field"><span>To</span><input type="date" value={f.date_to} onChange={set('date_to')} /></label>
        </div>
        {qs && <button onClick={() => setF(EMPTY)}>Clear filters</button>}
      </div>
      <div className="grid cols-3">
        <div className="card stat"><div className="l">Money in</div><div className="v">{money(moneyIn)}</div></div>
        <div className="card stat"><div className="l">Money out (approved or paid)</div><div className="v">{money(moneyOut)}</div></div>
        <div className="card stat"><div className="l">Rows</div><div className="v">{rows.length}</div></div>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>Date</th><th>Type</th><th>Event</th><th>Who</th><th>Funding / account</th><th className="num">Amount</th><th>Status</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={`${r.type}-${r.id}`}>
                <td>{r.date}</td>
                <td>{TYPE[r.type]}<div className="small muted">#{r.id}</div></td>
                <td>{r.event_label}</td>
                <td>{r.type === 'revenue' ? r.party[0].toUpperCase() + r.party.slice(1) : r.party}<div className="small muted">{r.description}</div></td>
                <td>{r.type === 'revenue' ? `Into ${ACCOUNT_LABEL[r.account ?? '']}` : r.funding_source === 'upac' ? 'UPAC' : 'Club funds'}
                  {r.type !== 'revenue' && r.account && r.account !== 'upac' && <div className="small muted">from {ACCOUNT_LABEL[r.account]}</div>}
                  {r.reference && <div className="small muted">{r.reference}</div>}</td>
                <td className="num" style={{ color: r.amount_cents > 0 ? 'var(--ok)' : undefined }}>{r.amount_cents > 0 ? '+' : '−'}{money(Math.abs(r.amount_cents))}</td>
                <td><span className={`pill ${r.status === 'paid' || r.status === 'received' ? 'ok' : r.status === 'rejected' ? 'bad' : 'warn'}`}>
                  {r.status.replace('_', ' ')}</span></td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={7} className="muted">No transactions match.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  )
}
