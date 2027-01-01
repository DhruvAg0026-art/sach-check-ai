// React Bits component adaptations, pinned to 4c1952cc331503abf366deb89df63eaca81f74d3.
// SpotlightCard and ClickSpark retain the upstream pointer-relative spotlight and
// radial burst geometry. BlurText, Aurora, ShinyText and AnimatedContent use
// lightweight CSS rather than additional animation/WebGL runtime dependencies.
// Upstream David Haz, MIT + Commons Clause: ../licenses/react-bits.txt.
import { useRef, useState } from 'react'
import type { CSSProperties, MouseEvent, ReactNode } from 'react'

export function Aurora() {
  return (
    <div className="aurora" aria-hidden="true">
      <i />
      <i />
      <i />
    </div>
  )
}

export function BlurText({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  return <span className={'blur-text ' + className}>{children}</span>
}

export function SpotlightCard({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  const card = useRef<HTMLElement>(null)
  return (
    <section
      ref={card}
      className={'spotlight-card ' + className}
      onPointerMove={(event) => {
        if (
          event.pointerType === 'touch' ||
          !card.current ||
          card.current.closest('[data-motion="off"]') ||
          window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
        )
          return
        const box = card.current.getBoundingClientRect()
        card.current.style.setProperty('--spot-x', event.clientX - box.left + 'px')
        card.current.style.setProperty('--spot-y', event.clientY - box.top + 'px')
        card.current.style.setProperty('--spot-active', '1')
      }}
      onPointerLeave={() => card.current?.style.setProperty('--spot-active', '0')}
    >
      {children}
    </section>
  )
}

export function ClickSpark({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  const box = useRef<HTMLDivElement>(null)
  const sequence = useRef(0)
  const [burst, setBurst] = useState<{ id: number; x: number; y: number } | null>(null)
  function spark(event: MouseEvent<HTMLDivElement>) {
    // Only actual enabled control activations; never alter the submit handler.
    if (
      event.detail === 0 ||
      !(event.target instanceof Element) ||
      !event.target.closest('button:not(:disabled)') ||
      !box.current ||
      box.current.closest('[data-motion="off"]') ||
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    )
      return
    const rect = box.current.getBoundingClientRect()
    setBurst({ id: ++sequence.current, x: event.clientX - rect.left, y: event.clientY - rect.top })
  }
  return (
    <div ref={box} className={'click-spark ' + className} onClickCapture={spark}>
      {children}
      {burst && (
        <span
          key={burst.id}
          aria-hidden="true"
          className="spark-burst"
          style={{ left: burst.x, top: burst.y }}
          onAnimationEnd={() => setBurst((current) => (current?.id === burst.id ? null : current))}
        >
          {Array.from({ length: 6 }, (_, i) => (
            <i key={i} style={{ '--spark-angle': i * 60 + 'deg' } as CSSProperties} />
          ))}
        </span>
      )}
    </div>
  )
}

// Reveal the exact observed value, never count through invented intermediate values.
export function NumberReveal({ value }: { value: string | number }) {
  return (
    <span className="number-reveal" key={value}>
      {value}
    </span>
  )
}

export function AnimatedContent({ children }: { children: ReactNode }) {
  return <div className="page-content">{children}</div>
}
