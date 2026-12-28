import { X } from 'lucide-react'
import { useEffect, useRef, type ReactNode } from 'react'

interface Props {
  title: string
  open: boolean
  wide?: boolean
  onClose: () => void
  children: ReactNode
}

/** Slides up from the bottom on phones and is a centred dialog on larger screens. */
export function Sheet({ title, open, wide, onClose, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (open) ref.current?.showModal()
    else ref.current?.close()
  }, [open])
  return (
    <dialog ref={ref} className={wide ? 'sheet wide' : 'sheet'} aria-label={title} onClose={() => open && onClose()}
      onClick={(event) => event.target === ref.current && onClose()}>
      <div className="sheet-body">
        <div className="sheet-head">
          <h2>{title}</h2>
          <button className="icon-button" aria-label="Close" onClick={onClose}><X size={22} aria-hidden /></button>
        </div>
        {open && children}
      </div>
    </dialog>
  )
}
