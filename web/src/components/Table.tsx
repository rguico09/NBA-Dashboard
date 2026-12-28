import { useState, type ReactNode } from 'react'

export interface Column<T> {
  key: string
  label: string
  help?: string
  left?: boolean
  cell: (row: T) => ReactNode
  /** What to sort by. Columns without it cannot be sorted. */
  sort?: (row: T) => number | string | null
}

interface Props<T> {
  label: string
  columns: Column<T>[]
  rows: T[]
  rowKey: (row: T) => string | number
  rowClass?: (row: T) => string | undefined
  footer?: ReactNode
  /** Show only this many rows until asked for the rest. */
  limit?: number
}

function compare(a: number | string | null, b: number | string | null, descending: boolean) {
  if (a === null || b === null) return a === b ? 0 : a === null ? 1 : -1 // missing values always go last
  const order = typeof a === 'string' || typeof b === 'string' ? String(a).localeCompare(String(b)) : a - b
  return descending ? -order : order
}

/** A table whose first column stays in view while the rest scrolls sideways. */
export function Table<T>({ label, columns, rows, rowKey, rowClass, footer, limit = Infinity }: Props<T>) {
  const [sorted, setSorted] = useState<{ key: string; descending: boolean } | null>(null)
  const [all, setAll] = useState(false)
  const by = sorted && columns.find((c) => c.key === sorted.key)?.sort
  const ordered = by ? [...rows].sort((a, b) => compare(by(a), by(b), sorted.descending)) : rows
  const shown = all ? ordered : ordered.slice(0, limit)

  function sortBy(column: Column<T>) {
    const first = rows.map((row) => column.sort!(row)).find((value) => value !== null)
    const startDescending = typeof first === 'number' // best numbers first, names from A
    setSorted((now) => ({ key: column.key, descending: now?.key === column.key ? !now.descending : startDescending }))
  }

  return (
    <>
    <div className="table-scroll" tabIndex={0} role="region" aria-label={label}>
      <table>
        <thead>
          <tr>
            {columns.map((column) => {
              const active = sorted?.key === column.key
              const name = column.help ? <abbr title={column.help}>{column.label}</abbr> : column.label
              return (
                <th key={column.key} scope="col" className={column.left ? 'left' : undefined}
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
          {shown.map((row) => (
            <tr key={rowKey(row)} className={rowClass?.(row)}>
              {columns.map((column) => <td key={column.key} className={column.left ? 'left' : undefined}>{column.cell(row)}</td>)}
            </tr>
          ))}
          {footer}
        </tbody>
      </table>
    </div>
    {shown.length < rows.length && <button className="button quiet show-all" onClick={() => setAll(true)}>Show all {rows.length}</button>}
    </>
  )
}
