'use client'

import { use, useMemo, useState } from 'react'
import dynamic from 'next/dynamic'
import Link from 'next/link'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ArrowLeft,
  BarChart3,
  BookMarked,
  Loader2,
  MapPin,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react'
import {
  ExampleLayer,
  Layer,
  LayerAsset,
  LayerStats,
  assetApi,
  errorMessage,
  layerApi,
  profileApi,
  statsApi,
  topCellsApi,
  workspaceApi,
} from '@/lib/api'
import { sameTags } from '@/lib/layerDefinition'
import ExampleGuide from '@/components/examples/ExampleGuide'
import { useExamples, useSetUpExample } from '@/components/examples/SetUpExample'
import { isBuilding, needsRebuild } from '@/components/layers/BuildStatus'
import { applyQuestion, libraryState } from '@/lib/layerDefinition'
import {
  Card,
  Notice,
  ScoringSummary,
  StatusBadge,
  TagSummary,
  buttonPrimary,
  buttonQuiet,
  buttonSecondary,
  formatCount,
  formatPercent,
} from '@/components/layers/ui'

const MapView = dynamic(() => import('@/components/MapView'), { ssr: false })
const PotentialMap = dynamic(() => import('@/components/map/PotentialMap'), {
  ssr: false,
})

export default function StackPage(props: { params: Promise<{ id: string }> }) {
  const params = use(props.params)
  const queryClient = useQueryClient()
  const [error, setError] = useState<string | null>(null)
  const [statsRequested, setStatsRequested] = useState(false)

  const { data: stack, isLoading, error: stackError } = useQuery({
    queryKey: ['workspace', params.id],
    queryFn: () => workspaceApi.get(params.id),
  })
  const {
    data: layers,
    isLoading: layersLoading,
    dataUpdatedAt: layersCheckedAt,
  } = useQuery({
    queryKey: ['layers', params.id],
    queryFn: () => layerApi.list(params.id),
    refetchInterval: (query) => (query.state.data?.some(isBuilding) ? 2000 : false),
    staleTime: 0,
  })
  const { data: assets } = useQuery({ queryKey: ['assets'], queryFn: assetApi.list })
  // Statistics count as a query against the quota, so they load on request
  const {
    data: stats,
    isFetching: statsLoading,
    refetch: loadStats,
  } = useQuery({
    queryKey: ['stack-stats', params.id],
    queryFn: () => statsApi.get(params.id),
    enabled: statsRequested,
    staleTime: Infinity,
  })
  const showStats = () => (statsRequested ? loadStats() : setStatsRequested(true))

  // The account's copy of an example explains itself
  const { data: examples } = useExamples()
  const example = examples?.find((e) => e.workspace_id === params.id) ?? null
  const { data: profiles, isPending: profilesPending } = useQuery({
    queryKey: ['profiles', params.id],
    queryFn: () => profileApi.list(params.id),
    enabled: example !== null,
  })
  // The example's profile as the stack has it now; it may have been changed or deleted
  const profile = profiles?.find((p) => p.name === example?.profiles[0]?.name) ?? null
  const profileName = profile?.name
  // The best places count as a query too, so they load on request. They are dropped
  // when the page is left, since a layer may be changed in the meantime.
  const [bestRequested, setBestRequested] = useState(false)
  const {
    data: best,
    isFetching: bestFetching,
    error: bestError,
    refetch: loadBest,
  } = useQuery({
    queryKey: ['best-places', params.id, profileName],
    queryFn: () => topCellsApi.get(params.id, { profile: profileName, limit: 5 }),
    enabled: bestRequested && example !== null && !profilesPending,
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
  })
  const bestLoading = bestFetching || (bestRequested && profilesPending)
  const bestPoints = useMemo(
    () => best?.cells.map((cell) => [cell.lat, cell.lon] as [number, number]),
    [best]
  )
  const bestLabels = useMemo(() => best?.cells.map((_, index) => String(index + 1)), [best])

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['layers', params.id] })
    queryClient.invalidateQueries({ queryKey: ['workspace', params.id] })
    queryClient.invalidateQueries({ queryKey: ['assets'] })
  }
  const onError = (e: unknown) => setError(errorMessage(e))

  const remove = useMutation({
    mutationFn: (layerId: string) => layerApi.delete(params.id, layerId),
    onSuccess: refresh,
    onError,
  })
  const rebuild = useMutation({
    mutationFn: (layerId: string) => layerApi.reingest(params.id, layerId),
    onSuccess: refresh,
    onError,
  })
  const update = useMutation({
    mutationFn: ({ asset, layerId }: { asset: LayerAsset; layerId: string }) =>
      assetApi.applyToLayer(asset.id, params.id, layerId),
    onSuccess: refresh,
    onError,
  })
  const keep = useMutation({
    mutationFn: (layerId: string) => assetApi.fromLayer(params.id, layerId),
    onSuccess: refresh,
    onError,
  })
  // Asking for the example again builds its failed and stopped layers again. Should
  // the copy have been deleted meanwhile, it sets the example up anew and opens it.
  const retryExample = useSetUpExample()

  if (isLoading) {
    return (
      <div className="flex justify-center py-24">
        <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
      </div>
    )
  }
  if (stackError || !stack) {
    return <Notice tone="error">{errorMessage(stackError)}</Notice>
  }

  const hasArea = stack.center_lat != null && stack.center_lon != null && stack.radius_km != null
  const area = hasArea
    ? { lat: stack.center_lat as number, lon: stack.center_lon as number, radiusKm: stack.radius_km as number }
    : null
  // Builds that run, and builds that stopped with the API process
  const building = layers?.filter((l) => isBuilding(l) && !l.build_stopped).length ?? 0
  const stopped = layers?.filter((l) => l.build_stopped).length ?? 0
  const failed = layers?.filter((l) => l.status === 'failed').length ?? 0
  // Statistics leave out layers that are not built; with none built they would be empty
  const anyBuilt = layers?.some((l) => l.status === 'completed') ?? false
  const assetOf = (layerId: string) =>
    assets?.find((a) => a.uses.some((use) => use.layer_id === layerId)) ?? null
  const addHref = `/dashboard/layers?stack=${stack.id}`

  return (
    <div className="max-w-7xl mx-auto">
      <Link
        href="/dashboard/workspaces"
        className="inline-flex items-center gap-2 text-sm text-gray-400 hover:text-white mb-3"
      >
        <ArrowLeft className="w-4 h-4" />
        All stacks
      </Link>

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_22rem] gap-5 mb-6">
        <div className="min-w-0">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <h1 className="text-3xl font-bold text-white break-words min-w-0">{stack.name}</h1>
            <Link href={addHref} className={buttonPrimary}>
              <Plus className="w-4 h-4" />
              Add layer
            </Link>
          </div>
          {stack.description && <p className="text-gray-400 mt-2">{stack.description}</p>}
          <p className="text-sm text-gray-400 mt-2">
            {hasArea
              ? `Area: ${stack.radius_km} km around ${stack.center_lat?.toFixed(4)}, ${stack.center_lon?.toFixed(4)}`
              : 'No area: each layer has its own bounding box'}
            {stack.resolution != null && ` · grid: H3 resolution ${stack.resolution}`}
          </p>

          <div className="grid grid-cols-3 gap-3 mt-5">
            <Card className="px-4 py-3">
              <p className="text-2xl font-bold text-white tabular-nums">{layers?.length ?? 0}</p>
              <p className="text-xs text-gray-400">layers</p>
            </Card>
            <Card className="px-4 py-3">
              <p className="text-2xl font-bold text-white tabular-nums">
                {formatCount(layers?.reduce((sum, l) => sum + l.feature_count, 0) ?? 0)}
              </p>
              <p className="text-xs text-gray-400">features</p>
            </Card>
            <Card className="px-4 py-3">
              <p className="text-2xl font-bold text-white tabular-nums">
                {building > 0 ? building : stopped > 0 ? stopped : failed}
              </p>
              <p className="text-xs text-gray-400">
                {building > 0 ? 'building' : stopped > 0 ? 'builds stopped' : 'failed builds'}
              </p>
            </Card>
          </div>
        </div>
        {area && (
          <MapView area={area} points={bestPoints} pointLabels={bestLabels} className="h-52" />
        )}
      </div>

      {example && (
        <ExampleGuide
          example={example}
          layers={layers}
          layersCheckedAt={layersCheckedAt}
          profile={profile}
          stats={{ loading: statsLoading, shown: stats !== undefined }}
          best={{
            loading: bestLoading,
            data: best,
            error: bestError ? errorMessage(bestError) : null,
          }}
          retrying={retryExample.isPending}
          onShowStats={showStats}
          onShowBest={() => (bestRequested ? loadBest() : setBestRequested(true))}
          onRetry={() => retryExample.setUp(example.id, { onError })}
        />
      )}

      {error && (
        <div className="mb-4">
          <Notice tone="error">{error}</Notice>
        </div>
      )}

      <Card id="layers" className="p-5 scroll-mt-20 md:scroll-mt-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="text-lg font-semibold text-white">Layers</h2>
          {layers && layers.length > 0 && (
            <button
              type="button"
              onClick={showStats}
              disabled={statsLoading || !anyBuilt}
              title={
                anyBuilt
                  ? 'Feature counts, cells and coverage per layer. Counts as one query.'
                  : 'Available once a layer is built. Counts as one query.'
              }
              className={buttonSecondary}
            >
              {statsLoading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <BarChart3 className="w-4 h-4" />
              )}
              {stats ? 'Refresh statistics' : 'Show statistics'}
            </button>
          )}
        </div>

        {layersLoading ? (
          <div className="flex justify-center py-10">
            <Loader2 className="w-6 h-6 text-blue-500 animate-spin" />
          </div>
        ) : layers && layers.length > 0 ? (
          <ul className="space-y-3">
            {layers.map((layer) => (
              <LayerRow
                key={layer.id}
                layer={layer}
                stackName={stack.name}
                asset={assetOf(layer.id)}
                assetsLoaded={assets !== undefined}
                stats={stats?.layers.find((s) => s.layer_id === layer.id)}
                busy={remove.isPending || rebuild.isPending || update.isPending || keep.isPending}
                onRebuild={() => rebuild.mutate(layer.id)}
                onDelete={() => {
                  if (confirm(`Delete the layer “${layer.name}” and its data from this stack?`)) {
                    remove.mutate(layer.id)
                  }
                }}
                onUpdate={(asset) => update.mutate({ asset, layerId: layer.id })}
                onKeep={() => keep.mutate(layer.id)}
                exampleLayer={example?.layers.find((l) => sameTags(l.tags, layer.tags)) ?? null}
                profileWeight={profile ? (profile.weights[layer.id] ?? 0) : null}
                profileName={profile?.name ?? null}
              />
            ))}
          </ul>
        ) : (
          <div className="text-center py-12">
            <MapPin className="w-12 h-12 text-gray-600 mx-auto mb-3" />
            <h3 className="text-base font-semibold text-gray-300 mb-1">No layers yet</h3>
            <p className="text-sm text-gray-400 mb-5">
              Pick layers from the library or define your own to give this area its context.
            </p>
            <Link href={addHref} className={buttonPrimary}>
              <Plus className="w-4 h-4" />
              Add layer
            </Link>
          </div>
        )}
      </Card>

      {hasArea && (
        <section className="mt-6">
          <PotentialMap workspaceId={params.id} area={area} />
        </section>
      )}
    </div>
  )
}

