"use client";
import { useState } from "react";
import { useTranslations } from "next-intl";

/** Hash/ID truncado na tela, valor completo no title e botão de copiar. */
export function CopyValue({ value, head = 16 }: { value: string; head?: number }) {
  const t = useTranslations("sim");
  const [done, setDone] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setDone(true);
      setTimeout(() => setDone(false), 1500);
    } catch {
      setDone(false);
    }
  }
  return (
    <span className="inline-flex items-center gap-1.5">
      <code title={value} className="text-[13px]">
        {value.length > head ? value.slice(0, head) + "…" : value}
      </code>
      <button
        type="button"
        onClick={() => void copy()}
        aria-label={t("copy")}
        className="rounded-md bg-tile px-1.5 py-0.5 text-xs text-mut hover:text-fg"
      >
        {done ? t("copied") : t("copy")}
      </button>
      <span role="status" className="sr-only">
        {done ? t("copied") : ""}
      </span>
    </span>
  );
}
