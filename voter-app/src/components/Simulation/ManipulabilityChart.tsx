import React, { useCallback, useState } from 'react';
import { Trans, useTranslation } from 'react-i18next';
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
  ErrorBar,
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
  /** Half-width of the 95 % interval around the rate. */
  margin: number;
  /** Methods of one group are not told apart by the elections drawn; 1 has the lowest rates. */
  group: number;
  num_elections_with_gain: number;
  average_gain: number;
}

/** A result that has a rate (the others are left out of the chart). */
type RatedResult = ManipResult & { manipulability_rate: number };

/** What the figures were computed on, which is not always what was asked for. */
interface Sample {
  num_voters: number;
  num_elections: number;
  num_trials: number;
}

interface Props {
  baseParams: {
    num_voters: number;
    ideology_distribution: string;
    candidate_x: number[];
    candidate_y: number[];
    seed: number;
  };
}

const BAR_COLOUR = '#3b6ea8';

/** No interval where no election showed a lie: "± 0.0" would read as certainty. */
const figure = (r: RatedResult) =>
  r.num_elections_with_gain
    ? `${r.manipulability_rate.toFixed(1)} % ± ${r.margin.toFixed(1)}`
    : '0 %';

// ── Custom tooltip ────────────────────────────────────────────────────────────

function ManipTooltip({ active, payload, elections }: TooltipContentProps & { elections: number }) {
  const { t } = useTranslation();
  if (!active || !payload?.length) return null;
  const d: RatedResult = payload[0].payload;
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
      <div className="font-bold mb-1">{figure(d)}</div>
      <div className="text-muted-foreground" style={{ lineHeight: 1.5 }}>
        {t('simulation.manip.found', { found: d.num_elections_with_gain, elections })}
      </div>
      {d.average_gain > 0 && (
        <div className="mt-1">
          {t('simulation.manip.gain', { gain: d.average_gain.toFixed(2) })}
        </div>
      )}
    </div>
  );
}

// ── ManipulabilityChart ───────────────────────────────────────────────────────

