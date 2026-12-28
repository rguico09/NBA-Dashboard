import { useCallback } from 'react'
import { useSearchParams } from 'react-router'

type Changes = Record<string, string | number | null | undefined>

/** The search part of a link that changes some values and keeps the rest. Empty values are removed. */
export function withParams(params: URLSearchParams, changes: Changes): string {
  const next = new URLSearchParams(params)
  for (const [key, value] of Object.entries(changes)) {
    if (value == null || value === '') next.delete(key)
    else next.set(key, String(value))
  }
  return `?${next}`
}

/** Reads the URL's values and updates some of them. `replace` leaves no extra step for the back button. */
export function useParamState() {
  const [params, setParams] = useSearchParams()
  const change = useCallback((changes: Changes, replace = false) => {
    // The live address, because React's copy is out of date until the page redraws after the last change.
    setParams(withParams(new URLSearchParams(window.location.search), changes), { replace, preventScrollReset: true })
  }, [setParams])
  return [params, change] as const
}
