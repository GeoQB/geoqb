'use client'

import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BarChart3, Loader2, RefreshCw } from 'lucide-react'
import { Layer, LayerStats, errorMessage, layerApi, statsApi } from '@/lib/api'
import { Notice, StatusBadge, buttonSecondary, formatCount, formatPercent } from './ui'

export function isBuilding(layer: Pick<Layer, 'status'>): boolean {
  return layer.status === 'pending' || layer.status === 'processing'
}

export function needsRebuild(layer: Layer): boolean {
  return layer.status === 'completed' && layer.metadata?.needs_rebuild === true
}

/** The numbers one judges a built layer by. */
export function StatsBlock({ stats, layer }: { stats: LayerStats; layer?: Layer }) {
  const largest = Math.max(1, ...stats.top_values.map((v) => v.count))
  const fetchedAt = layer?.metadata?.fetched_at as string | undefined
  return (
    <div className="space-y-3" data-testid="layer-stats">
      <div className="grid grid-cols-3 gap-2">
        <div className="rounded-lg bg-gray-900 px-3 py-2">
          <p className="text-xl font-semibold text-white tabular-nums">
            {formatCount(stats.feature_count)}
          </p>
          <p className="text-xs text-gray-400">features</p>
        </div>
        <div className="rounded-lg bg-gray-900 px-3 py-2">
          <p className="text-xl font-semibold text-white tabular-nums">
            {formatCount(stats.cells_with_features)}
          </p>
          <p className="text-xs text-gray-400">of {formatCount(stats.cells_in_area)} cells</p>
        </div>
        <div className="rounded-lg bg-gray-900 px-3 py-2">
          <p className="text-xl font-semibold text-white tabular-nums">
            {formatPercent(stats.coverage)}
          </p>
          <p className="text-xs text-gray-400">coverage of the loaded box</p>
        </div>
      </div>
      {stats.feature_count === 0 && (
        <Notice tone="warning">
          The layer is empty: nothing in the area has these tags. It contributes 0 to every score.
        </Notice>
      )}
      {stats.top_values.length > 0 && (
        <div>
          <h4 className="text-sm font-medium text-gray-200 mb-1.5">Most frequent tag values</h4>
          <ul className="space-y-1">
            {stats.top_values.map((value) => (
              <li key={value.tag} className="grid grid-cols-[minmax(0,1fr)_auto] gap-2 items-center">
                <div className="relative h-5 rounded bg-gray-900 overflow-hidden">
                  <div
                    className="absolute inset-y-0 left-0 bg-green-400/25"
                    style={{ width: `${(value.count / largest) * 100}%` }}
                  />
                  <span className="relative block px-1.5 font-mono text-xs leading-5 text-gray-100 truncate">
                    {value.tag}
                  </span>
                </div>
                <span className="text-xs text-gray-300 tabular-nums">{formatCount(value.count)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="text-xs text-gray-400 leading-snug">
        Features, cells and coverage count the whole loaded box, which for a stack with an area
        reaches at least 2 km beyond it. Coverage is the share of its H3 cells that hold at least one
        feature. Low coverage can mean the topic is rare there, or that OpenStreetMap is
        incomplete. Loading these statistics counts as one query of your plan.
      </p>
      {layer?.metadata?.source ? (
        <p className="text-xs text-gray-500">
          {String(layer.metadata.source)}
          {layer.metadata.license ? `, ${String(layer.metadata.license)}` : ''}
          {fetchedAt ? `. Data as of ${new Date(`${fetchedAt}Z`).toLocaleString()}.` : ''}
        </p>
      ) : null}
    </div>
  )
}

/**
 * Follows one layer of a stack while it builds and, once it is built, shows its
 * statistics on request.
 */
export default function BuildStatus({
  workspaceId,
  layerId,
  stackName,
}: {
  workspaceId: string
  layerId: string
  stackName?: string
}) {
  const queryClient = useQueryClient()
  const { data: layer, error } = useQuery({
    queryKey: ['layer', workspaceId, layerId],
    queryFn: () => layerApi.get(workspaceId, layerId),
    refetchInterval: (query) => (query.state.data && !isBuilding(query.state.data) ? false : 2000),
    staleTime: 0,
  })

  const built = layer?.status === 'completed'
  // Statistics count as a query, so they load only on request, as on the stack page, and
  // once per build: a rebuild asks again before it loads them.
  const build = layer?.ingestion_completed_at ?? null
  const [statsFor, setStatsFor] = useState<string | null | undefined>(undefined)
  const statsRequested = built && statsFor === build
  const { data: stats, isFetching: statsLoading } = useQuery({
    queryKey: ['layer-stats', workspaceId, layerId, build],
    queryFn: () => statsApi.get(workspaceId),
    enabled: statsRequested,
    staleTime: Infinity,
  })
  const layerStats = stats?.layers.find((entry) => entry.layer_id === layerId)

  useEffect(() => {
    if (layer && !isBuilding(layer)) {
      queryClient.invalidateQueries({ queryKey: ['layers', workspaceId] })
      queryClient.invalidateQueries({ queryKey: ['assets'] })
    }
  }, [layer, queryClient, workspaceId])

  const [seconds, setSeconds] = useState(0)
  const building = layer ? isBuilding(layer) : false
  useEffect(() => {
    if (!building) return
    const started = Date.now()
    const timer = setInterval(() => setSeconds(Math.round((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [building])

  const rebuild = useMutation({
    mutationFn: () => layerApi.reingest(workspaceId, layerId),
    onSuccess: (updated) => queryClient.setQueryData(['layer', workspaceId, layerId], updated),
  })

  if (error) return <Notice tone="error">{errorMessage(error)}</Notice>
  if (!layer) return <p className="text-sm text-gray-400">Loading the layer …</p>

  return (
    <div className="space-y-3" data-testid="build-status" data-status={layer.status}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="text-sm font-medium text-white truncate">{layer.name}</p>
          {stackName && <p className="text-xs text-gray-400 truncate">in {stackName}</p>}
        </div>
        <StatusBadge status={layer.status} stopped={layer.build_stopped} />
      </div>

      {building && !layer.build_stopped && (
        <p className="text-sm text-gray-300">
          Loading features from OpenStreetMap and sorting them into H3 cells … {seconds} s. This
          takes seconds when the data was previewed, otherwise up to a few minutes. You can leave
          this page; the build continues.
        </p>
      )}

      {layer.build_stopped && (
        <>
          <Notice tone="warning">
            The build stopped because the API was stopped or restarted during it. Nothing builds
            this layer any more until you start the build again.
          </Notice>
          <button
            type="button"
            onClick={() => rebuild.mutate()}
            disabled={rebuild.isPending}
            className={buttonSecondary}
          >
            <RefreshCw className="w-4 h-4" />
            Build again
          </button>
        </>
      )}

      {layer.status === 'failed' && (
        <>
          <Notice tone="error">
            {layer.error_message || 'The build failed.'}
            <span className="block mt-1 text-red-200/80">
              This is usually the public OpenStreetMap service being busy, not your definition.
            </span>
          </Notice>
          <button
            type="button"
            onClick={() => rebuild.mutate()}
            disabled={rebuild.isPending}
            className={buttonSecondary}
          >
            <RefreshCw className="w-4 h-4" />
            Try again
          </button>
        </>
      )}

      {needsRebuild(layer) && (
        <>
          <Notice tone="warning">
            The definition was changed after this layer was built. The numbers below, and every
            score, still come from the old data.
          </Notice>
          <button
            type="button"
            onClick={() => rebuild.mutate()}
            disabled={rebuild.isPending}
            className={buttonSecondary}
          >
            <RefreshCw className="w-4 h-4" />
            Rebuild now
          </button>
        </>
      )}

      {built &&
        (layerStats ? (
          <StatsBlock stats={layerStats} layer={layer} />
        ) : statsLoading ? (
          <p className="flex items-center gap-2 text-sm text-gray-400">
            <Loader2 className="w-4 h-4 animate-spin" />
            Loading statistics …
          </p>
        ) : statsRequested ? (
          <p className="text-sm text-gray-400">
            {formatCount(layer.feature_count)} features. Detailed statistics are not available.
          </p>
        ) : (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm text-gray-400">{formatCount(layer.feature_count)} features.</p>
            <button
              type="button"
              onClick={() => setStatsFor(build)}
              title="Cells, coverage and the most frequent tag values. Counts as one query."
              className={buttonSecondary}
            >
              <BarChart3 className="w-4 h-4" />
              Show statistics
            </button>
          </div>
        ))}
    </div>
  )
}
