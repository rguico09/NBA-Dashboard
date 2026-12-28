import { Link } from 'react-router'

/** Stands in for pages that are not built yet. */
export function ComingSoon() {
  return (
    <section className="empty-page">
      <h1>Not built yet</h1>
      <p className="muted">This page comes after the Home design is agreed.</p>
      <Link className="text-link" to="/">Back to Home</Link>
    </section>
  )
}
