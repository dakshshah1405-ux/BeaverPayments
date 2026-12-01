import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, money, type RequestView } from '../api'
import { useSession } from '../App'

export default function Requests() {
  const { me } = useSession()
  const [rows, setRows] = useState<RequestView[]>([])
  useEffect(() => { api.get<RequestView[]>('/requests').then(setRows) }, [])

  return (
    <>
      <div className="page-head">
        <div><h1>Funding requests</h1><div className="muted">UPAC requests, checked against the handbook before you submit</div></div>
        {(me.role === 'treasurer' || me.role === 'officer') && <Link className="btn" to="/requests/new"><strong>New request</strong></Link>}
      </div>
      <div className="card">
        <table>
          <thead><tr><th>Event</th><th>Date</th><th className="num">Requested</th><th>Flags</th><th>Status</th></tr></thead>
          <tbody>
            {rows.map((r) => {
              const open = r.flags.filter((f) => f.status === 'open').length
              return (
                <tr key={r.id}>
                  <td><Link to={`/requests/${r.id}`}>{r.event_name}</Link></td>
                  <td>{r.event_date}</td>
                  <td className="num">{money(r.requested_cents)}</td>
                  <td>{r.validated_at ? (open ? <span className="pill bad">{open} open</span> : <span className="pill ok">none open</span>) : <span className="pill">not checked</span>}</td>
                  <td><span className={`pill ${r.status === 'ready' ? 'ok' : 'warn'}`}>{r.status === 'ready' ? 'Ready to submit' : 'Draft'}</span></td>
                </tr>
              )
            })}
            {!rows.length && <tr><td colSpan={5} className="muted">No requests yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  )
}
