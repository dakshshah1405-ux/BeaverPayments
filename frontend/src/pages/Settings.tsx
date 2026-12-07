import { useEffect, useState } from 'react'
import { api, money, toCents, type EventTag } from '../api'
import { useSession } from '../App'
import { useEvents } from './EventPicker'

const KINDS: EventTag['kind'][] = ['cultural', 'social', 'sports', 'other']
const cap = (s: string) => s[0].toUpperCase() + s.slice(1)

interface Draft { name: string; kind: EventTag['kind']; event_date: string; semester: string; planned: string }
const blank: Draft = { name: '', kind: 'cultural', event_date: '', semester: '', planned: '' }
const toBody = (d: Draft) => ({ name: d.name, kind: d.kind, event_date: d.event_date || null, semester: d.semester || null,
                                planned_cents: d.planned.trim() ? toCents(d.planned) : null })

function EventForm({ init, onSave, onCancel, label }: { init: Draft; onSave: (d: Draft) => Promise<void>; onCancel?: () => void; label: string }) {
  const [d, setD] = useState(init)
  const [err, setErr] = useState('')
  const set = (k: keyof Draft) => (e: { target: { value: string } }) => setD({ ...d, [k]: e.target.value })
  const save = async () => {
    setErr('')
    try { await onSave(d); setD(blank) } catch (e) { setErr((e as Error).message) }
  }
  return (
    <>
      {err && <div className="banner err">{err}</div>}
      <div className="form-grid">
        <label className="field"><span>Event name</span><input value={d.name} placeholder="e.g. Diwali Night" onChange={set('name')} /></label>
        <label className="field"><span>Kind</span>
          <select value={d.kind} onChange={set('kind')}>{KINDS.map((k) => <option key={k} value={k}>{cap(k)}</option>)}</select>
        </label>
        <label className="field"><span>Date (optional)</span><input type="date" value={d.event_date} onChange={set('event_date')} /></label>
        <label className="field"><span>Semester (optional)</span><input value={d.semester} placeholder="Fall 2026" onChange={set('semester')} /></label>
        <label className="field"><span>Event budget ($, optional)</span><input inputMode="decimal" value={d.planned} onChange={set('planned')} /></label>
      </div>
      <div className="row">
        <button className="primary" disabled={!d.name.trim()} onClick={save}>{label}</button>
        {onCancel && <button onClick={onCancel}>Cancel</button>}
      </div>
    </>
  )
}

