import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { api, getToken, setToken, type Me, type Role } from './api'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Budget from './pages/Budget'
import Requests from './pages/Requests'
import RequestDetail from './pages/RequestDetail'
import Reimbursements from './pages/Reimbursements'
import Approvals from './pages/Approvals'
import Assistant from './pages/Assistant'
import Decisions from './pages/Decisions'
import Members from './pages/Members'
import Handoff from './pages/Handoff'
import VendorBills from './pages/VendorBills'
import { EventSheetPage, EventSummary } from './pages/Events'
import Ledger from './pages/Ledger'
import Settings from './pages/Settings'

interface Session {
  me: Me
  refresh: () => void
}
const SessionCtx = createContext<Session | null>(null)
export const useSession = () => useContext(SessionCtx)!

const NAV: { to: string; label: string; roles: Role[]; agent?: boolean }[] = [
  { to: '/', label: 'Dashboard', roles: ['treasurer', 'officer', 'member', 'adviser', 'viewer'] },
  { to: '/events', label: 'Events', roles: ['treasurer', 'officer', 'adviser', 'viewer'] },
  { to: '/reimbursements', label: 'Reimbursements', roles: ['treasurer', 'officer', 'member', 'adviser'] },
  { to: '/vendors', label: 'Vendor bills', roles: ['treasurer', 'officer', 'adviser', 'viewer'] },
  { to: '/approvals', label: 'Approvals', roles: ['treasurer', 'officer', 'adviser'] },
  { to: '/ledger', label: 'Ledger', roles: ['treasurer', 'officer', 'adviser', 'viewer'] },
  { to: '/budget', label: 'Semester budget', roles: ['treasurer', 'officer', 'member', 'adviser', 'viewer'] },
  { to: '/requests', label: 'UPAC funding requests', roles: ['treasurer', 'officer', 'adviser'] },
  { to: '/assistant', label: 'AI Assistant', roles: ['treasurer', 'officer', 'member', 'adviser'], agent: true },
  { to: '/decisions', label: 'Decision log', roles: ['treasurer', 'officer', 'adviser'] },
  { to: '/members', label: 'Members', roles: ['treasurer'] },
  { to: '/handoff', label: 'Year-End Handoff', roles: ['treasurer'] },
  { to: '/settings', label: 'Settings', roles: ['treasurer'] },
]

export default function App() {
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(!!getToken())

  const refresh = useCallback(() => {
    if (!getToken()) {
      setMe(null)
      setLoading(false)
      return
    }
    api
      .get<Me>('/auth/me')
      .then(setMe)
      .catch(() => setMe(null))
      .finally(() => setLoading(false))
  }, [])

  useEffect(refresh, [refresh])

  if (loading) return <div className="login"><span className="spinner" /></div>
  if (!me) return <Login onLogin={refresh} />

  const logout = () => {
    setToken(null)
    setMe(null)
  }
  const can = (roles: Role[]) => roles.includes(me.role)

  return (
    <SessionCtx.Provider value={{ me, refresh }}>
      <div className="shell">
        <nav className="side">
          <div className="brand">
            <img src="/logo.svg" alt="" />
            BeaverPayments
          </div>
          {NAV.filter((n) => can(n.roles)).map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'}>
              {n.label} {n.agent && <span className="ai-tag">AI</span>}
            </NavLink>
          ))}
          <div className="who">
            <div><strong>{me.name}</strong></div>
            <div>{me.role === 'viewer' ? 'Former treasurer (read-only)' : me.role[0].toUpperCase() + me.role.slice(1)} · {me.org.name}</div>
            <button onClick={logout}>Sign out</button>
          </div>
        </nav>
        <main>
          {me.role === 'viewer' && (
            <div className="banner warn">You handed the treasurer role over. You can still look at the records but can't change anything.</div>
          )}
          {!me.ai_available && (
            <div className="banner warn">
              AI agents are offline (no API key or the service is down). Everything still works: rule checks run
              without AI review and receipts are typed in by hand.
            </div>
          )}
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/budget" element={<Budget />} />
            {can(['treasurer', 'officer', 'adviser']) && <Route path="/requests" element={<Requests />} />}
            {can(['treasurer', 'officer', 'adviser']) && <Route path="/requests/:id" element={<RequestDetail />} />}
            <Route path="/reimbursements" element={<Reimbursements />} />
            {can(['treasurer', 'officer', 'adviser']) && <Route path="/approvals" element={<Approvals />} />}
            {can(['treasurer', 'officer', 'adviser', 'viewer']) && <Route path="/events" element={<EventSummary />} />}
            {can(['treasurer', 'officer', 'adviser', 'viewer']) && <Route path="/events/:key" element={<EventSheetPage />} />}
            {can(['treasurer', 'officer', 'adviser', 'viewer']) && <Route path="/vendors" element={<VendorBills />} />}
            {can(['treasurer', 'officer', 'adviser', 'viewer']) && <Route path="/ledger" element={<Ledger />} />}
            {can(['treasurer']) && <Route path="/settings" element={<Settings />} />}
            <Route path="/assistant" element={<Assistant />} />
            {can(['treasurer', 'officer', 'adviser']) && <Route path="/decisions" element={<Decisions />} />}
            {can(['treasurer']) && <Route path="/members" element={<Members />} />}
            {can(['treasurer']) && <Route path="/handoff" element={<Handoff />} />}
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </main>
      </div>
    </SessionCtx.Provider>
  )
}
