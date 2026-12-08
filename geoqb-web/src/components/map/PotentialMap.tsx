'use client'

import { useMemo, useState } from 'react'
import { potentialGridApi, type PotentialGrid } from '@/lib/api'
import MapView, { type MapArea, type MapOverlayCell } from '@/components/MapView'

// A viridis-like ramp for scores in [0, 1] (echoes GeoQB's H3 look).
const SEQUENTIAL = ['#440154', '#3b528b', '#21918c', '#5ec962', '#fde725']
// Diverging for signed scores in [-1, 1]: repel (red) -> neutral -> attract (sky).
const DIVERGING = ['#ef4444', '#e5e7eb', '#38bdf8']

function hexToRgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

function toHex(r: number, g: number, b: number): string {
  return (
    '#' +
    [r, g, b].map((x) => Math.round(x).toString(16).padStart(2, '0')).join('')
  )
}

function ramp(stops: string[], t: number): string {
  const x = Math.max(0, Math.min(1, t)) * (stops.length - 1)
  const i = Math.min(stops.length - 2, Math.floor(x))
  const f = x - i
  const [r1, g1, b1] = hexToRgb(stops[i])
  const [r2, g2, b2] = hexToRgb(stops[i + 1])
  return toHex(r1 + (r2 - r1) * f, g1 + (g2 - g1) * f, b1 + (b2 - b1) * f)
}

function colorFor(score: number, signed: boolean): string {
  // Signed scores run -1..1; unsigned 0..1. Fixed domain, so colours stay
  // comparable as layers toggle.
  return signed ? ramp(DIVERGING, (score + 1) / 2) : ramp(SEQUENTIAL, score)
}

function gradientCss(signed: boolean): string {
  return `linear-gradient(to right, ${(signed ? DIVERGING : SEQUENTIAL).join(', ')})`
}

export default function PotentialMap({
  workspaceId,
  area,
}: {
  workspaceId: string
  area: MapArea | null
}) {
  const [grid, setGrid] = useState<PotentialGrid | null>(null)
  const [enabled, setEnabled] = useState<Set<string>>(new Set())
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    setLoading(true)
    setError(null)
    try {
      const data = await potentialGridApi.get(workspaceId)
      setGrid(data)
      // Start with every layer the stack actually weights.
      setEnabled(
        new Set(data.layers.filter((l) => l.weight !== 0).map((l) => l.layer_id))
      )
    } catch (err) {
      const detail = (err as { response?: { data?: { detail?: unknown } } })?.response
        ?.data?.detail
      setError(
        typeof detail === 'string' ? detail : 'Could not load the potential map.'
      )
    } finally {
      setLoading(false)
    }
  }

  const signed = useMemo(
    () =>
      !!grid &&
      grid.layers.some((l) => enabled.has(l.layer_id) && l.weight < 0),
    [grid, enabled]
  )

  const { overlay, mean } = useMemo(() => {
    if (!grid) return { overlay: [] as MapOverlayCell[], mean: null as number | null }
    const active = grid.layers.filter(
      (l) => enabled.has(l.layer_id) && l.weight !== 0
    )
    const scores: number[] = []
    const cells: MapOverlayCell[] = grid.cells.map((cell) => {
      let num = 0
      let den = 0
      for (const layer of active) {
        const p = cell.potentials[layer.layer_id] ?? 0
        num += layer.weight * p
        den += Math.abs(layer.weight)
      }
      const score = den === 0 ? 0 : num / den
      scores.push(score)
      const lines = [
        `Score ${score.toFixed(2)}`,
        ...active.map(
          (l) => `${l.name}: ${(cell.potentials[l.layer_id] ?? 0).toFixed(2)}`
        ),
      ]
      return {
        boundary: cell.boundary,
        color: colorFor(score, signed),
        fillOpacity: 0.55,
        tooltip: lines.join('\n'),
      }
    })
    const mean = scores.length
      ? scores.reduce((a, b) => a + b, 0) / scores.length
      : null
    return { overlay: cells, mean }
  }, [grid, enabled, signed])

  function toggle(id: string) {
    setEnabled((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  return (
    <div className="bg-gray-800/50 backdrop-blur-sm border border-gray-700 rounded-xl p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h2 className="text-lg font-semibold text-white">Potential map</h2>
          <p className="text-sm text-gray-400">
            Each cell&apos;s attraction potential, from the layers you keep on.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          disabled={loading}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
        >
          {loading
            ? 'Loading…'
            : grid
              ? 'Refresh'
              : 'Show potential map'}
        </button>
      </div>

      {error && (
        <p className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-200">
          {error}
        </p>
      )}

      {grid && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_16rem]">
          <div className="min-w-0">
            <MapView area={area} overlay={overlay} className="h-96" />
            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-gray-400">
              <div className="flex items-center gap-2">
                <span>{signed ? '−1' : '0'}</span>
                <span
                  className="h-2 w-28 rounded"
                  style={{ background: gradientCss(signed) }}
                  aria-hidden
                />
                <span>+1</span>
              </div>
              {mean != null && (
                <span>
                  Mean score <span className="text-gray-200">{mean.toFixed(2)}</span>
                </span>
              )}
              <span>{grid.cells_evaluated} cells</span>
            </div>
          </div>

          <div className="min-w-0">
            <p className="mb-2 text-xs font-medium uppercase tracking-wide text-gray-500">
              Layers
            </p>
            <ul className="space-y-1">
              {grid.layers.map((layer) => {
                const scored = layer.weight !== 0
                return (
                  <li key={layer.layer_id}>
                    <label
                      className={`flex items-center gap-2 rounded-md px-2 py-1.5 text-sm ${
                        scored
                          ? 'text-gray-200 hover:bg-gray-700/40'
                          : 'text-gray-500'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={scored && enabled.has(layer.layer_id)}
                        disabled={!scored}
                        onChange={() => toggle(layer.layer_id)}
                        className="h-4 w-4 accent-blue-500"
                      />
                      <span className="min-w-0 flex-1 truncate">{layer.name}</span>
                      <span className="shrink-0 text-xs text-gray-500">
                        {scored ? `×${layer.weight}` : 'weight 0'}
                      </span>
                    </label>
                  </li>
                )
              })}
            </ul>
            <p className="mt-3 text-xs leading-relaxed text-gray-500">
              Turning a layer off recomputes the score here, without asking the
              server again. Layers with weight 0 are not scored.
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
