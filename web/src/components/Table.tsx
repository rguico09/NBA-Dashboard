import { Fragment, useState, type CSSProperties, type MouseEvent, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { leaguePath, useLeague } from '../lib/league'

export interface Column<T> {
  key: string
  label: string
  help?: string
  left?: boolean
  className?: string
  cell: (row: T) => ReactNode
  /** CSS variables for a body cell. */
  style?: (row: T) => Record<`--${string}`, string>
  /** What to sort by. Columns without it cannot be sorted. */
  sort?: (row: T) => number | string | null
  /** Lower numbers are better, so the first click puts them on top. */
  lowFirst?: boolean
}

export interface Sorting {
  key: string
  descending: boolean
}

interface Props<T> {
  label: string
  columns: Column<T>[]
  rows: T[]
  rowKey: (row: T) => string | number
  rowClass?: (row: T) => string | undefined
  className?: string
  /** The column that `rows` already arrive sorted by, best first. */
  sortedBy?: string
  /** Set both when the page does the sorting: `rows` then arrive in order, and a click on a label only reports it. */
  sorting?: Sorting
  onSort?: (sorting: Sorting) => void
  /** Explain the labels in our own tooltips. Only for tables whose labels are not cut off by a scrolling box. */
  tips?: boolean
  /** Splits the rows into labelled groups while they are in their original order. */
  group?: (row: T) => { name: string; label?: string }
  /** The page a click anywhere on the row opens. The row still needs a real link inside it for keyboards. */
  rowLink?: (row: T) => string
  footer?: ReactNode
  /** Show only this many rows until asked for the rest. */
  limit?: number
}

function compare(a: number | string | null, b: number | string | null, descending: boolean) {
  if (a === null || b === null) return a === b ? 0 : a === null ? 1 : -1 // missing values always go last
  const order = typeof a === 'string' || typeof b === 'string' ? String(a).localeCompare(String(b)) : a - b
  return descending ? -order : order
}

/** Opens a row's page on a click anywhere in it that is not on something else to press. */
export function useRowLink() {
  const navigate = useNavigate()
  const league = useLeague()
  return (event: MouseEvent, to: string) => {
    const path = leaguePath(league, to)
    if ((event.target as Element).closest('a, button, label') || window.getSelection()?.toString()) return
    if (event.metaKey || event.ctrlKey) window.open(path, '_blank', 'noopener')
    else navigate(path)
  }
}

/** A table whose first column stays in view while the rest scrolls sideways. */
export function Table<T>({ label, columns, rows, rowKey, rowClass, className = '', sortedBy, sorting, onSort, tips, group, rowLink, footer, limit = Infinity }: Props<T>) {
  const [chosen, setChosen] = useState<Sorting | null>(null)
  const [all, setAll] = useState(false)
  const open = useRowLink()
  const original: Sorting | null = sortedBy ? { key: sortedBy, descending: false } : null
  // The chosen column can go away when the table shows something else.
  const sorted = sorting ?? (chosen && columns.some((c) => c.key === chosen.key) ? chosen : original)
  const grouped = group && sorted?.key === original?.key && !sorted?.descending
  const by = !sorting && sorted && columns.find((c) => c.key === sorted.key)?.sort
  const ordered = by ? [...rows].sort((a, b) => compare(by(a), by(b), sorted.descending)) : rows
  const shown = all ? ordered : ordered.slice(0, limit)

  function sortBy(column: Column<T>) {
    const first = rows.map((row) => column.sort!(row)).find((value) => value !== null)
    const startDescending = typeof first === 'number' && !column.lowFirst // best numbers first, names from A
    const next = { key: column.key, descending: sorted?.key === column.key ? !sorted.descending : startDescending }
    if (onSort) onSort(next)
    else setChosen(next)
  }

  const cellClass = (column: Column<T>) => [column.left && 'left', column.className].filter(Boolean).join(' ') || undefined

  return (
    <>
    <div className={`table-scroll ${className}`} tabIndex={0} role="region" aria-label={label}>
      <table>
        <thead>
          <tr>
            {columns.map((column) => {
              const active = sorted?.key === column.key
              const name = column.help && tips ? <>{column.label} <span className="tip">{column.help}</span></> : column.help ? <abbr title={column.help}>{column.label}</abbr> : column.label
              return (
                <th key={column.key} scope="col" className={cellClass(column)}
                  aria-sort={active ? (sorted.descending ? 'descending' : 'ascending') : undefined}>
                  {column.sort
                    ? <button onClick={() => sortBy(column)}>{name}<span aria-hidden>{active ? (sorted.descending ? ' ↓' : ' ↑') : ''}</span></button>
                    : name}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {shown.map((row, i) => {
            const now = grouped ? group(row) : undefined
            const starts = now && (i === 0 || group!(shown[i - 1]!).name !== now.name)
            const path = rowLink?.(row)
            return (
              <Fragment key={rowKey(row)}>
                {starts && (now.label
                  ? <tr className={`group ${now.name}`}><td colSpan={columns.length}><span>{now.label}</span></td></tr>
                  : <tr className="group" aria-hidden><td colSpan={columns.length} /></tr>)}
                <tr className={[rowClass?.(row), now?.name, path && 'linked'].filter(Boolean).join(' ') || undefined}
                  onClick={path ? (event) => open(event, path) : undefined}>
                  {columns.map((column) => <td key={column.key} className={cellClass(column)} style={column.style?.(row) as CSSProperties}>{column.cell(row)}</td>)}
                </tr>
              </Fragment>
            )
          })}
          {footer}
        </tbody>
      </table>
    </div>
    {shown.length < rows.length && <button className="button quiet show-all" onClick={() => setAll(true)}>Show all {rows.length}</button>}
    </>
  )
}
