import { describe, expect, it } from "vitest";
import { parseRange, parseRecent, parseTab } from "./urlstate";
import { checkField } from "./validate";
import { axisTicks } from "./chart";

describe("urlstate", () => {
  it("parseTab/parseRange caem no padrão com valor desconhecido", () => {
    expect(parseTab("sim")).toBe("sim");
    expect(parseTab("x")).toBe("asset");
    expect(parseTab(null)).toBe("asset");
    expect(parseRange("5Y")).toBe("5Y");
    expect(parseRange("10Y")).toBe("1Y");
    expect(parseRange(undefined)).toBe("1Y");
  });
  it("parseRecent tolera JSON inválido, tipo errado e itens suspeitos", () => {
    expect(parseRecent(null)).toEqual([]);
    expect(parseRecent("{nope")).toEqual([]);
    expect(parseRecent('{"a":1}')).toEqual([]);
    expect(parseRecent('["PETR4",1,"<b>",null,"VALE3"]')).toEqual(["PETR4", "VALE3"]);
    expect(parseRecent(JSON.stringify(["A1", "B2", "C3", "D4", "E5", "F6", "G7"]))).toHaveLength(6);
  });
});

describe("checkField", () => {
  const lim: [string, string] = ["0", "100"];
  it("vazio, texto, não finito e fora da faixa", () => {
    expect(checkField("", lim)).toBe("empty");
    expect(checkField("  ", lim)).toBe("empty");
    expect(checkField("abc", lim)).toBe("nan");
    expect(checkField("1e999", lim)).toBe("nan");
    expect(checkField("-0.01", lim)).toBe("range");
    expect(checkField("100.01", lim)).toBe("range");
  });
  it("aceita as bordas e valores válidos", () => {
    expect(checkField("0", lim)).toBeNull();
    expect(checkField("100", lim)).toBeNull();
    expect(checkField("12.5", lim)).toBeNull();
    expect(checkField("5", undefined)).toBeNull();
  });
});

describe("axisTicks", () => {
  it("inclui as pontas, sem duplicatas", () => {
    expect(axisTicks(0, 5)).toEqual([]);
    expect(axisTicks(1, 5)).toEqual([0]);
    expect(axisTicks(3, 5)).toEqual([0, 1, 2]);
    expect(axisTicks(101, 5)).toEqual([0, 25, 50, 75, 100]);
  });
});
