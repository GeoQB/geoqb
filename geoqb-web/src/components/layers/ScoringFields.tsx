'use client'

import { Minus, Plus } from 'lucide-react'
import type { Polarity } from '@/lib/api'
import {
  LIMITS,
  decay,
  formatMeters,
  halfDistance,
  rankShares,
  walkingMinutes,
} from '@/lib/layerDefinition'
import { Field, Notice, inputClass } from './ui'

export interface ScoringValues {
  polarity: Polarity
  weight: string
  reach: string
  /** No reach of its own: a score uses the reach given in the query. */
  reachFromQuery: boolean
  maxCount: number
}

export function scoringProblems(values: ScoringValues): Partial<Record<keyof ScoringValues, string>> {
  const problems: Partial<Record<keyof ScoringValues, string>> = {}
  const reach = Number(values.reach)
  if (values.reachFromQuery) {
    // Nothing to check: the definition keeps reach_m empty
  } else if (!values.reach.trim() || !Number.isFinite(reach) || reach <= 0) {
    problems.reach = 'Give the reach in meters, a number above 0.'
  } else if (reach > LIMITS.reachMax) {
    problems.reach = `The largest reach is ${formatMeters(LIMITS.reachMax)}.`
  }
  const weight = Number(values.weight)
  if (!values.weight.trim() || !Number.isFinite(weight) || weight < 0) {
    problems.weight = 'Give a weight of 0 or more.'
  } else if (weight > LIMITS.weightMax) {
    problems.weight = `The largest weight is ${LIMITS.weightMax}.`
  }
  return problems
}

const REACH_PRESETS = [
  { meters: 300, label: 'next door' },
  { meters: 600, label: 'short walk' },
  { meters: 1000, label: 'walk' },
  { meters: 1500, label: 'long walk' },
  { meters: 2500, label: 'bike or tram' },
]

/** How much a feature counts by distance, with the half point and the reach marked. */
function ReachCurve({ reach }: { reach: number }) {
  const width = 320
  const height = 84
  const left = 4
  const right = 4
  const top = 8
  const base = height - 22
  const span = reach * 1.2
  const x = (meters: number) => left + (meters / span) * (width - left - right)
  const y = (influence: number) => base - influence * (base - top)

  const steps = 48
  const curve = Array.from({ length: steps + 1 }, (_, i) => {
    const meters = (reach * i) / steps
    return `${i === 0 ? 'M' : 'L'}${x(meters).toFixed(1)},${y(decay(meters, reach)).toFixed(1)}`
  }).join(' ')
  const half = halfDistance(reach)

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="w-full max-w-md"
      role="img"
      aria-label={`A feature counts fully at the spot, half at ${formatMeters(half)} and not at all from ${formatMeters(reach)}`}
    >
      <line x1={left} y1={base} x2={width - right} y2={base} stroke="#4b5563" strokeWidth="1" />
      <path d={`${curve} L${x(reach)},${base} L${left},${base} Z`} fill="#3b82f6" fillOpacity="0.18" />
      <path d={curve} fill="none" stroke="#60a5fa" strokeWidth="2" />
      <line x1={x(reach)} y1={base} x2={x(span)} y2={base} stroke="#f87171" strokeWidth="2" />
      <line x1={x(half)} y1={y(0.5)} x2={x(half)} y2={base} stroke="#9ca3af" strokeDasharray="3 3" />
      <line x1={x(reach)} y1={top} x2={x(reach)} y2={base} stroke="#f87171" strokeDasharray="3 3" />
      <text x={left} y={height - 6} fontSize="10" fill="#9ca3af">
        0 m
      </text>
      <text x={x(half)} y={height - 6} fontSize="10" fill="#d1d5db" textAnchor="middle">
        half at {formatMeters(half)}
      </text>
      <text x={x(reach)} y={height - 6} fontSize="10" fill="#fca5a5" textAnchor="middle">
        zero from {formatMeters(reach)}
      </text>
    </svg>
  )
}

