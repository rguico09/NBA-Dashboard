import { useIsFetching, useQueryClient } from '@tanstack/react-query'
import { BarChart3, ChevronLeft, CalendarDays, Ellipsis, House, ListOrdered, RefreshCw, WifiOff } from 'lucide-react'
import { useState, useSyncExternalStore } from 'react'
import { Link as RouterLink, Outlet, ScrollRestoration, useNavigate } from 'react-router'
import { Link, NavLink } from './Link'
import { ago, isStale } from '../lib/dates'
import { leaguePath, NBA, NCAA, sameSection, useLeague, usePagePath } from '../lib/league'
import { useMeta } from '../lib/query'
import { GameSheet } from './GameSheet'
import { Install } from './Install'
import { Sheet } from './Sheet'
import { TopNav } from './TopNav'

const TABS = [
  { to: '/', label: 'Home', icon: House },
  { to: '/schedule', label: 'Schedule', icon: CalendarDays },
  { to: '/standings', label: 'Standings', icon: ListOrdered },
  { to: '/players', label: 'Players', icon: BarChart3 },
]
// The pages behind the phone tab bar's More button. The desktop bar has its own list in TopNav.
const MORE: { to: string; label?: string }[] = [
  { to: '/teams', label: 'Teams' },
  { to: '/bracket' }, // named by the league
  { to: '/compare', label: 'Compare players' },
  { to: '/injuries', label: 'Availability' },
  { to: '/transactions', label: 'Transactions' },
  { to: '/history', label: 'History' },
  { to: '/records', label: 'Records' },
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

/** Moves between the leagues. The one on show leads to its Home page, as a site's name usually does. */
function LeagueSwitch() {
  const current = useLeague()
  const page = usePagePath()
  return (
    <nav className="leagues" aria-label="League">
      {[NBA, NCAA].map((league) => (
        <RouterLink key={league.key} to={league === current ? leaguePath(league, '/') : sameSection(league, page)}
          aria-current={league === current ? 'true' : undefined}
          title={league === current ? `${league.name} home` : `Switch to ${league.name === 'NCAA' ? 'NCAA Division I men’s basketball' : 'the NBA'}`}>{league.name}</RouterLink>
      ))}
    </nav>
  )
}

/** An installed app has no browser controls, so pages below the main tabs get their own back button. */
function BackButton() {
  const navigate = useNavigate()
  const league = useLeague()
  const pathname = usePagePath()
  if (TABS.some((tab) => tab.to === pathname)) return null
  const parent = pathname.startsWith('/players/') ? '/players' : pathname.startsWith('/teams/') ? '/teams' : '/'
  // React Router numbers each step, so 0 means this page was opened directly.
  const back = () => (window.history.state?.idx > 0 ? navigate(-1) : navigate(leaguePath(league, parent)))
  return <button className="icon-button back" aria-label="Back" onClick={back}><ChevronLeft size={26} aria-hidden /></button>
}

export function Layout() {
  const { data: meta, isFetching } = useMeta()
  const online = useSyncExternalStore(subscribeToConnection, () => navigator.onLine)
  const league = useLeague()
  const pathname = usePagePath()
  const [moreOpen, setMoreOpen] = useState(false)
  const inMore = MORE.some((page) => pathname.startsWith(page.to))

  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="topbar">
        <div className="topbar-inner">
          <BackButton />
          <LeagueSwitch />
          <Link to="/" className="brand"><span>{meta?.season_label}</span></Link>
          <TopNav />
          {meta && !isFetching && isStale(meta.updated) && <span className="updated">Updated {ago(meta.updated)}</span>}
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
            <li key={page.to}><Link to={page.to} onClick={() => setMoreOpen(false)}>{page.label ?? league.bracket}</Link></li>
          ))}
        </ul>
        <Install />
      </Sheet>

      <GameSheet />
      <ScrollRestoration />
    </>
  )
}
