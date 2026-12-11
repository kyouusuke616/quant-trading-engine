import { describe, expect, it } from "vitest";
import { annualize, annualizedVol, maxDrawdown, yearsBetween } from "./returns";

describe("annualize", () => {
  it("calcula (1+r)^(1/anos)-1 com valores manuais", () => {
    expect(annualize(0.21, 2)).toBeCloseTo(0.1, 12); // 1,21^0,5 = 1,1
    expect(annualize(0.331, 3)).toBeCloseTo(0.1, 12); // 1,331^(1/3) = 1,1
    expect(annualize(0, 5)).toBe(0);
  });
  it("rejeita entradas inválidas", () => {
    expect(annualize(null, 2)).toBeNull();
    expect(annualize(0.1, null)).toBeNull();
    expect(annualize(0.1, 0)).toBeNull();
    expect(annualize(-1, 2)).toBeNull();
    expect(annualize(Number.NaN, 2)).toBeNull();
    expect(annualize(0.1, Number.POSITIVE_INFINITY)).toBeNull();
  });
});

describe("yearsBetween", () => {
  it("usa dias corridos / 365,25", () => {
    expect(yearsBetween("2023-01-01", "2024-01-01")).toBeCloseTo(365 / 365.25, 12);
    expect(yearsBetween("2024-01-01", "2024-01-01")).toBeNull();
    expect(yearsBetween("x", "2024-01-01")).toBeNull();
  });
});

describe("maxDrawdown", () => {
  it("pior queda pico→vale", () => {
    expect(maxDrawdown([100, 120, 90, 110, 80])).toBeCloseTo(-1 / 3, 12); // 80/120-1
    expect(maxDrawdown([1, 2, 3])).toBe(0);
  });
  it("rejeita série curta ou inválida", () => {
    expect(maxDrawdown([100])).toBeNull();
    expect(maxDrawdown([100, Number.NaN])).toBeNull();
    expect(maxDrawdown([100, 0])).toBeNull();
  });
});

describe("annualizedVol", () => {
  it("retornos +10% e -10%: sd amostral √0,02 × √252", () => {
    expect(annualizedVol([100, 110, 99])).toBeCloseTo(Math.sqrt(0.02 * 252), 12);
  });
  it("rejeita séries insuficientes ou inválidas", () => {
    expect(annualizedVol([100, 110])).toBeNull();
    expect(annualizedVol([100, 110, Number.POSITIVE_INFINITY])).toBeNull();
  });
});