export default function ScoringFields({
  values,
  onChange,
  canUseQueryReach = false,
}: {
  values: ScoringValues
  onChange: (values: ScoringValues) => void
  /** The saved definition has no reach of its own; offer to go back to that. */
  canUseQueryReach?: boolean
}) {
  const problems = scoringProblems(values)
  const reach = Number(values.reach)
  const reachOk = !problems.reach
  const shares = rankShares(values.maxCount)
  // Any change of the reach gives the layer a reach of its own
  const setReach = (text: string) => onChange({ ...values, reach: text, reachFromQuery: false })

  return (
    <div className="space-y-6">
      <Field
        label="Direction"
        help="Does being close to these places make a location better or worse? This is the sign of the layer in a score."
      >
        <div className="grid grid-cols-2 gap-2 max-w-md" role="radiogroup" aria-label="Direction">
          {(
            [
              ['positive', 'Raises the score', 'libraries, parks, stops', Plus],
              ['negative', 'Lowers the score', 'motorways, industry', Minus],
            ] as const
          ).map(([polarity, title, example, Icon]) => {
            const active = values.polarity === polarity
            const color = polarity === 'positive' ? 'emerald' : 'rose'
            return (
              <button
                key={polarity}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => onChange({ ...values, polarity })}
                className={`text-left px-3 py-2 rounded-lg border transition ${
                  active
                    ? color === 'emerald'
                      ? 'border-emerald-400 bg-emerald-500/10'
                      : 'border-rose-400 bg-rose-500/10'
                    : 'border-gray-600 hover:border-gray-400'
                }`}
              >
                <span
                  className={`flex items-center gap-1.5 text-sm font-medium ${
                    color === 'emerald' ? 'text-emerald-300' : 'text-rose-300'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  {title}
                </span>
                <span className="block text-xs text-gray-400 mt-0.5">e.g. {example}</span>
              </button>
            )
          })}
        </div>
      </Field>

      <Field
        label="Reach"
        help="The distance at which one of these places stops mattering. Nearer places count more; beyond the reach they count nothing. Choose it by how far people would go for it: short for everyday things, long for rare ones. Distances are straight lines, so real routes are longer."
        error={problems.reach}
      >
        {values.reachFromQuery && (
          <div className="mb-3" data-testid="reach-from-query">
            <Notice>
              Not set: this layer has no reach of its own, so a score uses the reach given in the
              query, {formatMeters(LIMITS.defaultReach)} unless the query asks for another. It
              stays that way unless you set a reach here.
            </Notice>
          </div>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <input
            type="range"
            min={100}
            max={5000}
            step={50}
            value={reachOk ? Math.min(reach, 5000) : 1000}
            onChange={(e) => setReach(e.target.value)}
            aria-label="Reach in meters"
            className="flex-1 min-w-[10rem] max-w-xs accent-blue-500"
          />
          <div className="flex items-center gap-2">
            <input
              type="number"
              min={LIMITS.reachMin}
              max={LIMITS.reachMax}
              step={50}
              value={values.reachFromQuery ? '' : values.reach}
              placeholder="query"
              onChange={(e) => setReach(e.target.value)}
              aria-label="Reach in meters, exact"
              className={`${inputClass} w-24`}
            />
            <span className="text-sm text-gray-400">m</span>
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5 mt-2">
          {REACH_PRESETS.map((preset) => (
            <button
              key={preset.meters}
              type="button"
              onClick={() => setReach(String(preset.meters))}
              className={`px-2 py-0.5 rounded-full border text-xs transition ${
                !values.reachFromQuery && reach === preset.meters
                  ? 'border-blue-400 text-white bg-blue-500/20'
                  : 'border-gray-600 text-gray-300 hover:border-gray-400'
              }`}
            >
              {formatMeters(preset.meters)} · {preset.label}
            </button>
          ))}
        </div>
        {canUseQueryReach && !values.reachFromQuery && (
          <button
            type="button"
            onClick={() =>
              onChange({ ...values, reach: String(LIMITS.defaultReach), reachFromQuery: true })
            }
            className="mt-2 text-sm text-blue-300 underline hover:text-white"
          >
            Use the reach given in the query again
          </button>
        )}
        {reachOk && (
          <div className="mt-3">
            <ReachCurve reach={reach} />
            <p className="text-sm text-gray-300 mt-1">
              {values.reachFromQuery
                ? `With the query's default reach of ${formatMeters(reach)}, a`
                : 'A'}{' '}
              place {formatMeters(halfDistance(reach))} away counts half, one{' '}
              {formatMeters(reach)} away (about {walkingMinutes(reach)} minutes on foot) or
              farther counts nothing.
            </p>
          </div>
        )}
      </Field>

      <Field
        label="How many of the nearest places count"
        help="Use 1 when one is enough (a hospital, a station). Use more when choice matters (cafés, shops): each further place adds half as much as the one before, so density helps but cannot dominate."
      >
        <div className="flex items-center gap-1.5" role="radiogroup" aria-label="Nearest places that count">
          {Array.from({ length: LIMITS.maxCountMax }, (_, i) => i + 1).map((count) => (
            <button
              key={count}
              type="button"
              role="radio"
              aria-checked={values.maxCount === count}
              onClick={() => onChange({ ...values, maxCount: count })}
              className={`w-10 h-9 rounded-lg border text-sm font-medium transition ${
                values.maxCount === count
                  ? 'border-blue-400 bg-blue-500/20 text-white'
                  : 'border-gray-600 text-gray-300 hover:border-gray-400'
              }`}
            >
              {count}
            </button>
          ))}
        </div>
        <p className="text-sm text-gray-300 mt-2">
          {values.maxCount === 1
            ? 'Only the nearest place counts. A second one nearby changes nothing.'
            : `The nearest place gives up to ${Math.round(shares[0] * 100)} % of this layer's value, ${shares
                .slice(1)
                .map((share) => `${Math.round(share * 100)} %`)
                .join(', ')} come from the next ${
                values.maxCount === 2 ? 'one' : values.maxCount - 1
              }. The full value needs ${values.maxCount} places right at the spot.`}
        </p>
      </Field>

      <Field
        label="Weight"
        help="How much this layer counts against the others when a score is asked for without a profile. A profile sets its own weight and direction per layer and then this value is ignored. 0 leaves the layer out."
        error={problems.weight}
      >
        <input
          type="number"
          min={0}
          max={LIMITS.weightMax}
          step={0.5}
          value={values.weight}
          onChange={(e) => onChange({ ...values, weight: e.target.value })}
          aria-label="Weight"
          className={`${inputClass} max-w-[6rem]`}
        />
      </Field>
    </div>
  )
}
