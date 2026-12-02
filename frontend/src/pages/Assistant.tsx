import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'

interface Reply {
  intent: string
  mode: string
  reply: string
  result: { type: string; request_id?: number; suggestion_id?: number; tools?: string[] } | null
}
interface Msg { from: 'user' | 'bot'; text: string; reply?: Reply }

// what each read-only tool is called on screen
const TOOL_LABELS: Record<string, string> = {
  search_handbook: 'handbook', list_rules: 'UPAC rules', budget_summary: 'budget',
  my_reimbursements: 'your reimbursements', list_reimbursements: 'reimbursements',
  list_funding_requests: 'funding requests', get_funding_request: 'funding request',
  check_funding_request: 'Compliance Agent', draft_budget: 'Planner Agent', run_audit: 'Audit Agent',
  decision_log: 'decision log',
}

const EXAMPLES = ['How much is left in each budget line?', 'How much does UPAC give for speakers?',
  'Check my Garba Night request', 'Are there any duplicate receipts?', 'Approve all pending reimbursements']

const GREETING = 'Hi! Ask me about your budget, reimbursements, funding requests or UPAC rules. I can look things up ' +
  'and run the Compliance, Planner and Audit Agents, but I only make suggestions; you decide.'

function who(r?: Reply) {
  if (!r) return 'Assistant'
  if (r.mode !== 'agent') return `Assistant · ${r.intent.replace('_', ' ')} · AI offline, keyword routing`
  const used = (r.result?.tools ?? []).map((t) => TOOL_LABELS[t] ?? t)
  return used.length ? `Assistant · looked at: ${used.join(', ')}` : 'Assistant'
}

export default function Assistant() {
  const [msgs, setMsgs] = useState<Msg[]>([{ from: 'bot', text: GREETING }])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)

  const send = async (t: string) => {
    if (!t.trim() || busy) return
    const history = msgs.slice(1).filter((m) => !m.text.startsWith('Error:')).map((m) => ({ from: m.from, text: m.text }))
    setMsgs((m) => [...m, { from: 'user', text: t }])
    setText('')
    setBusy(true)
    try {
      const r = await api.post<Reply>('/assistant', { text: t, history })
      setMsgs((m) => [...m, { from: 'bot', text: r.reply, reply: r }])
    } catch (e) {
      setMsgs((m) => [...m, { from: 'bot', text: `Error: ${(e as Error).message}` }])
    } finally {
      setBusy(false)
    }
  }

  const decide = async (i: number, sid: number, decision: 'accepted' | 'rejected') => {
    await api.post(`/suggestions/${sid}/decision`, { decision })
    setMsgs((m) => m.map((x, k) => (k === i ? { ...x, text: x.text + `\n\n(You ${decision} this.)`, reply: { ...x.reply!, result: null } } : x)))
  }

  return (
    <>
      <div className="page-head">
        <div><h1>AI Assistant</h1><div className="muted">Read-only: it can look things up and make suggestions, but it can't approve, pay or delete anything</div></div>
      </div>
      <div className="card">
        <div className="chat">
          {msgs.map((m, i) => (
            <div key={i} className={`msg ${m.from}`} style={{ whiteSpace: 'pre-wrap' }}>
              {m.from === 'bot' && <div className="who">{who(m.reply)}</div>}
              {m.text}
              {m.reply?.result?.type === 'compliance' && m.reply.result.request_id && (
                <div style={{ marginTop: 8 }}><Link to={`/requests/${m.reply.result.request_id}`}>Open the request to review the flags →</Link></div>
              )}
              {m.reply?.result?.type === 'planner' && (
                <div style={{ marginTop: 8 }}><Link to="/budget">Open Budget to review and save a draft →</Link></div>
              )}
              {m.reply?.result?.type === 'audit' && m.reply.result.suggestion_id && (
                <div className="row" style={{ marginTop: 8 }}>
                  <button className="ok" onClick={() => decide(i, m.reply!.result!.suggestion_id!, 'accepted')}>Accept</button>
                  <button className="danger" onClick={() => decide(i, m.reply!.result!.suggestion_id!, 'rejected')}>Reject</button>
                </div>
              )}
            </div>
          ))}
          {busy && <div className="msg bot"><span className="spinner" /> Working…</div>}
        </div>
        <form className="row" onSubmit={(e) => { e.preventDefault(); send(text) }}>
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder='Try "How much is left in Food?"' style={{ flex: 1 }} />
          <button className="primary" disabled={busy || !text.trim()}>Send</button>
        </form>
        <div className="row" style={{ marginTop: 10 }}>
          {EXAMPLES.map((x) => <button key={x} className="small" onClick={() => send(x)} disabled={busy}>{x}</button>)}
        </div>
      </div>
    </>
  )
}
