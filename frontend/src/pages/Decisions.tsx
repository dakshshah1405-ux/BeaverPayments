import { useEffect, useState } from 'react'
import { api } from '../api'

interface Decision { id: number; subject: string; decision: string; reason: string | null; by: string; at: string; suggestion_id: number | null }

const CLS: Record<string, string> = { accepted: 'ok', approved: 'ok', edited: 'warn', rejected: 'bad', dismissed: 'bad' }

export default function Decisions() {
  const [rows, setRows] = useState<Decision[]>([])
  useEffect(() => { api.get<Decision[]>('/decisions').then(setRows) }, [])
  return (
    <>
      <div className="page-head">
        <div><h1>Decision log</h1><div className="muted">Every agent suggestion and approval, with who decided, when and why</div></div>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>When</th><th>What</th><th>Decision</th><th>By</th><th>Reason</th></tr></thead>
          <tbody>
            {rows.map((d) => (
              <tr key={d.id}>
                <td className="small" style={{ whiteSpace: 'nowrap' }}>{new Date(d.at).toLocaleString()}</td>
                <td>{d.subject} {d.suggestion_id && <span className="pill agent">agent</span>}</td>
                <td><span className={`pill ${CLS[d.decision] ?? ''}`}>{d.decision}</span></td>
                <td>{d.by}</td>
                <td className="small">{d.reason ?? ''}</td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={5} className="muted">No decisions yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  )
}
