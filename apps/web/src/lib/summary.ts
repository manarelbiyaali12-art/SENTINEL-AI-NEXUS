import type { Transaction } from "../types";

export interface SequenceSummary {
  count: number; alerts: number; frauds: number; detected: number;
  volume: number; exposure: number; recall: number | null;
}

/** Tous les compteurs du tableau de bord et du replay viennent de cette fonction. */
export function summarize(list: Transaction[]): SequenceSummary {
  let alerts = 0, frauds = 0, detected = 0, volume = 0, exposure = 0;
  for (const tx of list) {
    volume += tx.amount;
    if (tx.is_fraud) { alerts += 1; exposure += tx.amount; }
    if (tx.label === 1) { frauds += 1; if (tx.is_fraud) detected += 1; }
  }
  return { count: list.length, alerts, frauds, detected, volume, exposure, recall: frauds ? detected / frauds : null };
}
