import { Link } from '../components/Link'
import { Title } from '../components/Page'

export function NotFound() {
  return (
    <div className="empty-page">
      <Title>Page not found</Title>
      <p className="muted">There is nothing at this address.</p>
      <Link className="text-link" to="/">Go to Home</Link>
    </div>
  )
}
