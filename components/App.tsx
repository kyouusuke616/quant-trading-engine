"use client";
import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { AssetTab } from "./AssetTab";
import { SimTab } from "./SimTab";
import { Link, usePathname } from "@/i18n/navigation";

export function App() {
  const t = useTranslations(), locale = useLocale(), pathname = usePathname();
  const [tab, setTab] = useState<"asset" | "sim">("asset");
  const cls = (on: boolean) => `mr-1 rounded-lg px-4 py-2 text-sm ${on ? "bg-on text-fg" : "text-mut"}`;
  return (
    <main className="mx-auto max-w-[920px] p-4">
      <nav className="mb-2 flex items-center justify-between">
        <div><button type="button" className={cls(tab === "asset")} onClick={() => setTab("asset")}>{t("tabs.asset")}</button>
          <button type="button" className={cls(tab === "sim")} onClick={() => setTab("sim")}>{t("tabs.sim")}</button></div>
        <Link href={pathname} locale={locale === "pt" ? "en" : "pt"} className="px-4 py-2 text-sm text-mut" hrefLang={locale === "pt" ? "en" : "pt"}>{t("lang")}</Link>
      </nav>
      <p className="mb-3 rounded-lg bg-[#2a2412] px-3 py-2 text-[13px] text-[#e0b94a]">{t("banner")}</p>
      <div hidden={tab !== "asset"}><AssetTab /></div>
      <div hidden={tab !== "sim"}><SimTab /></div>
    </main>
  );
}
