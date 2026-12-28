/** The first rows of a ranking, and how many of the next ones are tied with the last.
 *  With `ties` those are shown too. Everyone who shares first place always is. */
export function rowsShown<T extends { rank: number }>(rows: T[], limit: number, ties = false): { shown: T[]; tied: number } {
  const count = Math.max(limit, rows.filter((row) => row.rank === 1).length)
  const last = rows[Math.min(count, rows.length) - 1]?.rank
  const tied = rows.slice(count).filter((row) => row.rank === last).length
  return ties ? { shown: rows.slice(0, count + tied), tied: 0 } : { shown: rows.slice(0, count), tied }
}
