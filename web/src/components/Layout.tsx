import { useIsFetching, useQueryClient } from '@tanstack/react-query'
import { BarChart3, ChevronLeft, CalendarDays, Ellipsis, House, ListOrdered, RefreshCw, WifiOff } from 'lucide-react'
import { useState, useSyncExternalStore } from 'react'
import { Link, NavLink, Outlet, ScrollRestoration, useLocation, useNavigate } from 'react-router'
import { ago } from '../lib/dates'
import { useMeta } from '../lib/query'
import { GameSheet } from './GameSheet'
import { Install } from './Install'
import { Sheet } from './Sheet'

const TABS = [
  { to: '/', label: 'Home', icon: House },
  { to: '/schedule', label: 'Schedule', icon: CalendarDays },
  { to: '/standings', label: 'Standings', icon: ListOrdered },
  { to: '/players', label: 'Players', icon: BarChart3 },
]
// `short` is used in the desktop bar, where space is tight.
const MORE = [
  { to: '/teams', label: 'Teams', short: 'Teams' },
  { to: '/bracket', label: 'Playoff bracket', short: 'Bracket' },
  { to: '/compare', label: 'Compare players', short: 'Compare' },
  { to: '/injuries', label: 'Injury report', short: 'Injuries' },
  { to: '/history', label: 'History', short: 'History' },
  { to: '/records', label: 'Records', short: 'Records' },
]

function subscribeToConnection(listener: () => void) {
  window.addEventListener('online', listener)
  window.addEventListener('offline', listener)
  return () => {
    window.removeEventListener('online', listener)
    window.removeEventListener('offline', listener)
  }
}

function RefreshButton() {
  const client = useQueryClient()
  const busy = useIsFetching() > 0
  return (
    <button className="icon-button" aria-label="Load the latest data" aria-busy={busy} title="Load the latest data"
      onClick={() => client.invalidateQueries()}>
      <RefreshCw size={20} className={busy ? 'spin' : undefined} aria-hidden />
    </button>
  )
}

/** An installed app has no browser controls, so pages below the main tabs get their own back button. */
function BackButton() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  if (TABS.some((tab) => tab.to === pathname)) return null
  const parent = pathname.startsWith('/players/') ? '/players' : pathname.startsWith('/teams/') ? '/teams' : '/'
  // React Router numbers each step, so 0 means this page was opened directly.
  const back = () => (window.history.state?.idx > 0 ? navigate(-1) : navigate(parent))
  return <button className="icon-button back" aria-label="Back" onClick={back}><ChevronLeft size={26} aria-hidden /></button>
}

export function Layout() {
  const { data: meta } = useMeta()
  const online = useSyncExternalStore(subscribeToConnection, () => navigator.onLine)
  const { pathname } = useLocation()
  const [moreOpen, setMoreOpen] = useState(false)
  const inMore = MORE.some((page) => pathname.startsWith(page.to))

  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="topbar">
        <div className="topbar-inner">
          <BackButton />
          <Link to="/" className="brand">NBA <span>{meta?.season_label}</span></Link>
          <nav className="topnav" aria-label="Pages">
            {TABS.slice(1).map((page) => <NavLink key={page.to} to={page.to}>{page.label}</NavLink>)}
            {MORE.map((page) => <NavLink key={page.to} to={page.to}>{page.short}</NavLink>)}
          </nav>
          {meta && <span className="updated">Updated {ago(meta.updated)}</span>}
          <RefreshButton />
        </div>
      </header>

      {!online && (
        <p className="offline" role="status">
          <WifiOff size={16} aria-hidden /> You are offline. Showing saved data{meta && ` from ${ago(meta.updated)}`}.
        </p>
      )}

      <main id="main" tabIndex={-1}><Outlet /></main>

      <nav className="tabbar" aria-label="Main pages">
        {TABS.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === '/'}><Icon size={22} aria-hidden />{label}</NavLink>
        ))}
        <button className={inMore ? 'active' : undefined} aria-haspopup="dialog" onClick={() => setMoreOpen(true)}>
          <Ellipsis size={22} aria-hidden />More
        </button>
      </nav>

      <Sheet title="More" open={moreOpen} onClose={() => setMoreOpen(false)}>
        <ul className="menu">
          {MORE.map((page) => (
            <li key={page.to}><Link to={page.to} onClick={() => setMoreOpen(false)}>{page.label}</Link></li>
          ))}
        </ul>
        <Install />
      </Sheet>

      <GameSheet />
      <ScrollRestoration />
    </>
  )
}
