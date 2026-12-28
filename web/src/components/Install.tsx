import { Download } from 'lucide-react'
import { useSyncExternalStore } from 'react'

interface InstallEvent extends Event { prompt: () => Promise<unknown> }

// Android and desktop Chrome offer their own install window, once, when the page loads.
let offer: InstallEvent | null = null
const listeners = new Set<() => void>()
function setOffer(next: InstallEvent | null) {
  offer = next
  listeners.forEach((listener) => listener())
}
window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault()
  setOffer(event as InstallEvent)
})
window.addEventListener('appinstalled', () => setOffer(null))

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

/** How to add the app to the home screen. Shows nothing once it is installed. */
export function Install() {
  const ready = useSyncExternalStore(subscribe, () => offer)
  if (window.matchMedia('(display-mode: standalone)').matches || 'standalone' in navigator && navigator.standalone) return null
  if (ready) {
    return (
      <button className="card install" onClick={() => { void ready.prompt(); setOffer(null) }}>
        <Download size={22} aria-hidden /><b>Install this app</b>
      </button>
    )
  }
  if (!/iPhone|iPad/.test(navigator.userAgent)) return null
  return (
    <div className="card install">
      <Download size={22} aria-hidden />
      <p><b>Add this to your Home Screen</b><br /><span className="muted">In Safari, tap Share, then Add to Home Screen. Choose your favourite teams after opening it from there.</span></p>
    </div>
  )
}
