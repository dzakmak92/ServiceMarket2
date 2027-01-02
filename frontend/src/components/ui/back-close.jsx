import * as React from "react"
import useOverlay from "../../hooks/useOverlay"

/* The back button closes the window it stands in (hooks/useOverlay.js). It
   presses the library's own close button, so controlled and uncontrolled
   windows both work. Radix locks the page itself. */
export default function BackClose({ as: Close }) {
  const btn = React.useRef(null)
  useOverlay(true, () => btn.current?.click(), { lock: false })
  return <Close ref={btn} tabIndex={-1} aria-hidden="true" className="hidden" />
}
