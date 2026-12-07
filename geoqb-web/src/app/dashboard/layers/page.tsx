'use client'

import { Suspense, useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Hammer, Loader2, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import {
  CatalogEntry,
  LayerAsset,
  LayerDefinition,
  assetApi,
  errorMessage,
  workspaceApi,
} from '@/lib/api'
import { libraryState, sameDefinition } from '@/lib/layerDefinition'
import CatalogBrowser, { TopicChips } from '@/components/layers/CatalogBrowser'
import {
  Card,
  Notice,
  ScoringSummary,
  TagSummary,
  buttonPrimary,
  buttonQuiet,
  buttonSecondary,
  inputClass,
} from '@/components/layers/ui'

function matches(asset: LayerAsset, needle: string, topic: string): boolean {
  if (topic && (asset.topic ?? '').toLowerCase() !== topic) return false
  if (!needle) return true
  const haystack = [
    asset.name,
    asset.description ?? '',
    asset.topic ?? '',
    ...Object.entries(asset.tags).flat(),
  ]
    .join(' ')
    .toLowerCase()
  return haystack.includes(needle)
}

function Library() {
  const router = useRouter()
  const params = useSearchParams()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [topic, setTopic] = useState('')
  const [stackId, setStackId] = useState(params.get('stack') ?? '')
  const [error, setError] = useState<string | null>(null)

  const { data: stacks } = useQuery({ queryKey: ['workspaces'], queryFn: workspaceApi.list })
  const { data: assets, isLoading } = useQuery({ queryKey: ['assets'], queryFn: assetApi.list })
  const stack = stacks?.find((s) => s.id === stackId) ?? null
  const stackHasArea = stack?.center_lat != null

  const editHref = (query: string) =>
    `/dashboard/layers/edit?${query}${stackId ? `&stack=${stackId}` : ''}`

  const remove = useMutation({
    mutationFn: assetApi.delete,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['assets'] }),
    onError: (e) => setError(errorMessage(e)),
  })

  // Build in the chosen stack, then go there to watch it
  const build = useMutation({
    mutationFn: async (source: { asset?: LayerAsset; entry?: CatalogEntry }) => {
      let asset = source.asset
      if (!asset && source.entry) {
        const entry = source.entry
        const definition: LayerDefinition = {
          tags: entry.tags,
          polarity: entry.polarity,
          weight: 1,
          reach_m: entry.reach_m,
          max_count: entry.max_count,
          value_tag: entry.value_tag,
        }
        // An unchanged copy of the catalog entry is reused, not duplicated. A copy that was
        // adapted keeps its catalog_id, so the whole definition has to match.
        asset =
          assets?.find((a) => a.catalog_id === entry.id && sameDefinition(a, definition)) ??
          (await assetApi.create({
            name: entry.label,
            description: null,
            topic: entry.topic,
            ...definition,
            catalog_id: entry.id,
          }))
      }
      await assetApi.addToStack((asset as LayerAsset).id, stackId)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] })
      queryClient.invalidateQueries({ queryKey: ['layers', stackId] })
      queryClient.invalidateQueries({ queryKey: ['workspaces'] })
      router.push(`/dashboard/workspaces/${stackId}`)
    },
    onError: (e) => setError(errorMessage(e)),
  })

  const needle = search.trim().toLowerCase()
  const shown = (assets ?? []).filter((asset) => matches(asset, needle, topic))
  const topics = Array.from(
    new Set((assets ?? []).map((a) => (a.topic ?? '').toLowerCase()).filter(Boolean))
  ).sort()

  return (
    <div className="max-w-7xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 mb-6">
        <div>
          <h1 className="text-3xl font-bold text-white mb-2">Layer library</h1>
          <p className="text-gray-400 max-w-2xl">
            A layer is a definition: which places to load from OpenStreetMap and how they count in a
            score. Keep definitions here and build them in any stack.
          </p>
        </div>
        <Link href={editHref('new=1')} className={`${buttonPrimary} flex-shrink-0`}>
          <Plus className="w-4 h-4" />
          New layer
        </Link>
      </div>

      <Card className="p-4 mb-6">
        <div className="grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_18rem] gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search your layers and the catalog (the catalog also in German: bibliothek, lärm …)"
              aria-label="Search layers"
              className={`${inputClass} pl-9`}
            />
          </div>
          <select
            value={stackId}
            onChange={(e) => setStackId(e.target.value)}
            aria-label="Stack to build in"
            className={inputClass}
          >
            <option value="">Build in: choose a stack …</option>
            {stacks?.map((s) => (
              <option key={s.id} value={s.id}>
                Build in: {s.name}
              </option>
            ))}
          </select>
        </div>
        {stack && !stackHasArea && (
          <p className="text-sm text-amber-200 mt-2">
            “{stack.name}” has no area, so layers cannot be built in it from here.
          </p>
        )}
      </Card>

      {error && (
        <div className="mb-6">
          <Notice tone="error">{error}</Notice>
        </div>
      )}

      <section className="mb-10" aria-labelledby="my-layers">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <h2 id="my-layers" className="text-lg font-semibold text-white">
            My layers{assets ? ` (${assets.length})` : ''}
          </h2>
          {topics.length > 0 && <TopicChips topics={topics} value={topic} onChange={setTopic} />}
        </div>

        {isLoading ? (
          <div className="flex justify-center py-8">
            <Loader2 className="w-6 h-6 text-blue-400 animate-spin" />
          </div>
        ) : assets && assets.length === 0 ? (
          <Card className="p-6 text-center">
            <p className="text-gray-300 mb-1">Nothing saved yet.</p>
            <p className="text-sm text-gray-400">
              Take an entry from the catalog below and adapt it, or start a new layer with your own
              tags.
            </p>
          </Card>
        ) : shown.length === 0 ? (
          <p className="text-sm text-gray-400">None of your layers match this search.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {shown.map((asset) => {
              const states = asset.uses.map((use) => libraryState(asset, use))
              const outdated = states.filter((state) => state === 'outdated').length
              const local = states.filter((state) => state === 'local').length
              const inStack = asset.uses.some((use) => use.workspace_id === stackId)
              return (
                <Card key={asset.id} className="p-4 flex flex-col gap-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <Link
                      href={editHref(`asset=${asset.id}`)}
                      className="text-base font-semibold text-white hover:text-blue-300 leading-snug break-words min-w-0"
                    >
                      {asset.name}
                    </Link>
                    <span className="flex-shrink-0 text-[11px] uppercase tracking-wide text-gray-400 pt-1">
                      {asset.topic ?? 'no topic'} · v{asset.version}
                    </span>
                  </div>
                  {asset.description && (
                    <p className="text-sm text-gray-400 line-clamp-2">{asset.description}</p>
                  )}
                  <TagSummary tags={asset.tags} />
                  <ScoringSummary definition={asset} />
                  <p className="text-xs text-gray-400">
                    {asset.uses.length === 0
                      ? 'Not built in any stack yet'
                      : `Built in: ${Array.from(new Set(asset.uses.map((u) => u.workspace_name))).join(', ')}`}
                    {outdated > 0 && (
                      <span
                        className="text-amber-200"
                        title="Built from an older version of this definition"
                      >
                        {' '}
                        · {outdated} out of date
                      </span>
                    )}
                    {local > 0 && (
                      <span
                        className="text-amber-200"
                        title="Changed in the stack after it was built from this definition"
                      >
                        {' '}
                        · {local} {local === 1 ? 'differs' : 'differ'} from library
                      </span>
                    )}
                  </p>
                  <div className="flex flex-wrap items-center gap-2 mt-auto pt-1">
                    <Link href={editHref(`asset=${asset.id}`)} className={buttonSecondary}>
                      <Pencil className="w-4 h-4" />
                      Edit
                    </Link>
                    {stack && stackHasArea && !inStack && (
                      <button
                        type="button"
                        onClick={() => build.mutate({ asset })}
                        disabled={build.isPending}
                        className={buttonPrimary}
                      >
                        <Hammer className="w-4 h-4" />
                        Build in stack
                      </button>
                    )}
                    {inStack && <span className="text-xs text-green-300">in this stack</span>}
                    <button
                      type="button"
                      aria-label={`Delete ${asset.name}`}
                      title="Remove from the library. Layers built from it stay."
                      onClick={() => {
                        if (
                          confirm(
                            `Remove “${asset.name}” from the library? Layers already built from it stay in their stacks.`
                          )
                        ) {
                          remove.mutate(asset.id)
                        }
                      }}
                      className={`${buttonQuiet} ml-auto hover:text-red-300`}
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </Card>
              )
            })}
          </div>
        )}
      </section>

      <section aria-labelledby="catalog">
        <h2 id="catalog" className="text-lg font-semibold text-white">
          Catalog
        </h2>
        <p className="text-sm text-gray-400 mb-3">
          Ready-made definitions that come with GeoQB. Adapt one to make it yours, or build it as
          it is.
        </p>
        <CatalogBrowser
          search={search}
          topic={topic}
          onTopic={topics.length === 0 ? setTopic : undefined}
          actions={(entry) => (
            <>
              <Link href={editHref(`catalog=${entry.id}`)} className={buttonSecondary}>
                <Pencil className="w-4 h-4" />
                Adapt
              </Link>
              {stack && stackHasArea && (
                <button
                  type="button"
                  onClick={() => build.mutate({ entry })}
                  disabled={build.isPending}
                  className={buttonSecondary}
                >
                  <Hammer className="w-4 h-4" />
                  Build as is
                </button>
              )}
            </>
          )}
        />
      </section>
    </div>
  )
}

export default function LayerLibraryPage() {
  return (
    <Suspense fallback={null}>
      <Library />
    </Suspense>
  )
}
