import { useEffect, useState } from 'react'
import { api, type EventTag } from '../api'

// What the person picked: a tag id, "General" (both empty) or a typed "Other" name.
export interface EventChoice {
  event_id: number | null
  event_other: string | null
}

export const GENERAL: EventChoice = { event_id: null, event_other: null }

export function useEvents(includeArchived = false) {
  const [events, setEvents] = useState<EventTag[]>([])
  const load = () => {
    api.get<EventTag[]>(`/events${includeArchived ? '?include_archived=true' : ''}`).then(setEvents).catch(() => setEvents([]))
  }
  useEffect(load, [includeArchived])
  return { events, reload: load }
}

/** Event dropdown: the treasurer's tags, then General, then Other (type a name). */
export function EventPicker({ value, onChange, label = 'Event', allowOther = true }: {
  value: EventChoice
  onChange: (v: EventChoice) => void
  label?: string
  allowOther?: boolean
}) {
  const { events } = useEvents()
  const [typing, setTyping] = useState(value.event_other !== null)
  const selected = value.event_id ? String(value.event_id) : typing ? 'other' : 'general'

  const pick = (v: string) => {
    if (v === 'other') {
      setTyping(true)
      onChange({ event_id: null, event_other: '' })
    } else {
      setTyping(false)
      onChange(v === 'general' ? GENERAL : { event_id: Number(v), event_other: null })
    }
  }

  return (
    <>
      <label className="field"><span>{label}</span>
        <select value={selected} onChange={(e) => pick(e.target.value)}>
          {events.map((ev) => <option key={ev.id} value={ev.id}>{ev.name}</option>)}
          <option value="general">General (not for one event)</option>
          {allowOther && <option value="other">Other… (type the event name)</option>}
        </select>
      </label>
      {typing && (
        <label className="field"><span>Event name</span>
          <input autoFocus value={value.event_other ?? ''} placeholder="e.g. Bollywood Movie Night"
                 onChange={(e) => onChange({ event_id: null, event_other: e.target.value })} />
        </label>
      )}
    </>
  )
}

/** Club funds or UPAC. */
export function FundingPicker({ value, onChange, label = 'Paid for by' }: {
  value: string
  onChange: (v: 'club' | 'upac') => void
  label?: string
}) {
  return (
    <label className="field"><span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value as 'club' | 'upac')}>
        <option value="club">Club funds (our own money)</option>
        <option value="upac">UPAC funding</option>
      </select>
    </label>
  )
}