const ManipulabilityChart: React.FC<Props> = ({ baseParams }) => {
  const { t } = useTranslation();
  const methodLabels = useMethodLabels();

  // Figures are shown only under the inputs they were computed from.
  const inputs = JSON.stringify(baseParams);
  const [run, setRun] = useState<{ inputs: string; results: RatedResult[] }>({
    inputs,
    results: [],
  });
  const data = run.inputs === inputs ? run.results : [];
  const [sample, setSample] = useState<Sample>({ num_voters: 0, num_elections: 0, num_trials: 0 });
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);

  const runAnalysis = useCallback(async () => {
    setLoading(true);
    setFailed(false);
    setRun({ inputs, results: [] });
    try {
      const { data: resp, error: apiErr } = await apiClient.GET(
        '/api/v2/simulations/manipulability',
        {
          params: {
            query: {
              candidate_x: baseParams.candidate_x,
              candidate_y: baseParams.candidate_y,
              seed: baseParams.seed,
              num_voters: Math.min(500, baseParams.num_voters),
              ideology: baseParams.ideology_distribution,
              methods: 'all',
            },
          },
        }
      );
      if (apiErr || !resp) throw new Error('manipulability request refused');
      const { results, ...computedOn } = resp as Sample & { results: ManipResult[] };
      setSample(computedOn);
      // The server's order: by group, and inside a group an order that ranks nothing.
      setRun({
        inputs,
        results: results.filter((r): r is RatedResult => r.manipulability_rate !== null),
      });
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }, [baseParams, inputs]);

  const chartData = data.map((d) => {
    const name = methodLabels[d.method] ?? d.method;
    return {
      ...d,
      name,
      label: `${name} · ${t('simulation.manip.group', { n: d.group })}`,
      figure: figure(d),
      whisker: [Math.min(d.margin, d.manipulability_rate), d.margin],
    };
  });
  // At least 5 %, so that a run of tiny rates is not drawn as a landslide.
  const axisMax = Math.max(5, ...data.map((d) => Math.ceil(d.manipulability_rate + d.margin)));
  const noneApart = data.length > 1 && data.every((d) => d.group === data[0].group);

  return (
    <div>
      {/* ── Controls ── */}
      <div className="flex items-center gap-3 mb-3 flex-wrap">
        <Button variant="primary" onClick={runAnalysis} disabled={loading}>
          {loading ? (
            <>
              <Spinner size="sm" className="me-2" />
              {t('simulation.manip.running')}
            </>
          ) : (
            t('simulation.manip.run')
          )}
        </Button>
        {data.length > 0 && (
          <small className="text-muted-foreground" data-testid="manip-sample">
            {t('simulation.manip.sample', {
              count: data.length,
              voters: sample.num_voters,
              elections: sample.num_elections,
              tried: sample.num_trials,
            })}
          </small>
        )}
      </div>

      {/* ── What it means ── */}
      <Alert
        variant="light"
        className="mb-3"
        style={{ fontSize: '0.85rem', borderLeft: '3px solid #0d6efd' }}
      >
        <p className="mb-2">
          <Trans i18nKey="simulation.manip.what" components={{ strong: <strong /> }} />
        </p>
        <p className="mb-0">{t('simulation.manip.howToRead')}</p>
      </Alert>

      {/* ── Error ── */}
      {failed && <Alert variant="danger">{t('simulation.manip.failed')}</Alert>}

      {/* ── Chart ── */}
      {chartData.length > 0 && (
        <Card className="mb-3">
          <CardHeader className="block space-y-0 border-b border-border px-4 py-2">
            <strong>{t('simulation.manip.chartTitle')}</strong>
            <span className="text-muted-foreground ms-2" style={{ fontSize: '0.82rem' }}>
              {t('simulation.manip.chartSubtitle', { elections: sample.num_elections })}
            </span>
          </CardHeader>
          <CardBody>
            {noneApart && (
              <p className="mb-2" data-testid="manip-none-apart" style={{ fontSize: '0.85rem' }}>
                <strong>{t('simulation.manip.noneApart')}</strong>
              </p>
            )}

            {/* Every method is a bar: past a dozen, the chart scrolls inside its card. */}
            <div data-testid="manip-chart-scroll" style={{ maxHeight: 520, overflowY: 'auto' }}>
              <ResponsiveContainer width="100%" height={chartData.length * 40 + 60}>
                <BarChart
                  data={chartData}
                  layout="vertical"
                  margin={{ top: 4, right: 0, left: 0, bottom: 16 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    horizontal={false}
                    stroke="var(--bs-border-color, #dee2e6)"
                  />
                  <XAxis
                    type="number"
                    domain={[0, axisMax]}
                    tickFormatter={numericTickFormatter((v) => `${v} %`)}
                    tick={{ fontSize: 11 }}
                    label={{
                      value: t('simulation.manip.axis'),
                      position: 'insideBottom',
                      offset: -10,
                      fontSize: 11,
                      fill: '#6c757d',
                    }}
                  />
                  <YAxis type="category" dataKey="label" width={170} tick={{ fontSize: 12 }} />
                  {/* The figures in a column of their own: beside a bar, the whisker would cross them. */}
                  <YAxis
                    yAxisId="figures"
                    orientation="right"
                    type="category"
                    dataKey="figure"
                    width={92}
                    axisLine={false}
                    tickLine={false}
                    tick={{ fontSize: 12 }}
                  />
                  <Tooltip
                    content={(props) => (
                      <ManipTooltip {...props} elections={sample.num_elections} />
                    )}
                  />

                  <Bar dataKey="manipulability_rate" radius={[0, 4, 4, 0]} maxBarSize={22}>
                    {chartData.map((entry, i) => (
                      // One shade per group, turn about, so the blocks show.
                      <Cell key={i} fill={BAR_COLOUR} fillOpacity={entry.group % 2 ? 1 : 0.5} />
                    ))}
                    <ErrorBar dataKey="whisker" direction="x" width={4} stroke="currentColor" />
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
            <strong>{t('simulation.manip.table')}</strong>
          </CardHeader>
          <CardBody className="p-0">
            <Table
              className="[&_th]:p-1 [&_td]:p-1 [&_th]:text-left [&_td]:border-t [&_th]:border-b [&_td]:border-border [&_th]:border-border [&_*]:align-middle [&_th]:border [&_td]:border mb-0"
              style={{ fontSize: '0.82rem' }}
            >
              <thead className="table-light">
                <tr>
                  <th>{t('simulation.manip.method')}</th>
                  <th className="text-center">{t('simulation.manip.groupColumn')}</th>
                  <th className="text-center">{t('simulation.manip.rate')}</th>
                  <th className="text-center">{t('simulation.manip.elections')}</th>
                  <th className="text-center">{t('simulation.manip.gainColumn')}</th>
                </tr>
              </thead>
              <tbody>
                {chartData.map((r) => (
                  <tr key={r.method}>
                    <td className="font-semibold">{r.name}</td>
                    <td className="text-center">{r.group}</td>
                    <td className="text-center">{r.figure}</td>
                    <td className="text-center text-muted-foreground">
                      {r.num_elections_with_gain} / {sample.num_elections}
                    </td>
                    <td className="text-center">{r.average_gain.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </CardBody>
        </Card>
      )}

      {!data.length && !loading && !failed && (
        <Alert variant="info" style={{ fontSize: '0.88rem' }}>
          <Trans i18nKey="simulation.manip.prompt" components={{ strong: <strong /> }} />
        </Alert>
      )}
    </div>
  );
};

export default ManipulabilityChart;
