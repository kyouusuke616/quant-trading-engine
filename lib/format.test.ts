import { describe, expect, it } from "vitest";
import { dateFmt } from "./format";

describe("dateFmt", () => {
  it("formata por idioma e preserva entrada inválida", () => {
    expect(dateFmt("pt", "2026-12-10")).toBe("10/12/2026");
    expect(dateFmt("en", "2026-12-10")).toBe("12/10/2026");
    expect(dateFmt("pt", "x")).toBe("x");
  });
});
