"use client";
import { useEffect, useId, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { AssetTab } from "./AssetTab";
import { SimTab } from "./SimTab";
import { Wordmark } from "./Brand";
import { Link, usePathname } from "@/i18n/navigation";
import { parseTab, setQueryParam, type Tab } from "@/lib/urlstate";

export function App() {
  const t = useTranslations(),
    locale = useLocale(),
    pathname = usePathname();
  const [tab, setTab] = useState<Tab>("asset"),
    uid = useId(),
    refs = useRef<Record<string, HTMLButtonElement | null>>({});
  const TABS = ["asset", "sim"] as const,
    [simSeen, setSimSeen] = useState(false);
  useEffect(() => setTab(parseTab(new URLSearchParams(location.search).get("tab"))), []);
  useEffect(() => {
    if (tab === "sim") setSimSeen(true);
  }, [tab]);
  const pick = (k: Tab) => {
    setTab(k);
    setQueryParam("tab", k, "asset");
  };
  const onKey = (e: React.KeyboardEvent) => {
    const i = TABS.indexOf(tab),
      n =
        e.key === "ArrowRight"
          ? (i + 1) % 2
          : e.key === "ArrowLeft"
            ? (i + 1) % 2
            : e.key === "Home"
              ? 0
              : e.key === "End"
                ? 1
                : -1;
    if (n < 0) return;
    e.preventDefault();
    pick(TABS[n]!);
    refs.current[TABS[n]!]?.focus();
  };
  const cls = (on: boolean) => `mr-1 rounded-lg px-4 py-2 text-sm ${on ? "bg-on text-fg" : "text-mut"}`;
  const tabProps = (k: (typeof TABS)[number]) => ({
    role: "tab" as const,
    id: `${uid}-t-${k}`,
    "aria-selected": tab === k,
    "aria-controls": `${uid}-p-${k}`,
    tabIndex: tab === k ? 0 : -1,
    ref: (el: HTMLButtonElement | null) => {
      refs.current[k] = el;
    },
    onClick: () => pick(k),
  });
  return (
    <main className="mx-auto max-w-[920px] p-4">
      <header className="mb-4 flex items-center border-b border-line pb-4">
        <Wordmark className="h-5 text-fg" />
      </header>
      <nav className="mb-2 flex items-center justify-between">
        <div role="tablist" aria-label={t("tabs.label")} onKeyDown={onKey}>
          <button type="button" className={cls(tab === "asset")} {...tabProps("asset")}>
            {t("tabs.asset")}
          </button>
          <button type="button" className={cls(tab === "sim")} {...tabProps("sim")}>
            {t("tabs.sim")}
          </button>
        </div>
        <div role="group" aria-label={t("langLabel")} className="flex items-center gap-1 px-2 text-sm text-mut">
          {(["pt", "en"] as const).map((l, i) => (
            <span key={l} className="flex items-center gap-1">
              {i > 0 && <span aria-hidden="true">|</span>}
              {l === locale ? (
                <b aria-current="true" className="text-fg">
                  {l.toUpperCase()}
                </b>
              ) : (
                <Link
                  href={pathname}
                  locale={l}
                  hrefLang={l}
                  className="underline-offset-2 hover:text-fg hover:underline"
                >
                  {l.toUpperCase()}
                </Link>
              )}
            </span>
          ))}
        </div>
      </nav>
      <div role="tabpanel" id={`${uid}-p-asset`} aria-labelledby={`${uid}-t-asset`} hidden={tab !== "asset"}>
        <AssetTab />
      </div>
      <div role="tabpanel" id={`${uid}-p-sim`} aria-labelledby={`${uid}-t-sim`} hidden={tab !== "sim"}>
        <SimTab active={simSeen} />
      </div>
    </main>
  );
}
