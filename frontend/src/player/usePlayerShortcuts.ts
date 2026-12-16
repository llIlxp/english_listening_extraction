import { useEffect } from 'react'

type Actions = {
  ready: boolean
  togglePlayback: () => Promise<void>
  skip: (seconds: number) => void
}

export function usePlayerShortcuts({ ready, togglePlayback, skip }: Actions, extra?: (key: string) => void) {
  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (!ready || event.defaultPrevented || event.isComposing || event.keyCode === 229
        || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return

      // Preserve typing and native control behavior, including Space on buttons
      // and arrow keys on the timeline / speed selector.
      const target = event.target
      if (target instanceof HTMLElement && (target.isContentEditable || target.closest(
        'input, textarea, select, button, a[href], [role="textbox"], [role="combobox"], [role="slider"], [role="button"], [role="dialog"], dialog',
      ))) return

      if (event.code === 'Space' || event.key === ' ') {
        event.preventDefault()
        if (!event.repeat) void togglePlayback()
      } else if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        event.preventDefault()
        skip(event.key === 'ArrowLeft' ? -5 : 5)
      } else if (extra && ['ArrowUp', 'ArrowDown', 'r', 'h', '[', ']'].includes(event.key)) {
        event.preventDefault()
        if (!event.repeat) extra(event.key)
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [ready, togglePlayback, skip, extra])
}
