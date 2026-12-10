import type { ReactNode } from "react";
export const Card = ({ title, children }: { title?: string; children: ReactNode }) => (
  <section className="my-3 rounded-xl bg-card p-4">
    {title && <h2 className="mb-2.5 text-[15px] font-medium">{title}</h2>}
    {children}
  </section>
);
export const KV = ({ rows }: { rows: [string, ReactNode, string?][] }) => (
  <div className="grid grid-cols-[repeat(auto-fill,minmax(200px,1fr))] gap-x-6">
    {rows.map(([k, v, c]) => (
      <div key={k} className="flex justify-between gap-3 border-b border-line py-1.5">
        <span className="text-mut">{k}</span>
        <b className={`num font-medium ${c ?? ""}`}>{v}</b>
      </div>
    ))}
  </div>
);
