import { useEffect, useState } from 'react'
import { api, money, toCents, type BudgetView, type Suggestion } from '../api'
import { useSession } from '../App'

export function BudgetTable({ b }: { b: BudgetView }) {
  return (
    <table>
      <thead>
        <tr><th>Line item</th><th className="num">Planned</th><th className="num">Spent</th><th className="num">Remaining</th><th></th></tr>
      </thead>
      <tbody>
        {b.line_items.map((li) => {
          const pct = li.planned_cents ? Math.min(100, (li.spent_cents / li.planned_cents) * 100) : 0
          const over = li.remaining_cents < 0
          return (
            <tr key={li.id}>
              <td>{li.category}</td>
              <td className="num">{money(li.planned_cents)}</td>
              <td className="num">{money(li.spent_cents)}</td>
              <td className="num" style={{ color: over ? 'var(--bad)' : undefined }}>{money(li.remaining_cents)}</td>
              <td style={{ width: 140 }}><div className={`bar ${over ? 'over' : ''}`}><span style={{ width: `${pct}%` }} /></div></td>
            </tr>
          )
        })}
        <tr>
          <td><strong>Total</strong></td>
          <td className="num"><strong>{money(b.planned_cents)}</strong></td>
          <td className="num"><strong>{money(b.spent_cents)}</strong></td>
          <td className="num"><strong>{money(b.planned_cents - b.spent_cents)}</strong></td>
          <td></td>
        </tr>
      </tbody>
    </table>
  )
}

interface Row {
  key: number
  category: string
  amount: string
  suggestion?: Suggestion
  decision?: 'accepted' | 'edited' | 'rejected'
}

const SEMESTERS = ['Spring 2027', 'Fall 2027', 'Spring 2028']
let rowKey = 1

function NewBudget({ onSaved, existing }: { onSaved: () => void; existing: string[] }) {
  const [semester, setSemester] = useState(SEMESTERS.find((s) => !existing.includes(s)) ?? SEMESTERS[0])
  const [rows, setRows] = useState<Row[]>([
    { key: rowKey++, category: 'Food', amount: '' },
    { key: rowKey++, category: 'Venue', amount: '' },
    { key: rowKey++, category: 'Travel', amount: '' },
  ])
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')

  const draft = async () => {
    setBusy(true)
    setErr('')
    try {
      const res = await api.post<{ mode: string; suggestions: Suggestion[]; notes: string }>('/budgets/draft', { semester })
      setNote(res.notes)
      if (res.suggestions.length)
        setRows(res.suggestions.map((s) => ({ key: rowKey++, category: s.category, amount: String(s.amount), suggestion: s })))
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const update = (key: number, patch: Partial<Row>) =>
    setRows((rs) => rs.map((r) => {
      if (r.key !== key) return r
      const n = { ...r, ...patch }
      if (n.suggestion && n.decision !== 'rejected' && (patch.amount !== undefined || patch.category !== undefined)) n.decision = 'edited'
      return n
    }))

  const kept = rows.filter((r) => r.decision !== 'rejected')
  const invalid = (r: Row) => r.amount === '' || isNaN(Number(r.amount)) || Number(r.amount) < 0 || !r.category.trim()
  const total = kept.reduce((s, r) => s + (invalid(r) ? 0 : toCents(r.amount)), 0)
  const canSave = kept.length > 0 && !kept.some(invalid)

  const save = async () => {
    setBusy(true)
    setErr('')
    try {
      await api.post('/budgets', {
        semester,
        items: kept.map((r) => ({ category: r.category.trim(), planned_cents: toCents(r.amount) })),
        decisions: rows.filter((r) => r.suggestion).map((r) => ({
          suggestion_id: r.suggestion!.suggestion_id,
          decision: r.decision ?? 'accepted',
        })),
      })
      onSaved()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card">
      <div className="page-head" style={{ marginBottom: 10 }}>
        <h2 style={{ margin: 0 }}>New budget</h2>
        <div className="row">
          <select value={semester} onChange={(e) => setSemester(e.target.value)} style={{ width: 160 }}>
            {SEMESTERS.map((s) => <option key={s}>{s}</option>)}
          </select>
          <button className="agent" onClick={draft} disabled={busy}>
            {busy ? <span className="spinner" /> : null} Draft with Planner Agent
          </button>
        </div>
      </div>
      {note && <div className="banner agent">Planner Agent: {note}</div>}
      {err && <div className="banner err">{err}</div>}
      <table>
        <thead><tr><th>Category</th><th className="num">Planned ($)</th><th>Agent's reason</th><th></th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} style={{ opacity: r.decision === 'rejected' ? 0.45 : 1 }}>
              <td><input value={r.category} disabled={r.decision === 'rejected'} onChange={(e) => update(r.key, { category: e.target.value })} /></td>
              <td style={{ width: 150 }}>
                <input className={r.decision !== 'rejected' && invalid(r) && r.amount !== '' ? 'invalid' : ''} value={r.amount}
                  disabled={r.decision === 'rejected'} inputMode="decimal" onChange={(e) => update(r.key, { amount: e.target.value })} />
              </td>
              <td className="small muted">
                {r.suggestion ? (<><span className="pill agent">Planner</span> {r.suggestion.reason}</>) : ''}
                {r.decision && <> <span className="pill">{r.decision}</span></>}
              </td>
              <td style={{ whiteSpace: 'nowrap' }}>
                {r.suggestion ? (
                  r.decision === 'rejected'
                    ? <button onClick={() => update(r.key, { decision: undefined })}>Undo</button>
                    : <button className="danger" onClick={() => update(r.key, { decision: 'rejected' })}>Reject</button>
                ) : (
                  <button className="danger" onClick={() => setRows((rs) => rs.filter((x) => x.key !== r.key))}>Remove</button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="row" style={{ justifyContent: 'space-between', marginTop: 12 }}>
        <button onClick={() => setRows((rs) => [...rs, { key: rowKey++, category: '', amount: '' }])}>+ Add line</button>
        <div className="row">
          <strong>Total {money(total)}</strong>
          <button className="primary" disabled={!canSave || busy} onClick={save}>Save budget</button>
        </div>
      </div>
      {kept.some(invalid) && <p className="small" style={{ color: 'var(--bad)', marginTop: 8 }}>Every line needs a category and an amount of $0 or more.</p>}
    </div>
  )
}

export default function Budget() {
  const { me } = useSession()
  const [budgets, setBudgets] = useState<BudgetView[]>([])
  const [creating, setCreating] = useState(false)
  const load = () => api.get<BudgetView[]>('/budgets').then(setBudgets)
  useEffect(() => { load() }, [])

  return (
    <>
      <div className="page-head">
        <div><h1>Budget</h1><div className="muted">Planned, spent and remaining for every line item</div></div>
        {me.role === 'treasurer' && !creating && <button className="primary" onClick={() => setCreating(true)}>New budget</button>}
      </div>
      {creating && <NewBudget existing={budgets.map((b) => b.semester)} onSaved={() => { setCreating(false); load() }} />}
      {budgets.map((b) => (
        <div className="card" key={b.id}>
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h2>{b.semester}</h2>
            <span className={`pill ${b.status === 'active' ? 'ok' : ''}`}>{b.status}</span>
          </div>
          <BudgetTable b={b} />
        </div>
      ))}
    </>
  )
}
