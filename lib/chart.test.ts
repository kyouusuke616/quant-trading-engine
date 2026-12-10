import { describe, expect, it } from "vitest";
import { indexFromX, navSummary, stepIndex } from "./chart";
import type { NavRow } from "./types";

const row = (nav: string | null): NavRow => ({
  session: "s",
  status: "",
  cash_brl: null,
  positions_value_brl: null,
  nav_brl: nav,
  receivable_brl: null,
  missing_marks: [],
});

describe("indexFromX", () => {
  it("clampa e mapeia as pontas (linha)", () => {
    expect(indexFromX(-50, 464, 5, "round")).toBe(0);
    expect(indexFromX(9999, 464, 5, "round")).toBe(4);
    expect(indexFromX(4 + 200, 464, 5, "round")).toBe(2); // plot=400, meio
  });
  it("candles: floor por barra", () => {
    expect(indexFromX(4 + 99, 464, 4, "floor")).toBe(0);
    expect(indexFromX(4 + 100, 464, 4, "floor")).toBe(1);
  });
  it("entradas inválidas não geram NaN", () => {
    expect(indexFromX(NaN, 464, 5, "round")).toBe(0);
    expect(indexFromX(10, 464, 0, "floor")).toBe(0);
  });
});

describe("stepIndex", () => {
  it("setas, Home/End e teclas alheias", () => {
    expect(stepIndex(null, "ArrowRight", 5)).toBe(0);
    expect(stepIndex(null, "ArrowLeft", 5)).toBe(4);
    expect(stepIndex(2, "ArrowLeft", 5)).toBe(1);
    expect(stepIndex(0, "ArrowLeft", 5)).toBe(0);
    expect(stepIndex(4, "ArrowRight", 5)).toBe(4);
    expect(stepIndex(2, "Home", 5)).toBe(0);
    expect(stepIndex(2, "End", 5)).toBe(4);
    expect(stepIndex(2, "a", 5)).toBeNull();
    expect(stepIndex(null, "End", 0)).toBeNull();
  });
});

describe("navSummary", () => {
  it("retorno exato e NAV_INCOMPLETO ignorado, não zero", () => {
    const s = navSummary([row("100000"), row(null), row("110000")])!;
    expect(s.ret).toBeCloseTo(0.1, 12);
    expect(s.incomplete).toBe(1);
    expect(s.sessions).toBe(3);
  });
  it("sem NAV válido → null", () => {
    expect(navSummary([row(null)])).toBeNull();
    expect(navSummary([])).toBeNull();
  });
});
