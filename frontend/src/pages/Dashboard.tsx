import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, money, type BudgetView, type ExpenseView, type RequestView, type SummaryRow } from '../api'
import { sheetPath } from './Events'
import { useSession } from '../App'
import { BudgetTable } from './Budget'
import type { HandoffView } from './Handoff'

export default function Dashboard() {
  const { me, refresh } = useSession()
  const [incoming, setIncoming] = useState<HandoffView | null>(null)
  const [err, setErr] = useState('')
  const [budgets, setBudgets] = useState<BudgetView[]>([])
  const [requests, setRequests] = useState<RequestView[]>([])
  const [queue, setQueue] = useState<ExpenseView[]>([])
  const [mine, setMine] = useState<ExpenseView[]>([])
  const [toPay, setToPay] = useState<ExpenseView[]>([])
  const [bills, setBills] = useState<ExpenseView[]>([])
  const [eventRows, setEventRows] = useState<SummaryRow[]>([])
  const money_ = ['treasurer', 'officer', 'adviser', 'viewer'].includes(me.role)

  useEffect(() => {
    if (me.role === 'treasurer') api.get<ExpenseView[]>('/payments/due').then(setToPay)
    if (money_) {
      api.get<ExpenseView[]>('/vendor-bills').then(setBills).catch(() => {})
      api.get<SummaryRow[]>('/event-summary').then(setEventRows).catch(() => {})
    }
  }, [me.role, money_])

  useEffect(() => {
    api.get<BudgetView[]>('/budgets').then(setBudgets)
    api.get<ExpenseView[]>('/reimbursements/mine').then(setMine)
    if (me.role !== 'member' && me.role !== 'viewer') api.get<RequestView[]>('/requests').then(setRequests)
    if (me.role === 'treasurer' || me.role === 'adviser' || me.role === 'officer') api.get<ExpenseView[]>('/approvals').then(setQueue)
    api.get<{ handoff: HandoffView | null }>('/handoff/incoming').then((r) => setIncoming(r.handoff)).catch(() => {})
  }, [me.role])

  const accept = async () => {
    if (!incoming) return
    setErr('')
    try {
      await api.post(`/handoff/${incoming.id}/accept`)
      refresh()
    } catch (e) {
      setErr((e as Error).message)
    }
  }

  const current = budgets.find((b) => b.status === 'active') ?? budgets[0]
  const openFlags = requests.reduce((n, r) => n + r.flags.filter((f) => f.status === 'open').length, 0)

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Hi, {me.name.split(' ')[0]}</h1>
          <div className="muted">{me.org.name}</div>
        </div>
      </div>
      {incoming && (
        <div className="card">
          <h2>{incoming.from_user.name} picked you as the next treasurer</h2>
          <p className="muted">Read the handoff summary below. Accepting gives you the treasurer role; {incoming.from_user.name} keeps read-only access.</p>
          <div style={{ whiteSpace: 'pre-wrap' }} className="small">{incoming.summary}</div>
          {err && <div className="banner err" style={{ marginTop: 10 }}>{err}</div>}
          <button className="primary" style={{ marginTop: 12 }} onClick={accept}>Accept treasurer role</button>
        </div>
      )}
      <div className="grid cols-3">
        <div className="card stat">
          <div className="l">{current ? `${current.semester} spent` : 'No budget yet'}</div>
          <div className="v">{current ? money(current.spent_cents) : '—'}</div>
          <div className="muted small">{current && `of ${money(current.planned_cents)} planned`}</div>
        </div>
        {me.role === 'member' || me.role === 'viewer' ? (
          <div className="card stat">
            <div className="l">My reimbursements waiting</div>
            <div className="v">{mine.filter((e) => e.status === 'pending' || e.status === 'waiting_adviser').length}</div>
            <Link to="/reimbursements" className="small">Submit a receipt</Link>
          </div>
        ) : (
          <div className="card stat">
            <div className="l">Funding requests</div>
            <div className="v">{requests.length}</div>
            <div className="muted small">{openFlags} open compliance flag{openFlags === 1 ? '' : 's'}</div>
          </div>
        )}
        <div className="card stat">
          <div className="l">{me.role === 'adviser' ? 'Waiting for your sign-off' : 'Waiting for approval'}</div>
          <div className="v">{me.role === 'treasurer' || me.role === 'adviser' || me.role === 'officer' ? queue.length : '—'}</div>
          {(me.role === 'treasurer' || me.role === 'adviser' || me.role === 'officer') && <Link to="/approvals" className="small">Open approvals</Link>}
        </div>
      </div>
      {money_ && (
        <div className="grid cols-3">
          <div className="card stat">
            <div className="l">Approved, waiting to be paid</div>
            <div className="v">{me.role === 'treasurer' ? money(toPay.reduce((n, e) => n + e.amount_cents, 0)) : '—'}</div>
            {me.role === 'treasurer' && <Link to="/approvals" className="small">{toPay.length} to pay</Link>}
          </div>
          {(() => {
            const open = bills.filter((e) => ['pending', 'waiting_adviser', 'approved'].includes(e.status))
            const late = open.filter((e) => e.due_date && e.due_date < new Date().toLocaleDateString('en-CA'))
            return (
              <div className="card stat">
                <div className="l">Unpaid vendor bills</div>
                <div className="v">{money(open.reduce((n, e) => n + e.amount_cents, 0))}</div>
                <Link to="/vendors" className="small">{open.length} open{late.length ? ` · ${late.length} overdue` : ''}</Link>
              </div>
            )
          })()}
          <div className="card stat">
            <div className="l">Net to the club, all events</div>
            <div className="v">{money(eventRows.reduce((n, r) => n + r.net_cents, 0))}</div>
            <Link to="/events" className="small">See every event</Link>
          </div>
        </div>
      )}
      {money_ && eventRows.some((r) => r.event_id && (r.cost_cents || r.revenue_cents)) && (
        <div className="card">
          <h2>Events</h2>
          <table>
            <thead><tr><th>Event</th><th className="num">Revenue</th><th className="num">Spent</th><th className="num">Net</th></tr></thead>
            <tbody>
              {eventRows.filter((r) => r.cost_cents || r.revenue_cents).map((r) => (
                <tr key={r.key}>
                  <td><Link to={sheetPath(r)}>{r.label}</Link></td>
                  <td className="num">{money(r.revenue_cents)}</td>
                  <td className="num">{money(r.cost_cents)}</td>
                  <td className="num" style={{ color: r.net_cents < 0 ? 'var(--bad)' : undefined }}>{money(r.net_cents)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {current && (
        <div className="card">
          <h2>{current.semester} budget</h2>
          <BudgetTable b={current} />
        </div>
      )}
    </>
  )
}
