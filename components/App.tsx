"use client";
import { useId, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { AssetTab } from "./AssetTab";
import { SimTab } from "./SimTab";
import { Link, usePathname } from "@/i18n/navigation";

export function App() {
  const t = useTranslations(), locale = useLocale(), pathname = usePathname();
  const [tab, setTab] = useState<"asset" | "sim">("asset"), uid = useId(), refs = useRef<Record<string, HTMLButtonElement | null>>({});
  const TABS = ["asset", "sim"] as const;
  const onKey = (e: React.KeyboardEvent) => {
    const i = TABS.indexOf(tab), n = e.key === "ArrowRight" ? (i + 1) % 2 : e.key === "ArrowLeft" ? (i + 1) % 2 : e.key === "Home" ? 0 : e.key === "End" ? 1 : -1;
    if (n < 0) return; e.preventDefault(); setTab(TABS[n]!); refs.current[TABS[n]!]?.focus();
  };
  const cls = (on: boolean) => `mr-1 rounded-lg px-4 py-2 text-sm ${on ? "bg-on text-fg" : "text-mut"}`;
  const tabProps = (k: (typeof TABS)[number]) => ({ role: "tab" as const, id: `${uid}-t-${k}`, "aria-selected": tab === k, "aria-controls": `${uid}-p-${k}`,
    tabIndex: tab === k ? 0 : -1, ref: (el: HTMLButtonElement | null) => { refs.current[k] = el; }, onClick: () => setTab(k) });
  return (
    <main className="mx-auto max-w-[920px] p-4">
      <nav className="mb-2 flex items-center justify-between">
        <div role="tablist" aria-label={t("tabs.label")} onKeyDown={onKey}><button type="button" className={cls(tab === "asset")} {...tabProps("asset")}>{t("tabs.asset")}</button>
          <button type="button" className={cls(tab === "sim")} {...tabProps("sim")}>{t("tabs.sim")}</button></div>
        <Link href={pathname} locale={locale === "pt" ? "en" : "pt"} className="px-4 py-2 text-sm text-mut" hrefLang={locale === "pt" ? "en" : "pt"}>{t("lang")}</Link>
      </nav>
      <p role="note" className="mb-3 rounded-lg bg-[#2a2412] px-3 py-2 text-[13px] text-[#e0b94a]">{t("banner")}</p>
      <div role="tabpanel" id={`${uid}-p-asset`} aria-labelledby={`${uid}-t-asset`} hidden={tab !== "asset"}><AssetTab /></div>
      <div role="tabpanel" id={`${uid}-p-sim`} aria-labelledby={`${uid}-t-sim`} hidden={tab !== "sim"}><SimTab /></div>
    </main>
  );
}
