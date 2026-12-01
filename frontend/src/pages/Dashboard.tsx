import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, money, type BudgetView, type ExpenseView, type RequestView } from '../api'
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

  useEffect(() => {
    api.get<BudgetView[]>('/budgets').then(setBudgets)
    api.get<ExpenseView[]>('/reimbursements/mine').then(setMine)
    if (me.role !== 'member' && me.role !== 'viewer') api.get<RequestView[]>('/requests').then(setRequests)
    if (me.role === 'treasurer' || me.role === 'adviser') api.get<ExpenseView[]>('/approvals').then(setQueue)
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
          <div className="v">{me.role === 'treasurer' || me.role === 'adviser' ? queue.length : '—'}</div>
          {(me.role === 'treasurer' || me.role === 'adviser') && <Link to="/approvals" className="small">Open approvals</Link>}
        </div>
      </div>
      {current && (
        <div className="card">
          <h2>{current.semester} budget</h2>
          <BudgetTable b={current} />
        </div>
      )}
    </>
  )
}
