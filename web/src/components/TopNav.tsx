import { ChevronDown } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink } from './Link'
import { useLeague, usePagePath, type League } from '../lib/league'

interface Page { to: string; label: string }

const nav = (league: League): (Page | { label: string; pages: Page[] })[] => [
  { to: '/schedule', label: 'Schedule' },
  { to: '/teams', label: 'Teams' },
  { label: 'Standings', pages: [
    { to: '/standings', label: 'Standings' },
    { to: '/bracket', label: league.bracket },
  ] },
  { label: 'Players', pages: [
    { to: '/players', label: 'Player stats' },
    { to: '/compare', label: 'Compare players' },
    { to: '/injuries', label: 'Availability' },
    { to: '/transactions', label: 'Transactions' },
  ] },
  { label: 'History', pages: [
    { to: '/history', label: 'Champions and awards' },
    { to: '/records', label: 'Records' },
  ] },
]

/** The desktop page links. Menus open by click or keyboard; hovering is an extra for mouse users. */
export function TopNav() {
  const league = useLeague()
  const pathname = usePagePath()
  const [open, setOpen] = useState<string | null>(null)
  const bar = useRef<HTMLElement>(null)
  const hovering = useRef(false)

  useEffect(() => {
    if (!open) return
    const onPress = (event: PointerEvent) => {
      if (!bar.current?.contains(event.target as Node)) setOpen(null)
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      // Focus inside a closing menu would be lost, so it goes back to the menu's button.
      const button = bar.current?.querySelector<HTMLElement>('[aria-expanded="true"]')
      if (button?.parentElement?.contains(document.activeElement)) button.focus()
      setOpen(null)
    }
    document.addEventListener('pointerdown', onPress)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onPress)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <nav className="topnav" aria-label="Pages" ref={bar}>
      {nav(league).map((item) => {
        if ('to' in item) return <NavLink key={item.to} to={item.to}>{item.label}</NavLink>
        const { label, pages } = item
        const shown = open === label
        const active = pages.some(({ to }) => pathname === to || pathname.startsWith(`${to}/`))
        return (
          <div key={label} className="nav-group"
            onPointerEnter={(event) => {
              if (event.pointerType !== 'mouse') return
              hovering.current = true
              setOpen(label)
            }}
            onPointerLeave={(event) => {
              if (event.pointerType !== 'mouse') return
              hovering.current = false
              setOpen(null)
            }}
            onBlur={(event) => {
              // Safari does not focus clicked links, so only a move to another element counts as leaving.
              if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setOpen(null)
            }}>
            <button className={active ? 'active' : undefined} aria-expanded={shown}
              // A mouse click on a menu that hovering already opened should not close it again.
              onClick={(event) => setOpen(shown && !(hovering.current && event.detail > 0) ? null : label)}>
              {label}<ChevronDown size={16} aria-hidden />
            </button>
            {shown && (
              <ul className="nav-menu">
                {pages.map((page) => (
                  <li key={page.to}><NavLink to={page.to} onClick={() => setOpen(null)}>{page.label}</NavLink></li>
                ))}
              </ul>
            )}
          </div>
        )
      })}
    </nav>
  )
}
