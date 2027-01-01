import { ElectionConfig } from '../stores/useElectionStore';
import { apiPost } from '../api/client';
import type { LotDraw } from '../lib/lotDraws';

export interface MethodResult {
  winner: string | null;
  winner_with_blank?: string | null;
  blank_triggered?: boolean;
  bayesian_regret: number | null;
  majority_satisfaction: number | null;
  condorcet_consistent: boolean | null;
  /** The draws by lot behind this winner; null or absent when there was none. */
  lot_draws?: LotDraw[] | null;
}

export interface ElectionResult {
  config: ElectionConfig;
  voters_snapshot: { id: number; x: number; y: number; blank_threshold_final: number }[];
  candidates: { name: string; x: number; y: number; party: string }[];
  methods: Record<string, MethodResult>;
  condorcet_winner: string | null;
  blank_rate: number;
  campaign_trajectory: Record<string, unknown> | null;
  inter_method_agreement: number;
  condorcet_exists: boolean;
}

/**
 * The /simulate request schema is `extra="forbid"`, so we must send ONLY the
 * simulation-input fields. Scenarios attach UI-only metadata (`description`,
 * `phenomenon`) to the config, and candidates may carry a 3rd ideological axis
 * (`z`, playground dims=3) that the 2-D `CandidateSpec` rejects — strip both to
 * the contract shape here.
 */
export function toSimulatePayload(config: ElectionConfig) {
  const { candidates, num_voters, ideology, seed, blank_vote, information_model, campaign } =
    config;
  return {
    candidates: candidates.map(({ name, x, y }) => ({ name, x, y })),
    num_voters,
    ideology,
    seed,
    blank_vote,
    information_model,
    campaign,
  };
}

export async function simulateElection(config: ElectionConfig): Promise<ElectionResult> {
  return apiPost<ElectionResult>('/api/v2/election/simulate', toSimulatePayload(config));
}

// ── Divergence types ──────────────────────────────────────────────────────────

export interface DivergenceMethodResult {
  winner: string | null;
  winner_after_rule?: string | null;
  blank_triggered?: boolean;
  lot_draws?: LotDraw[] | null;
}

export interface DivergenceRunResult {
  methods: Record<string, DivergenceMethodResult>;
  inter_method_agreement: number;
  condorcet_winner: string | null;
  blank_rate?: number;
}

export interface DivergenceResult {
  without_blank: DivergenceRunResult;
  with_blank: DivergenceRunResult;
  delta_agreement: number;
  methods_changed: string[];
  pct_methods_changed: number;
  blank_rule: string;
}

export interface DivergenceParams {
  candidates: { name: string; x: number; y: number }[];
  num_voters: number;
  ideology: string;
  seed: number;
  blank_vote: {
    rule: string;
    contagion: { enabled: boolean; beta: number; gamma: number; network: string };
  };
}

export async function fetchDivergence(params: DivergenceParams): Promise<DivergenceResult> {
  return apiPost<DivergenceResult>('/api/v2/election/divergence', params);
}

// ── Campaign sensitivity types ────────────────────────────────────────────────

export interface CampaignSnapshotMethod {
  winner: string | null;
  vote_share: number;
  winner_after_rule?: string | null;
  blank_triggered?: boolean | null;
  lot_draws?: LotDraw[] | null;
}

export interface CampaignSnapshot {
  day: number;
  methods: Record<string, CampaignSnapshotMethod>;
  inter_method_agreement: number;
}

export interface MethodStability {
  winner_changes: number;
  final_winner: string | null;
  stability_score: number;
}

export interface CampaignSensitivityResult {
  snapshots: CampaignSnapshot[];
  method_stability: Record<string, MethodStability>;
  most_stable_method: string | null;
  least_stable_method: string | null;
}

export interface CampaignSensitivityParams {
  candidates: { name: string; x: number; y: number }[];
  num_voters: number;
  ideology: string;
  seed: number;
  campaign: { num_days: number; polling_effect: number };
  blank_vote: {
    enabled: boolean;
    rule: string;
    contagion: { enabled: boolean; beta: number; gamma: number; network: string };
  };
  snapshot_days: (number | 'final')[];
}

// ── Combined effects types ────────────────────────────────────────────────────

export interface CombinedEffectsCombination {
  id: string;
  blank: boolean;
  campaign: boolean;
  information_model: boolean;
  plurality_winner: string | null;
  /** The draws by lot behind `plurality_winner`. */
  lot_draws?: LotDraw[] | null;
  condorcet_winner: string | null;
  inter_method_agreement: number;
  winner_differs_from_base: boolean;
}

export interface CombinedEffectsResult {
  base_winner: string | null;
  combinations: CombinedEffectsCombination[];
  factor_deltas: Record<string, number>; // % points
  most_disruptive_factor: string;
  least_disruptive_factor: string;
  max_disruption_combination: string;
}

export async function fetchCombinedEffects(
  params: Record<string, unknown>
): Promise<CombinedEffectsResult> {
  return apiPost<CombinedEffectsResult>('/api/v2/election/combined-effects', params);
}

// ── Interpret types ───────────────────────────────────────────────────────────

export interface MethodGroup {
  winner: string;
  methods: string[];
  pct: number;
}

export interface InterpretResult {
  headline: string;
  condorcet_analysis: string;
  divergence_reason: string;
  method_groups: MethodGroup[];
  /** Every method tied at the lowest / highest regret; both empty when all tie. */
  best_by_regret: string[];
  worst_by_regret: string[];
  blank_analysis: string | null;
  pedagogical_note: string;
  key_facts: string[];
}

export async function interpretElection(
  simulateResult: ElectionResult,
  lang: 'fr' | 'en' = 'fr'
): Promise<InterpretResult> {
  return apiPost<InterpretResult>('/api/v2/election/interpret', { ...simulateResult, lang });
}

export async function fetchCampaignSensitivity(
  params: CampaignSensitivityParams
): Promise<CampaignSensitivityResult> {
  return apiPost<CampaignSensitivityResult>('/api/v2/election/campaign-sensitivity', params);
}
