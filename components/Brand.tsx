/** Wordmark e símbolo QANTIR em SVG vetorial (sem dependência de fonte). Cor do traço = currentColor. */
const stroke = { fill: "none", strokeWidth: 2, strokeLinejoin: "miter", strokeLinecap: "butt" } as const;

export function Symbol({ className }: { className?: string }) {
  return (
    <svg viewBox="-2 -2 28 28" aria-hidden="true" className={className} {...stroke}>
      <circle cx="12" cy="11" r="10" stroke="currentColor" />
      <path d="M15.5 14.5L23 23" stroke="var(--q-accent)" />
    </svg>
  );
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <svg viewBox="-2 -2 182 28" role="img" aria-label="QANTIR" className={className} {...stroke}>
      <g stroke="currentColor">
        <circle cx="12" cy="11" r="10" />
        <path d="M38 21L49 1L60 21M43 14H55" />
        <path d="M74 21V1L94 21V1" />
        <path d="M106 1H128M117 1V21" />
        <path d="M142 1V21" />
        <path d="M156 21V1H168A5.5 5.5 0 0 1 168 12H156M167 12L176 21" />
      </g>
      <path d="M15.5 14.5L23 23" stroke="var(--q-accent)" />
    </svg>
  );
}
