import React, { useCallback, useState } from 'react';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Spinner } from '@/components/ui/spinner';
import { Table } from '@/components/ui/table';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { TooltipContentProps } from 'recharts';
import { numericTickFormatter } from '@/lib/rechartsFormatters';
import { useMethodLabels } from './simulationConstants';
import { apiClient } from '../../api/client';

// ── Types ────────────────────────────────────────────────────────────────────

interface ManipResult {
  method: string;
  manipulability_rate: number | null;
  average_gain: number;
  num_manipulators: number;
  num_sampled: number;
  examples?: Array<{
    voter_id: number;
    sincere_rank: number;
    strategic_rank: number;
    sincere_winner?: string;
    strategic_winner?: string;
  }>;
  error?: string;
}

/** A result that has a rate (the others are left out of the chart). */
type RatedResult = ManipResult & { manipulability_rate: number };

interface Props {
  baseParams: {
    num_voters: number;
    ideology_distribution: string;
    candidate_x: number[];
    candidate_y: number[];
    seed: number;
  };
}

// ── Colour coding ─────────────────────────────────────────────────────────────

function rateColor(rate: number): string {
  if (rate < 5) return '#1b5e20'; // green  — resistant
  if (rate < 20) return '#b35c00'; // orange — moderate
  return '#b71c1c'; // red    — vulnerable
}

function rateLabel(rate: number): string {
  if (rate < 5) return 'Résistante';
  if (rate < 20) return 'Modérée';
  return 'Vulnérable';
}

// ── Custom tooltip ────────────────────────────────────────────────────────────

function ManipTooltip({ active, payload }: TooltipContentProps) {
  if (!active || !payload?.length) return null;
  const d: ManipResult = payload[0].payload;
  const rate = d.manipulability_rate ?? 0;
  return (
    <div
      style={{
        background: 'var(--bs-body-bg, white)',
        border: '1px solid var(--bs-border-color, #dee2e6)',
        borderRadius: 8,
        padding: '10px 14px',
        fontSize: '0.82rem',
        boxShadow: '0 2px 8px rgba(0,0,0,0.12)',
        maxWidth: 280,
      }}
    >
      <div className="font-bold mb-1" style={{ color: rateColor(rate) }}>
        {rate.toFixed(1)} % — {rateLabel(rate)}
      </div>
      <div className="text-muted-foreground" style={{ lineHeight: 1.5 }}>
        Au moins {rate.toFixed(1)} % des électeurs testés peuvent améliorer leur résultat en ne
        votant pas sincèrement.
      </div>
      {d.average_gain > 0 && (
        <div className="mt-1">
          Gain moyen : <strong>{d.average_gain.toFixed(2)}</strong> rang(s)
        </div>
      )}
      <div className="text-muted-foreground mt-1" style={{ fontSize: '0.75rem' }}>
        {d.num_manipulators} / {d.num_sampled} électeurs testés
      </div>
    </div>
  );
}

// ── ManipulabilityChart ───────────────────────────────────────────────────────

