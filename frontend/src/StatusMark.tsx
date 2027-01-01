// CSS-only adaptation of React Bits StatusMark (David Haz).
// Upstream: https://github.com/DavidHDev/react-bits/blob/4c1952cc331503abf366deb89df63eaca81f74d3/src/ts-default/Micro/StatusMark/StatusMark.tsx
// License: see ../licenses/react-bits.txt. The adjacent text announces the actual state;
// the glyph is decorative and deliberately exposes no invented progress percentage.
type MarkState = 'recorded' | 'running' | 'paused'

export function StatusMark({ state }: { state: MarkState }) {
  return (
    <svg className="status-mark" data-state={state} viewBox="0 0 24 24" width={20} height={20} aria-hidden="true" focusable="false">
      <circle className="status-mark__track" cx="12" cy="12" r="9" />
      <circle className="status-mark__ring" cx="12" cy="12" r="9" pathLength="1" />
      {state === 'recorded' && <path className="status-mark__check" d="M7.5 12.25 10.5 15.25 16.75 8.75" />}
      {state === 'paused' && <path className="status-mark__check" d="M10 9v6m4-6v6" />}
    </svg>
  )
}