export default function Settings() {
  const { refresh } = useSession()
  const { events, reload } = useEvents(true)
  const [editing, setEditing] = useState<number | null>(null)
  const [others, setOthers] = useState<{ name: string; count: number; total_cents: number }[]>([])
  const [settings, setSettings] = useState<{ require_adviser_signoff: boolean; adviser_limit_cents: number } | null>(null)
  const [msg, setMsg] = useState('')

  const loadOthers = () => { api.get<typeof others>('/events/other-names').then(setOthers) }
  useEffect(() => {
    loadOthers()
    api.get<typeof settings>('/settings').then(setSettings)
  }, [])

  const create = async (d: Draft) => { await api.post('/events', toBody(d)); reload(); setMsg(`Added ${d.name}. It is now in the dropdown.`) }
  const update = async (id: number, d: Draft) => { await api.put(`/events/${id}`, toBody(d)); setEditing(null); reload() }
  const archive = async (ev: EventTag) => { await api.put(`/events/${ev.id}`, { active: !ev.active }); reload() }

  // Turn a typed "Other" name into a tag (or move it into an existing one).
  const makeTag = async (name: string, into: string) => {
    let id = Number(into)
    if (!id) id = (await api.post<EventTag>('/events', { name, kind: 'other' })).id
    const r = await api.post<{ moved: number }>(`/events/${id}/absorb-other`, { name })
    setMsg(`Moved ${r.moved} item${r.moved === 1 ? '' : 's'} into ${into ? events.find((e) => e.id === id)?.name : name}.`)
    reload(); loadOthers()
  }

  const saveSignoff = async (on: boolean) => {
    setSettings(await api.put('/settings', { require_adviser_signoff: on }))
    refresh()
  }

  return (
    <>
      <div className="page-head">
        <div><h1>Settings</h1><div className="muted">Event tags for the reimbursement dropdown, and how approvals work</div></div>
      </div>
      {msg && <div className="banner ok">{msg}</div>}
      <div className="card">
        <h2>Add an event</h2>
        <p className="muted small">Members pick these when they submit a reimbursement. "General" and "Other (type a name)" are always there too.</p>
        <EventForm init={blank} onSave={create} label="Add event" />
      </div>
      <div className="card">
        <h2>Event tags</h2>
        <table>
          <thead><tr><th>Event</th><th>Kind</th><th>Date</th><th className="num">Budget</th><th className="num">Spent</th><th></th></tr></thead>
          <tbody>
            {events.map((ev) => editing === ev.id ? (
              <tr key={ev.id}><td colSpan={6}>
                <EventForm label="Save" onCancel={() => setEditing(null)} onSave={(d) => update(ev.id, d)}
                  init={{ name: ev.name, kind: ev.kind, event_date: ev.event_date ?? '', semester: ev.semester ?? '',
                          planned: ev.planned_cents != null ? String(ev.planned_cents / 100) : '' }} />
              </td></tr>
            ) : (
              <tr key={ev.id} style={{ opacity: ev.active ? 1 : 0.55 }}>
                <td>{ev.name}{!ev.active && <span className="pill" style={{ marginLeft: 6 }}>archived</span>}<div className="small muted">{ev.semester}</div></td>
                <td>{cap(ev.kind)}</td>
                <td>{ev.event_date ?? '—'}</td>
                <td className="num">{ev.planned_cents != null ? money(ev.planned_cents) : '—'}</td>
                <td className="num">{money(ev.spent_cents ?? 0)}</td>
                <td className="row" style={{ justifyContent: 'flex-end' }}>
                  <button onClick={() => setEditing(ev.id)}>Edit</button>
                  <button onClick={() => archive(ev)}>{ev.active ? 'Archive' : 'Restore'}</button>
                </td>
              </tr>
            ))}
            {!events.length && <tr><td colSpan={6} className="muted">No events yet. Add your first one above.</td></tr>}
          </tbody>
        </table>
        <p className="small muted" style={{ marginTop: 8 }}>Archiving hides an event from the dropdown but keeps its records and its sheet.</p>
      </div>
      <div className="card">
        <h2>"Other" names to review</h2>
        <p className="muted small">Names people typed after picking "Other". Make one a tag so it gets its own sheet, or move it into an existing event.</p>
        <table>
          <tbody>
            {others.map((o) => <OtherRow key={o.name} o={o} events={events.filter((e) => e.active)} onGo={makeTag} />)}
            {!others.length && <tr><td className="muted">Nothing to review.</td></tr>}
          </tbody>
        </table>
      </div>
      {settings && (
        <div className="card">
          <h2>Approvals</h2>
          <label className="row">
            <input type="checkbox" checked={settings.require_adviser_signoff} onChange={(e) => saveSignoff(e.target.checked)} />
            Also ask the adviser to sign off on expenses over {money(settings.adviser_limit_cents)}
          </label>
          <p className="small muted" style={{ marginTop: 6 }}>
            Off: the treasurer's approval is final. Either way, an officer approves the treasurer's own reimbursements.
          </p>
        </div>
      )}
    </>
  )
}

function OtherRow({ o, events, onGo }: { o: { name: string; count: number; total_cents: number }; events: EventTag[];
                                         onGo: (name: string, into: string) => Promise<void> }) {
  const [into, setInto] = useState('')
  const [err, setErr] = useState('')
  const go = async () => { setErr(''); try { await onGo(o.name, into) } catch (e) { setErr((e as Error).message) } }
  return (
    <tr>
      <td><strong>{o.name}</strong><div className="small muted">{o.count} item{o.count === 1 ? '' : 's'} · {money(o.total_cents)}</div>
        {err && <div className="small" style={{ color: 'var(--bad)' }}>{err}</div>}</td>
      <td style={{ width: 260 }}>
        <select value={into} onChange={(e) => setInto(e.target.value)}>
          <option value="">Make it a new event tag</option>
          {events.map((e) => <option key={e.id} value={e.id}>Move into {e.name}</option>)}
        </select>
      </td>
      <td style={{ width: 90 }}><button className="primary" onClick={go}>Apply</button></td>
    </tr>
  )
}
