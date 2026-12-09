"use strict";
function applyLang() {
  document.documentElement.lang = LANG === "en" ? "en" : "pt-BR";
  $("tab-asset").textContent = t("tab_asset"); $("tab-sim").textContent = t("tab_sim");
  $("lang").textContent = t("lang"); $("banner").textContent = t("banner"); $("h-sim").textContent = t("sim_title");
  labels(); render(); if (meta) buildForm(); if (sim) renderSim();
}
function tab(which) {
  $("v-asset").hidden = which !== "asset"; $("v-sim").hidden = which !== "sim";
  $("tab-asset").className = which === "asset" ? "on" : ""; $("tab-sim").className = which === "sim" ? "on" : "";
  if (which === "sim") initSim();
}
$("tab-asset").onclick = () => tab("asset"); $("tab-sim").onclick = () => tab("sim");
$("lang").onclick = () => { LANG = LANG === "en" ? "pt" : "en"; localStorage.setItem("lang", LANG); applyLang(); };
applyLang(); showRecent();
if (location.hash.length > 1) load(location.hash.slice(1));
