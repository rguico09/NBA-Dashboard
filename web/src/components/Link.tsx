import { Link as RouterLink, NavLink as RouterNavLink, type LinkProps, type NavLinkProps } from 'react-router'
import { leaguePath, useLeague } from '../lib/league'

// Pages write addresses without a league, such as "/teams/2". These keep the visitor in the league they are in.
export const Link = ({ to, ...props }: LinkProps & { to: string }) => <RouterLink to={leaguePath(useLeague(), to)} {...props} />
export const NavLink = ({ to, ...props }: NavLinkProps & { to: string }) => <RouterNavLink to={leaguePath(useLeague(), to)} {...props} />
