import { Link as RouterLink, NavLink as RouterNavLink, useSearchParams, type LinkProps, type NavLinkProps } from 'react-router'
import { leaguePath, useLeague } from '../lib/league'
import { withParams } from '../lib/params'

// Pages write addresses without a league, such as "/teams/2". These keep the visitor in the league they are in.
export const Link = ({ to, ...props }: LinkProps & { to: string }) => <RouterLink to={leaguePath(useLeague(), to)} {...props} />
export const NavLink = ({ to, ...props }: NavLinkProps & { to: string }) => <RouterNavLink to={leaguePath(useLeague(), to)} {...props} />

/** Opens a finished game's details over the current page, which keeps its own filters. */
export function GameLink({ game, ...props }: Omit<LinkProps, 'to'> & { game: number }) {
  const [params] = useSearchParams()
  return <RouterLink to={withParams(params, { game })} state={{ opened: true }} preventScrollReset {...props} />
}
