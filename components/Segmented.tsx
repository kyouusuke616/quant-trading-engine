"use client";

/** Controle segmentado (grupo de botões com aria-pressed). */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: readonly { id: T; text: string }[];
  value: T;
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex flex-wrap gap-0.5 rounded-lg bg-tile p-0.5">
      {options.map((o) => (
        <button
          key={o.id}
          type="button"
          aria-pressed={o.id === value}
          onClick={() => onChange(o.id)}
          className={`rounded-md px-2.5 py-1 text-sm ${o.id === value ? "bg-on text-fg shadow-sm" : "text-mut hover:text-fg"}`}
        >
          {o.text}
        </button>
      ))}
    </div>
  );
}
