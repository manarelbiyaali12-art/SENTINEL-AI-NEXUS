export type RiskLevel = "low" | "medium" | "high" | "critical";
export type AlertStatus = "new" | "assigned" | "under_review" | "escalated" | "resolved";
export type Resolution = "confirmed_fraud" | "false_positive";
export type Role = "viewer" | "fraud_analyst" | "senior_analyst" | "risk_manager" | "auditor" | "administrator" | "security_officer" | "ml_engineer" | "student" | "demo_guest";
export type Features = Record<string, number>;

export interface Transaction {
  id: string; time: number; amount: number; score: number;
  is_fraud: boolean; risk_level: RiskLevel; label: 0 | 1;
}
export interface TransactionDetail extends Transaction { features: Features; }
export interface LiveTransaction extends Transaction {
  index: number; latency_ms: number; model_version: string; alert_id?: number;
}
export interface Scenario extends Transaction { key: string; title: string; }
export interface Prediction {
  score: number; threshold: number; is_fraud: boolean; risk_level: RiskLevel;
  model_version: string; latency_ms: number;
}
export interface Contribution { feature: string; value: number; contribution: number; }
export interface Explanation { base_value: number; contributions: Contribution[]; others: number; score: number; }
export interface ShapSummary {
  base_value: number; sample_size: number;
  features: { feature: string; mean_abs: number; points: { shap: number; rank: number }[] }[];
}
export interface TreeNode {
  id: number; depth: number; leaf: boolean; on_path: boolean; samples: number; fraud_ratio: number;
  weighted_samples: number; gini: number; children: TreeNode[]; truncated: boolean;
  feature?: string; threshold?: number; value?: number;
}
export interface TreeData {
  index: number; n_trees: number; depth: number; node_count: number; tree_score: number; root: TreeNode;
}
export interface Votes { trees: number[]; mean: number; }
export interface Confusion { tp: number; fp: number; tn: number; fn: number; }
export interface ThresholdMetrics extends Confusion {
  threshold: number; precision: number; recall: number; f1: number; accuracy: number;
  specificity: number; fpr: number; alerts: number;
}
export interface CostMetrics extends ThresholdMetrics { cost: number; }
export interface ThresholdAnalysis {
  current: CostMetrics; official: CostMetrics; recommended: CostMetrics;
  missed_amount: number; curve: CostMetrics[];
  histogram: { score: number; legit: number; fraud: number }[];
}
export interface SplitMetrics extends ThresholdMetrics { average_precision: number; roc_auc: number; brier: number; }
export interface Point { x: number; y: number; }
export interface ModelResult {
  threshold: number; train_seconds: number; latency_ms: number; train_average_precision: number;
  validation: SplitMetrics; test: SplitMetrics; test_ap_interval: [number, number]; curves: { roc: Point[]; pr: Point[] };
  calibration: { mean_score: number; fraud_rate: number; count: number }[];
}
export interface Report {
  generated_at: string; model_version: string; official_threshold: number;
  best_params: Record<string, string | number | null>;
  dataset: {
    name: string; license: string; raw_rows: number; raw_frauds: number; duplicates_removed: number;
    rows: number; frauds: number; missing_values: number;
    splits: Record<"train" | "validation" | "test", { rows: number; frauds: number }>;
    amount_histogram: { bin: string; legit: number; fraud: number }[];
  };
  models: Record<string, ModelResult>;
  /** Écart d'AP « Random Forest − modèle » sur le test, bootstrap apparié (IC 95 %). */
  comparisons: Record<string, { difference: number; low: number; high: number }>;
  importance: { feature: string; gini: number; permutation: number }[];
  score_distribution: { score: number; legit: number; fraud: number }[];
}
export interface Alert {
  id: number; transaction_id: string; amount: number; score: number; risk_level: RiskLevel;
  status: AlertStatus; assignee: string; resolution: "" | Resolution; reason: string; created_at: string;
  events: { kind: string; text: string; actor: string; created_at: string }[];
}