function LayerRow({
  layer,
  stackName,
  asset,
  assetsLoaded,
  stats,
  busy,
  onRebuild,
  onDelete,
  onUpdate,
  onKeep,
  exampleLayer = null,
  profileWeight = null,
  profileName = null,
}: {
  layer: Layer
  stackName: string
  asset: LayerAsset | null
  assetsLoaded: boolean
  stats?: LayerStats
  busy: boolean
  onRebuild: () => void
  onDelete: () => void
  onUpdate: (asset: LayerAsset) => void
  onKeep: () => void
  /** The example layer this layer was made from, on the stack of an example. */
  exampleLayer?: ExampleLayer | null
  /** The layer's weight in the example's profile; 0 when the profile leaves it out. */
  profileWeight?: number | null
  profileName?: string | null
}) {
  const editHref = `/dashboard/layers/edit?workspace=${layer.workspace_id}&layer=${layer.id}`
  const use = asset?.uses.find((u) => u.layer_id === layer.id)
  const state = asset && use ? libraryState(asset, use) : 'current'
  const upload = layer.layer_type === 'upload'

  return (
    <li className="rounded-lg bg-gray-900/60 border border-gray-700 p-4" data-layer={layer.name}>
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
        <div className="min-w-0 flex-1 basis-64">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href={editHref}
              className="text-base font-semibold text-white hover:text-blue-300 break-words min-w-0"
            >
              {layer.name}
            </Link>
            <StatusBadge status={layer.status} stopped={layer.build_stopped} />
            {needsRebuild(layer) && (
              <span className="px-2 py-0.5 rounded-full text-xs font-medium text-amber-200 bg-amber-500/15">
                definition changed, data is old
              </span>
            )}
          </div>
          <div className="mt-2">
            <TagSummary tags={layer.tags} />
          </div>
          <div className="mt-2">
            <ScoringSummary definition={layer} />
          </div>
          {(exampleLayer || profileName) && (
            <p className="mt-2 text-sm text-gray-300 leading-snug">
              {exampleLayer?.role}
              {profileName && profileWeight !== null && (
                <span className="text-gray-400">
                  {exampleLayer ? ' ' : ''}
                  {profileWeight === 0
                    ? `Not in the profile ${profileName}, so the best places leave it out.`
                    : `Weight ${profileWeight} in the profile ${profileName}; the best places use it instead of the layer's own weight.`}
                </span>
              )}
            </p>
          )}
        </div>

        <div className="flex items-center gap-1 flex-shrink-0">
          <Link href={editHref} className={buttonQuiet} title="Edit this layer">
            <Pencil className="w-4 h-4" />
            Edit
          </Link>
          {/* Not while a build runs; a stopped build can be started again */}
          {!upload && (!isBuilding(layer) || layer.build_stopped) && (
            <button
              type="button"
              onClick={onRebuild}
              disabled={busy}
              title="Load the data again from OpenStreetMap"
              className={buttonQuiet}
            >
              <RefreshCw className="w-4 h-4" />
              Rebuild
            </button>
          )}
          <button
            type="button"
            onClick={onDelete}
            disabled={busy}
            aria-label={`Delete ${layer.name}`}
            title="Delete this layer"
            className={`${buttonQuiet} hover:text-red-300`}
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-3 pt-3 border-t border-gray-800 text-xs text-gray-400">
        <span className="text-gray-200 tabular-nums">{formatCount(layer.feature_count)} features</span>
        {stats && (
          <span
            className="tabular-nums"
            title="Counted over the box the layer was loaded for; for a stack with an area, that is the area plus a 2 km margin."
          >
            in {formatCount(stats.cells_with_features)} of {formatCount(stats.cells_in_area)} cells ·
            coverage {formatPercent(stats.coverage)} of the loaded box
          </span>
        )}
        {stats && stats.top_values.length > 0 && (
          <span className="font-mono truncate max-w-full">
            {stats.top_values
              .slice(0, 3)
              .map((v) => `${v.tag} ${formatCount(v.count)}`)
              .join(' · ')}
          </span>
        )}
        <span className="ml-auto flex items-center gap-2">
          {asset && use ? (
            <>
              <Link href={`/dashboard/layers/edit?asset=${asset.id}`} className="hover:text-white">
                <BookMarked className="inline w-3.5 h-3.5 mr-1 -mt-0.5" />
                {asset.name}
              </Link>
              {state !== 'current' && (
                <button
                  type="button"
                  onClick={() => {
                    if (confirm(applyQuestion(state, asset.name, layer.name, stackName))) {
                      onUpdate(asset)
                    }
                  }}
                  disabled={busy}
                  title={
                    state === 'outdated'
                      ? 'The library definition changed after this layer was built or last updated. Updating applies it; if the tags or the size tag differ, the layer is rebuilt.'
                      : 'This layer was changed in this stack. Resetting applies the library definition and drops those changes; if the tags or the size tag differ, the layer is rebuilt.'
                  }
                  className="font-medium text-amber-200 underline hover:text-white"
                >
                  {state === 'outdated' ? 'out of date · update' : 'differs from library · reset'}
                </button>
              )}
            </>
          ) : (
            assetsLoaded &&
            !upload && (
              <button
                type="button"
                onClick={onKeep}
                disabled={busy}
                title="Keep this definition in the layer library, to reuse it in other stacks"
                className="hover:text-white underline"
              >
                not in library · keep
              </button>
            )
          )}
        </span>
      </div>

      {layer.status === 'failed' && layer.error_message && (
        <div className="mt-3">
          <Notice tone="error">{layer.error_message}</Notice>
        </div>
      )}
    </li>
  )
}
