// UI-side shapes for endpoints whose OpenAPI response is a free-form object.

export interface RiskReport { score: number; flags: string[]; explanation: string }
export interface FitReport {
  score: number;
  matched_skills: string[];
  missing_skills: string[];
  evidence_ids: string[];
  requirement_evidence: Record<string, string[]>;
}
export interface PriceQuote {
  recommended_price: number;
  budget_min: number | null;
  budget_max: number | null;
  connects_cost: number;
  connects_worth_it: boolean;
  rationale: string;
}
export interface Evidence {
  evidence_id?: string;
  id?: string;
  title: string;
  summary?: string;
  description?: string;
  skills?: string[];
  type?: string;
  outcome?: string;
  source?: string;
}
export interface Job {
  job_id: string;
  client_id?: string;
  title: string;
  description?: string;
  required_skills?: string[];
  budget?: { min?: number; max?: number; currency?: string };
  duration_days?: number;
  connects_cost?: number;
  screening_questions?: string[];
}
export type Decision = "bid" | "watch" | "skip";

export interface InboxJob {
  job_id: string;
  title: string;
  budget?: { min?: number; max?: number };
  connects_cost: number;
  required_skills: string[];
  category: string;
  risk: RiskReport;
  fit_score: number;
  decision: Decision;
  price: number;
  auto_skipped: boolean;
  run: { thread_id: string; status: string } | null;
}

export interface RunRow {
  thread_id: string;
  kind: "bid" | "conversation";
  job_id: string | null;
  title: string | null;
  status: string;
  created_at: number;
  updated_at: number;
  summary: Record<string, unknown>;
}

export interface JobDetail {
  job: Job;
  job_spec: { category: string; screening_questions: string[]; required_skills: string[] };
  risk_report: RiskReport;
  fit_report: FitReport;
  price_quote: PriceQuote;
  decision: Decision;
  decision_reasons: string[];
  client_history: Record<string, unknown>;
  evidence: Evidence[];
  evidence_index: Record<string, Evidence>;
  runs: RunRow[];
}

export interface ClaimCheck {
  claim: string;
  status: "supported" | "partly_supported" | "unsupported" | "not_verifiable";
  evidence_ids: string[];
  evidence?: Evidence[];
}
export interface ComplianceVerdict {
  policy_clear: boolean;
  reason: string;
  flags: string[];
  blocking_flags?: string[];
  warnings?: string[];
  violations?: string[];
}
export interface Critique { status: string; notes: string[]; word_count: number; unsupported_claims: number; revisions_used: number }
export interface ProposalDraft { job_id: string; cover_letter: string; screening_answers: string[]; evidence_ids: string[]; generated_by?: string }
export interface DryRun {
  dry_run?: boolean;
  error?: string;
  would_send?: { cover_letter: string; bid_amount: number; screening_answers: string[] };
  connects_cost?: number;
  connects_balance_before?: number;
  connects_balance_after?: number;
}
export interface Interrupt {
  kind: "proposal_approval" | "message_approval" | "marketplace_unavailable";
  draft?: ProposalDraft;
  claims?: ClaimCheck[];
  risk_report?: RiskReport;
  price_quote?: PriceQuote;
  compliance_verdict?: ComplianceVerdict;
  dry_run_preview?: DryRun;
  can_approve?: boolean;
  message?: string;
  intent?: string;
  draft_response?: string;
  interview_slots?: { day: string; slots: string[] }[];
}
export interface ApprovalEntry { action: string; reason?: string | null; ts: number; diff?: string[]; promoted_style_rules?: { key: string; description: string }[] }

export interface BidValues {
  job?: Job;
  job_spec?: { category: string };
  risk_report?: RiskReport;
  fit_report?: FitReport;
  decision?: Decision;
  decision_reasons?: string[];
  price_quote?: PriceQuote;
  proposal_draft?: ProposalDraft;
  claim_verification?: ClaimCheck[];
  claims_removed?: string[];
  unsupported_before?: number;
  unsupported_after?: number;
  critique?: Critique;
  critique_history?: Critique[];
  compliance_verdict?: ComplianceVerdict;
  revision_count?: number;
  approval_status?: string;
  approval_history?: ApprovalEntry[];
  submission?: { status: string; connects_spent: number; replayed: boolean };
  steps?: number;
  tokens_used?: number;
  evidence?: Evidence[];
  // conversation
  message?: string;
  intent?: string;
  draft_response?: string;
  interview_slots?: { day: string; slots: string[] }[];
}

export interface Snapshot {
  thread_id: string;
  kind: "bid" | "conversation";
  status: string;
  title?: string;
  job_id?: string;
  values: BidValues;
  next: string[];
  interrupt: Interrupt | null;
}

export interface TraceRow {
  id: number;
  ts: number;
  node: string;
  event: string;
  data: Record<string, unknown> | null;
  duration_ms: number | null;
  tokens: number;
  cost_usd: number;
}