const ManipulabilityChart: React.FC<Props> = ({ baseParams }) => {
  const methodLabels = useMethodLabels();

  const [data, setData] = useState<RatedResult[]>([]);
  // The number of voters the figures were computed on, which is not always the number asked for.
  const [numVoters, setNumVoters] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runAnalysis = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { data: resp, error: apiErr } = await apiClient.GET(
        '/api/v2/simulations/manipulability',
        {
          params: {
            query: {
              candidate_x: baseParams.candidate_x,
              candidate_y: baseParams.candidate_y,
              seed: baseParams.seed,
              num_voters: Math.min(500, baseParams.num_voters), // cap for speed
              ideology: baseParams.ideology_distribution,
              num_trials: 200,
              methods: 'all',
            },
          },
        }
      );
      if (apiErr || !resp) throw new Error("Erreur lors de l'analyse");
      const { results, num_voters } = resp as { results: ManipResult[]; num_voters: number };
      setNumVoters(num_voters);
      // Most resistant first: "the lower, the better" reads as a ranking of every method.
      const rated = results.filter((r): r is RatedResult => r.manipulability_rate !== null);
      setData(rated.sort((a, b) => a.manipulability_rate - b.manipulability_rate));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Erreur lors de l'analyse");
    } finally {
      setLoading(false);
    }
  }, [baseParams]);

  const chartData = data.map((d) => ({
    ...d,
    label: methodLabels[d.method] ?? d.method,
  }));

  return (
    <div>
      {/* ── Controls ── */}
      <div className="flex items-center gap-3 mb-3 flex-wrap">
        <Button variant="primary" onClick={runAnalysis} disabled={loading}>
          {loading ? (
            <>
              <Spinner size="sm" className="me-2" />
              Analyse…
            </>
          ) : (
            '▶ Analyser la manipulabilité'
          )}
        </Button>
        {data.length > 0 && (
          <small className="text-muted-foreground">
            {data.length} méthode{data.length !== 1 ? 's' : ''} · {numVoters.toLocaleString()}{' '}
            électeurs
          </small>
        )}
      </div>

      {/* ── What it means ── */}
      <Alert
        variant="light"
        className="mb-3"
        style={{ fontSize: '0.85rem', borderLeft: '3px solid #0d6efd' }}
      >
        <strong>Le théorème de Gibbard-Satterthwaite</strong> dit qu'à partir de trois candidats,
        toute méthode sans tirage au sort ni dictateur peut parfois récompenser un mensonge. Ce
        graphique montre, pour <strong>chaque méthode</strong>, la part des électeurs testés (200 au
        plus, tirés au hasard) pour qui on en a trouvé un. Les électeurs sont tirés sur la carte des
        opinions, selon le préréglage d'idéologie, et classent les candidats du plus proche au plus
        lointain. Chacun change son bulletin seul : il échange deux candidats voisins parmi ses
        quatre premiers, ou place un candidat tout en haut ou tout en bas. Les autres mensonges ne
        sont pas essayés : sur ces électeurs, c'est une <strong>estimation basse</strong>. Avec des
        centaines d'électeurs, un bulletin seul change rarement le résultat : 0 % veut dire qu'aucun
        électeur testé n'a trouvé mieux dans cette élection-ci, pas que la méthode est à l'abri.
      </Alert>

      {/* ── Error ── */}
      {error && <Alert variant="danger">{error}</Alert>}

      {/* ── Chart ── */}
      {chartData.length > 0 && (
        <Card className="mb-3">
          <CardHeader className="block space-y-0 border-b border-border px-4 py-2">
            <strong>Taux de manipulabilité par méthode</strong>
            <span className="text-muted-foreground ms-2" style={{ fontSize: '0.82rem' }}>
              — % des électeurs testés pour qui un mensonge payant a été trouvé
            </span>
          </CardHeader>
          <CardBody>
            <div className="flex gap-4 mb-3 flex-wrap" style={{ fontSize: '0.82rem' }}>
              <span>
                <span
                  style={{
                    display: 'inline-block',
                    width: 12,
                    height: 12,
                    borderRadius: 2,
                    background: '#1b5e20',
                    marginRight: 4,
                  }}
                />
                Résistante (&lt; 5 %)
              </span>
              <span>
                <span
                  style={{
                    display: 'inline-block',
                    width: 12,
                    height: 12,
                    borderRadius: 2,
                    background: '#b35c00',
                    marginRight: 4,
                  }}
                />
                Modérée (5–20 %)
              </span>
              <span>
                <span
                  style={{
                    display: 'inline-block',
                    width: 12,
                    height: 12,
                    borderRadius: 2,
                    background: '#b71c1c',
                    marginRight: 4,
                  }}
                />
                Vulnérable (&gt; 20 %)
              </span>
            </div>

            {/* Every method is a bar: past a dozen, the chart scrolls inside its card. */}
            <div data-testid="manip-chart-scroll" style={{ maxHeight: 520, overflowY: 'auto' }}>
              <ResponsiveContainer width="100%" height={chartData.length * 48 + 60}>
                <BarChart
                  data={chartData}
                  layout="vertical"
                  margin={{ top: 4, right: 60, left: 0, bottom: 16 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    horizontal={false}
                    stroke="var(--bs-border-color, #dee2e6)"
                  />
                  <XAxis
                    type="number"
                    domain={[0, 100]}
                    tickFormatter={numericTickFormatter((v) => `${v} %`)}
                    tick={{ fontSize: 11 }}
                    label={{
                      value: 'Taux de manipulation (%)',
                      position: 'insideBottom',
                      offset: -10,
                      fontSize: 11,
                      fill: '#6c757d',
                    }}
                  />
                  <YAxis type="category" dataKey="label" width={110} tick={{ fontSize: 12 }} />
                  <Tooltip content={ManipTooltip} />

                  {/* Threshold reference line at 5 % */}
                  <ReferenceLine
                    x={5}
                    stroke="#f59e0b"
                    strokeDasharray="5 3"
                    strokeWidth={2}
                    label={{
                      value: 'Seuil 5 %',
                      position: 'top',
                      fontSize: 11,
                      fill: '#b45309',
                    }}
                  />

                  <Bar dataKey="manipulability_rate" radius={[0, 4, 4, 0]} maxBarSize={28}>
                    {chartData.map((entry, i) => (
                      <Cell key={i} fill={rateColor(entry.manipulability_rate)} />
                    ))}
                    <LabelList
                      dataKey="manipulability_rate"
                      position="right"
                      formatter={(v: unknown) =>
                        typeof v === 'number' ? `${v.toFixed(1)} %` : '—'
                      }
                      style={{ fontSize: '0.8rem', fill: 'var(--bs-body-color, #333)' }}
                    />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardBody>
        </Card>
      )}

      {/* ── Detail table ── */}
      {data.length > 0 && (
        <Card>
          <CardHeader className="block space-y-0 border-b border-border px-4 py-2">
            <strong>Détail par méthode</strong>
          </CardHeader>
          <CardBody className="p-0">
            <Table
              className="[&_th]:p-1 [&_td]:p-1 [&_th]:text-left [&_td]:border-t [&_th]:border-b [&_td]:border-border [&_th]:border-border [&_*]:align-middle [&_th]:border [&_td]:border mb-0"
              style={{ fontSize: '0.82rem' }}
            >
              <thead className="table-light">
                <tr>
                  <th>Méthode</th>
                  <th className="text-center">Taux (%)</th>
                  <th className="text-center">Gain moyen (rangs)</th>
                  <th className="text-center">Manipulateurs</th>
                  <th className="text-center">Résistance</th>
                </tr>
              </thead>
              <tbody>
                {data.map((r) => {
                  const rate = r.manipulability_rate;
                  return (
                    <tr key={r.method}>
                      <td className="font-semibold">{methodLabels[r.method] ?? r.method}</td>
                      <td className="text-center" style={{ color: rateColor(rate) }}>
                        <strong>{rate.toFixed(1)}</strong>
                      </td>
                      <td className="text-center">{r.average_gain.toFixed(2)}</td>
                      <td className="text-center text-muted-foreground">
                        {r.num_manipulators} / {r.num_sampled}
                      </td>
                      <td className="text-center">
                        <span
                          style={{
                            padding: '2px 8px',
                            borderRadius: 12,
                            fontSize: '0.75rem',
                            background: rateColor(rate),
                            color: 'white',
                          }}
                        >
                          {rateLabel(rate)}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </Table>
          </CardBody>
        </Card>
      )}

      {!data.length && !loading && !error && (
        <Alert variant="info" style={{ fontSize: '0.88rem' }}>
          Cliquez sur <strong>Analyser la manipulabilité</strong> pour estimer le taux de
          manipulation de chaque méthode de vote sur la population configurée. L'analyse peut
          prendre quelques secondes.
        </Alert>
      )}
    </div>
  );
};

export default ManipulabilityChart;
