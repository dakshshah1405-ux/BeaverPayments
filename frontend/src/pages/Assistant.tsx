import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'

interface Reply {
  intent: string
  mode: string
  reply: string
  result: { type: string; request_id?: number; suggestion_id?: number } | null
}
interface Msg { from: 'user' | 'bot'; text: string; reply?: Reply }

const EXAMPLES = ['Check my Garba Night request', 'Draft a budget for Spring 2027', 'Are there any duplicate receipts?', 'Approve all pending reimbursements']

export default function Assistant() {
  const [msgs, setMsgs] = useState<Msg[]>([
    { from: 'bot', text: 'Hi! I can check a funding request against UPAC rules, draft a budget, or look for duplicate receipts and overspending. I only make suggestions; you decide.' },
  ])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)

  const send = async (t: string) => {
    if (!t.trim() || busy) return
    setMsgs((m) => [...m, { from: 'user', text: t }])
    setText('')
    setBusy(true)
    try {
      const r = await api.post<Reply>('/assistant', { text: t })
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
        <div><h1>AI Assistant</h1><div className="muted">The Orchestrator Agent sends your request to the right agent</div></div>
      </div>
      <div className="card">
        <div className="chat">
          {msgs.map((m, i) => (
            <div key={i} className={`msg ${m.from}`}>
              {m.from === 'bot' && (
                <div className="who">Assistant{m.reply && ` · ${m.reply.intent.replace('_', ' ')}${m.reply.mode !== 'agent' ? ' · AI offline, keyword routing' : ''}`}</div>
              )}
              {m.text}
              {m.reply?.result?.type === 'compliance' && m.reply.result.request_id && (
                <div style={{ marginTop: 8 }}><Link to={`/requests/${m.reply.result.request_id}`}>Open the request to review the flags →</Link></div>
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
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder='Try "Check my Garba Night request"' style={{ flex: 1 }} />
          <button className="primary" disabled={busy || !text.trim()}>Send</button>
        </form>
        <div className="row" style={{ marginTop: 10 }}>
          {EXAMPLES.map((x) => <button key={x} className="small" onClick={() => send(x)} disabled={busy}>{x}</button>)}
        </div>
      </div>
    </>
  )
}
