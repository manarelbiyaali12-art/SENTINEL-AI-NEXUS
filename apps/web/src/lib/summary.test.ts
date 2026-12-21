import { describe, expect, it } from "vitest";
import type { Transaction } from "../types";
import { elapsed } from "./format";
import { summarize } from "./summary";

const tx = (amount: number, is_fraud: boolean, label: 0 | 1): Transaction => ({
  id: "TX", time: 0, amount, score: is_fraud ? 0.9 : 0.1, is_fraud, risk_level: "low", label,
});

describe("summarize", () => {
  it("compte alertes, fraudes détectées et exposition", () => {
    const result = summarize([tx(10, false, 0), tx(20, true, 1), tx(30, false, 1), tx(40, true, 0)]);
    expect(result).toEqual({ count: 4, alerts: 2, frauds: 2, detected: 1, volume: 100, exposure: 60, recall: 0.5 });
  });
  it("ne calcule pas de rappel sans fraude", () => {
    expect(summarize([]).recall).toBeNull();
  });
  it("formate le temps relatif du dataset", () => {
    expect(elapsed(3725)).toBe("T+1h02:05");
  });
});
