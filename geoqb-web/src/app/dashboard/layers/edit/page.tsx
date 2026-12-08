'use client'

import { Suspense, useEffect, useMemo, useRef, useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, BookMarked, Hammer, Loader2, RefreshCw, Save } from 'lucide-react'
import {
  CatalogEntry,
  Layer,
  LayerAsset,
  LayerAssetUse,
  LayerDefinition,
  Workspace,
  assetApi,
  catalogApi,
  errorMessage,
  layerApi,
  workspaceApi,
} from '@/lib/api'
import {
  COMMON_VALUE_TAGS,
  LIMITS,
  LibraryState,
  TagRow,
  applyQuestion,
  describeTags,
  libraryState,
  loadsDifferentData,
  newRow,
  rowsFromTags,
  sameDefinition,
  tagProblems,
  tagsFromRows,
  valueTagProblem,
} from '@/lib/layerDefinition'
import BuildStatus from '@/components/layers/BuildStatus'
import CatalogBrowser from '@/components/layers/CatalogBrowser'
import PreviewPanel from '@/components/layers/PreviewPanel'
import ScoringFields, { scoringProblems } from '@/components/layers/ScoringFields'
import TagEditor from '@/components/layers/TagEditor'
import {
  Card,
  Field,
  Notice,
  Section,
  StatusBadge,
  buttonPrimary,
  buttonQuiet,
  buttonSecondary,
  formatCount,
  inputClass,
} from '@/components/layers/ui'

const TOPICS = ['learning', 'meeting', 'transport', 'services', 'environment', 'leisure', 'demand']

interface FormState {
  name: string
  description: string
  topic: string
  rows: TagRow[]
  valueTag: string
  polarity: 'positive' | 'negative'
  weight: string
  reach: string
  /** The definition has no reach of its own; a score uses the reach given in the query. */
  reachFromQuery: boolean
  maxCount: number
  catalogId: string | null
}

const EMPTY: FormState = {
  name: '',
  description: '',
  topic: '',
  rows: [],
  valueTag: '',
  polarity: 'positive',
  weight: '1',
  reach: String(LIMITS.defaultReach),
  reachFromQuery: false,
  maxCount: 3,
  catalogId: null,
}

function formFromDefinition(
  definition: Omit<LayerDefinition, 'weight'> & { weight?: number },
  rest: Partial<FormState>
): FormState {
  return {
    ...EMPTY,
    rows: rowsFromTags(definition.tags),
    valueTag: definition.value_tag ?? '',
    polarity: definition.polarity,
    weight: String(definition.weight ?? 1),
    // A missing reach stays missing until the user sets one
    reach: String(definition.reach_m ?? LIMITS.defaultReach),
    reachFromQuery: definition.reach_m == null,
    maxCount: definition.max_count,
    ...rest,
  }
}

function definitionOf(form: FormState): LayerDefinition {
  return {
    tags: tagsFromRows(form.rows),
    polarity: form.polarity,
    weight: Number(form.weight),
    reach_m: form.reachFromQuery ? null : Number(form.reach),
    max_count: form.maxCount,
    value_tag: form.valueTag.trim() || null,
  }
}

/** What the form would save: everything it holds, without the row ids. */
function payloadOf(form: FormState) {
  return {
    name: form.name.trim(),
    description: form.description.trim() || null,
    topic: form.topic.trim() || null,
    ...definitionOf(form),
  }
}

type Payload = ReturnType<typeof payloadOf>

/** The fields that differ from the last saved state, so that a save sends only those. */
function changedFields(before: Payload | null, after: Payload): Partial<Payload> {
  const changes: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(after)) {
    if (!before || JSON.stringify(before[key as keyof Payload]) !== JSON.stringify(value)) {
      changes[key] = value
    }
  }
  return changes as Partial<Payload>
}

function stackArea(stack: Workspace): string {
  if (stack.center_lat == null || stack.radius_km == null) return 'no area'
  return `${stack.radius_km} km around ${stack.center_lat.toFixed(3)}, ${stack.center_lon?.toFixed(3)}${
    stack.resolution != null ? ` · H3 res ${stack.resolution}` : ''
  }`
}

function Editor() {
  const router = useRouter()
  const params = useSearchParams()
  const queryClient = useQueryClient()

  const assetId = params.get('asset')
  const catalogId = params.get('catalog')
  const layerId = params.get('layer')
  const layerWorkspaceId = params.get('workspace')
  const layerMode = Boolean(layerId && layerWorkspaceId)

  const [form, setForm] = useState<FormState>(() => ({ ...EMPTY, rows: [newRow()] }))
  // The form as last loaded or saved; null for something new
  const [saved, setSaved] = useState<Payload | null>(null)
  const [ready, setReady] = useState(!assetId && !catalogId && !layerMode)
  const initialisedFor = useRef('')
  const [showCatalog, setShowCatalog] = useState(!assetId && !catalogId && !layerMode)
  const [catalogSearch, setCatalogSearch] = useState('')
  const [catalogTopic, setCatalogTopic] = useState('')
  const [startedFrom, setStartedFrom] = useState<string | null>(null)

  const [stackId, setStackId] = useState<string>(layerWorkspaceId ?? params.get('stack') ?? '')
  const [watched, setWatched] = useState<{ workspaceId: string; layerId: string } | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [submitted, setSubmitted] = useState(false)

  const { data: stacks } = useQuery({ queryKey: ['workspaces'], queryFn: workspaceApi.list })
  const { data: asset, error: assetError } = useQuery({
    queryKey: ['asset', assetId],
    queryFn: () => assetApi.get(assetId as string),
    enabled: Boolean(assetId) && !layerMode,
  })
  const { data: layer, error: layerError } = useQuery({
    queryKey: ['layer', layerWorkspaceId, layerId],
    queryFn: () => layerApi.get(layerWorkspaceId as string, layerId as string),
    enabled: layerMode,
  })
  const { data: catalog } = useQuery({
    queryKey: ['catalog', '', ''],
    queryFn: () => catalogApi.search(),
    enabled: Boolean(catalogId) && !assetId && !layerMode,
  })
  const { data: assets } = useQuery({
    queryKey: ['assets'],
    queryFn: assetApi.list,
    enabled: layerMode,
  })

  const stack = stacks?.find((s) => s.id === stackId) ?? null
  const linkedAsset = layerMode
    ? assets?.find((a) => a.uses.some((use) => use.layer_id === layerId)) ?? null
    : null
  const isUpload = layerMode && layer?.layer_type === 'upload'

  // Preselect the only stack there is
  if (!stackId && stacks && stacks.length === 1) setStackId(stacks[0].id)

  const startFromEntry = (entry: CatalogEntry) => {
    setForm((current) =>
      formFromDefinition(entry, {
        name: entry.label,
        topic: entry.topic,
        description: current.description,
        catalogId: entry.id,
      })
    )
    setStartedFrom(entry.label)
    setShowCatalog(false)
  }

  // Fill the form once per thing being edited
  useEffect(() => {
    if (layerMode && layer && initialisedFor.current !== `layer:${layer.id}`) {
      initialisedFor.current = `layer:${layer.id}`
      const next = formFromDefinition(layer, { name: layer.name })
      setForm(next)
      setSaved(payloadOf(next))
      setReady(true)
    } else if (!layerMode && asset && initialisedFor.current !== `asset:${asset.id}`) {
      initialisedFor.current = `asset:${asset.id}`
      const next = formFromDefinition(asset, {
        name: asset.name,
        description: asset.description ?? '',
        topic: asset.topic ?? '',
        catalogId: asset.catalog_id,
      })
      setForm(next)
      setSaved(payloadOf(next))
      setReady(true)
    } else if (!layerMode && !assetId && catalogId && catalog && !initialisedFor.current) {
      initialisedFor.current = `catalog:${catalogId}`
      const entry = catalog.entries.find((e) => e.id === catalogId)
      if (entry) {
        // eslint-disable-next-line react-hooks/set-state-in-effect -- runs once per catalog entry
        setForm(formFromDefinition(entry, { name: entry.label, topic: entry.topic, catalogId }))
        setStartedFrom(entry.label)
      } else {
        setShowCatalog(true)
      }
      setReady(true)
    }
  }, [layerMode, layer, asset, assetId, catalogId, catalog])

  const definition = useMemo(() => definitionOf(form), [form])
  const rowProblems = useMemo(() => (isUpload ? {} : tagProblems(form.rows)), [form.rows, isUpload])
  const valueTagError = valueTagProblem(form.valueTag.trim())
  const scoringErrors = scoringProblems(form)
  const nameError = !form.name.trim()
    ? 'Give the layer a name.'
    : form.name.trim().length > 255
      ? 'The name may be at most 255 characters.'
      : null
  const tagsValid = Object.keys(rowProblems).length === 0 && !valueTagError
  const valid = tagsValid && Object.keys(scoringErrors).length === 0 && !nameError
  const dirty = saved === null || JSON.stringify(payloadOf(form)) !== JSON.stringify(saved)
  // Same test as the API's: only a change to these fields raises the version of a library
  // definition. Name, description and topic do not.
  const definitionChanged = saved !== null && !sameDefinition(definition, saved)

  // A message about the form is out of date as soon as the form changes
  const [messagesFor, setMessagesFor] = useState(form)
  if (messagesFor !== form) {
    setMessagesFor(form)
    setActionError(null)
    setMessage(null)
  }

  useEffect(() => {
    if (!dirty || saved === null) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty, saved])

  const run = async (label: string, action: () => Promise<void>) => {
    setSubmitted(true)
    if (!valid) {
      setActionError('Some settings need fixing first; they are marked in the form.')
      return
    }
    setBusy(label)
    setActionError(null)
    setMessage(null)
    try {
      await action()
    } catch (e) {
      setActionError(errorMessage(e))
    } finally {
      setBusy(null)
    }
  }

  // --- Library layer -------------------------------------------------------

  const saveAsset = async (): Promise<LayerAsset> => {
    const payload = payloadOf(form)
    // Only what changed, so that an edited description does not touch the definition
    const result = assetId
      ? await assetApi.update(assetId, changedFields(saved, payload))
      : await assetApi.create({ ...payload, catalog_id: form.catalogId })
    queryClient.setQueryData(['asset', result.id], result)
    queryClient.invalidateQueries({ queryKey: ['assets'] })
    setSaved(payload)
    if (!assetId) {
      initialisedFor.current = `asset:${result.id}`
      router.replace(
        `/dashboard/layers/edit?asset=${result.id}${stackId ? `&stack=${stackId}` : ''}`
      )
    }
    return result
  }

  const alreadyInStack =
    Boolean(asset?.uses.some((use) => use.workspace_id === stackId)) ||
    (watched !== null && watched.workspaceId === stackId)

  const saveAndBuild = () =>
    run('build', async () => {
      // A saved definition without changes is built as it is, without an empty PATCH
      const result = assetId && asset && !dirty ? asset : await saveAsset()
      const created = await assetApi.addToStack(result.id, stackId)
      setWatched({ workspaceId: stackId, layerId: created.id })
      queryClient.invalidateQueries({ queryKey: ['asset', result.id] })
      queryClient.invalidateQueries({ queryKey: ['layers', stackId] })
      queryClient.invalidateQueries({ queryKey: ['workspaces'] })
    })

  const applyToUse = (use: LayerAssetUse, state: Exclude<LibraryState, 'current'>) => {
    const question = applyQuestion(state, form.name.trim(), use.layer_name, use.workspace_name)
    if (!confirm(dirty ? `${question}\n\nYour unsaved changes are saved first.` : question)) {
      return
    }
    const { workspace_id: workspaceId, layer_id: useLayerId } = use
    return run(`apply:${useLayerId}`, async () => {
      const result = dirty ? await saveAsset() : (asset as LayerAsset)
      const updated = await assetApi.applyToLayer(result.id, workspaceId, useLayerId)
      queryClient.setQueryData(['layer', workspaceId, useLayerId], updated)
      setWatched({ workspaceId, layerId: useLayerId })
      queryClient.invalidateQueries({ queryKey: ['asset', result.id] })
    })
  }

  // --- Layer of a stack ----------------------------------------------------

  const dataChanged =
    layerMode && layer && !isUpload ? loadsDifferentData(definition, layer) : false

  const saveLayer = () =>
    run('layer', async () => {
      const current = layer as Layer
      const payload = payloadOf(form)
      // Only what changed. A layer has no description or topic, an uploaded one no tags.
      const changes = changedFields(saved, payload)
      delete changes.description
      delete changes.topic
      if (isUpload) {
        delete changes.tags
        delete changes.value_tag
      }
      let updated = await layerApi.update(current.workspace_id, current.id, changes)
      // After a change the API can no longer tell that the layer's build had stopped (it
      // compares the time of the last change with its start), so start the build now.
      if (dataChanged || current.build_stopped) {
        updated = await layerApi.reingest(current.workspace_id, current.id)
      }
      queryClient.setQueryData(['layer', current.workspace_id, current.id], updated)
      queryClient.invalidateQueries({ queryKey: ['layers', current.workspace_id] })
      queryClient.invalidateQueries({ queryKey: ['assets'] })
      setSaved(payload)
      setMessage(
        dataChanged
          ? 'Saved. The layer is being built again with the new definition.'
          : current.build_stopped
            ? 'Saved. Its build had stopped, so the layer is being built again.'
            : 'Saved. The new settings apply to the next score.'
      )
    })

  const keepInLibrary = () =>
    run('library', async () => {
      const current = layer as Layer
      const created = await assetApi.fromLayer(current.workspace_id, current.id)
      queryClient.invalidateQueries({ queryKey: ['assets'] })
      setMessage(`“${created.name}” is now in your layer library and can be added to other stacks.`)
    })

  // --- Render --------------------------------------------------------------

  const loadError = assetError || layerError
  if (loadError) {
    return (
      <div className="max-w-3xl mx-auto space-y-4">
        <Notice tone="error">{errorMessage(loadError)}</Notice>
        <Link href="/dashboard/layers" className={buttonSecondary}>
          Back to the layer library
        </Link>
      </div>
    )
  }
  if (!ready) {
    return (
      <div className="flex justify-center py-24">
        <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
      </div>
    )
  }

  const show = (error: string | null | undefined) => (submitted || saved !== null ? error : null)
  const backHref = layerMode ? `/dashboard/workspaces/${layerWorkspaceId}` : '/dashboard/layers'
  const title = layerMode
    ? `Edit layer${layer ? `: ${layer.name}` : ''}`
    : assetId
      ? 'Edit library layer'
      : 'New layer'

  return (
    <div className="max-w-7xl mx-auto">
      <Link href={backHref} className="inline-flex items-center gap-2 text-sm text-gray-400 hover:text-white mb-3">
        <ArrowLeft className="w-4 h-4" />
        {layerMode ? `Back to ${stack?.name ?? 'the stack'}` : 'Back to the layer library'}
      </Link>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 mb-5">
        <h1 className="text-2xl font-bold text-white break-words min-w-0">{title}</h1>
        <p className="text-sm text-gray-400">
          {layerMode
            ? `A layer of the stack “${stack?.name ?? '…'}”. Changes here stay in this stack.`
            : asset
              ? `Version ${asset.version} · in your library · used in ${asset.uses.length} ${
                  asset.uses.length === 1 ? 'stack layer' : 'stack layers'
                }`
              : 'A definition you can reuse in any stack.'}
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_27rem] gap-5 items-start">
        {/* ---------------- The definition ---------------- */}
        <div className="space-y-5 min-w-0">
          {!layerMode && !assetId && (
            <Card className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-white">Start from the catalog</h2>
                  <p className="text-sm text-gray-400 mt-0.5">
                    {startedFrom
                      ? `Started from “${startedFrom}”. Everything below can be changed.`
                      : 'Ready-made definitions by topic, or skip this and enter your own tags below.'}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setShowCatalog(!showCatalog)}
                  className={buttonSecondary}
                >
                  {showCatalog ? 'Hide catalog' : startedFrom ? 'Choose another' : 'Show catalog'}
                </button>
              </div>
              {showCatalog && (
                <div className="mt-4">
                  <CatalogBrowser
                    compact
                    search={catalogSearch}
                    topic={catalogTopic}
                    onSearch={setCatalogSearch}
                    onTopic={setCatalogTopic}
                    actions={(entry) => (
                      <button type="button" onClick={() => startFromEntry(entry)} className={buttonSecondary}>
                        Use as starting point
                      </button>
                    )}
                  />
                </div>
              )}
            </Card>
          )}

          <Section
            step={1}
            title="What it is"
            subtitle={
              layerMode
                ? 'The name appears in score breakdowns and reports of this stack.'
                : 'Name and describe the layer so that others, and you in three months, know what it stands for.'
            }
          >
            <div className="space-y-4">
              <Field label="Name" error={show(nameError)}>
                <input
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="e.g. Places to learn together"
                  aria-label="Name"
                  className={inputClass}
                />
              </Field>
              {!layerMode && (
                <>
                  <Field
                    label="Description"
                    help="What question does this layer help with, and what does it deliberately leave out?"
                  >
                    <textarea
                      value={form.description}
                      onChange={(e) => setForm({ ...form, description: e.target.value })}
                      rows={2}
                      maxLength={2000}
                      aria-label="Description"
                      placeholder="e.g. Public places where groups can meet and learn without having to buy something."
                      className={inputClass}
                    />
                  </Field>
                  <Field label="Topic" help="Groups the layer in the library. Pick one or type your own.">
                    <input
                      list="layer-topics"
                      value={form.topic}
                      onChange={(e) => setForm({ ...form, topic: e.target.value })}
                      maxLength={64}
                      aria-label="Topic"
                      placeholder="e.g. learning"
                      className={`${inputClass} max-w-xs`}
                    />
                    <datalist id="layer-topics">
                      {TOPICS.map((topic) => (
                        <option key={topic} value={topic} />
                      ))}
                    </datalist>
                  </Field>
                </>
              )}
              {layerMode && linkedAsset && (
                <Notice>
                  Made from the library layer{' '}
                  <Link href={`/dashboard/layers/edit?asset=${linkedAsset.id}`} className="underline">
                    {linkedAsset.name}
                  </Link>
                  . What you change here applies to this stack only. To change it wherever it is
                  used, edit the library layer and apply it to its stacks.
                </Notice>
              )}
            </div>
          </Section>

          {isUpload ? (
            <Section step={2} title="What gets loaded">
              <Notice>
                This layer holds uploaded data, not OpenStreetMap features, so it has no tags. To
                change its data, upload it again through the API.
              </Notice>
            </Section>
          ) : (
            <Section
              step={2}
              title="What gets loaded"
              subtitle="OpenStreetMap describes every place with tags: a key and a value, such as amenity = library. The layer loads every matching place in the stack's area and at least 2 km around it."
            >
              <div className="space-y-5">
                <div>
                  <p className="text-sm text-gray-400 mb-3 leading-snug">
                    Several values in one tag mean “any of these”. Several tags also mean “any of
                    these”: a place is loaded when it matches one of them. Tags cannot be combined
                    with “and”.
                  </p>
                  <TagEditor
                    rows={form.rows}
                    problems={submitted || saved !== null ? rowProblems : withoutEmptyHint(rowProblems)}
                    onChange={(rows) => setForm({ ...form, rows })}
                  />
                  {tagsValid && Object.keys(definition.tags).length > 0 && (
                    <p className="text-sm text-gray-300 mt-3" data-testid="tag-sentence">
                      Loads every place where <span className="text-white">{describeTags(definition.tags)}</span>.
                    </p>
                  )}
                </div>

                <Field
                  label="Size of a place (optional)"
                  help="Normally every place counts as 1. If a tag holds a number that says how big a place is, name it here and that number becomes the place's value: capacity for supply (beds, seats), floors as a rough stand-in for residents. Only the supply-and-demand and Huff analyses use it; the potential score ignores it. Places without the tag count as 1."
                  error={valueTagError}
                >
                  <input
                    list="value-tags"
                    value={form.valueTag}
                    onChange={(e) => setForm({ ...form, valueTag: e.target.value })}
                    aria-label="Value tag"
                    placeholder="none: every place counts as 1"
                    className={`${inputClass} max-w-xs font-mono placeholder:font-sans`}
                  />
                  <datalist id="value-tags">
                    {COMMON_VALUE_TAGS.map((tag) => (
                      <option key={tag} value={tag} />
                    ))}
                  </datalist>
                </Field>
              </div>
            </Section>
          )}

          <Section
            step={3}
            title="How it counts in a score"
            subtitle="The potential score of a location adds up what its surroundings offer, layer by layer. These settings decide how this layer enters that sum. They can be changed at any time without loading data again."
          >
            <ScoringFields
              values={form}
              onChange={(values) => setForm({ ...form, ...values })}
              canUseQueryReach={layerMode ? layer?.reach_m === null : asset?.reach_m === null}
            />
          </Section>
        </div>

        {/* ---------------- Try it, save it ---------------- */}
        <div className="space-y-5 min-w-0 lg:sticky lg:top-4">
          {layerMode && layer && (
            <Card className="p-5">
              <h2 className="text-base font-semibold text-white mb-3">Built data</h2>
              <BuildStatus workspaceId={layer.workspace_id} layerId={layer.id} stackName={stack?.name} />
            </Card>
          )}

          {!isUpload && (
            <Card className="p-5">
              <h2 className="text-base font-semibold text-white mb-3">Preview</h2>
              {!layerMode && (
                <div className="mb-3">
                  <label htmlFor="stack" className="block text-sm font-medium text-gray-200 mb-1">
                    Stack
                  </label>
                  {stacks && stacks.length === 0 ? (
                    <Notice tone="warning">
                      You have no stack yet. A stack fixes the area that layers are loaded for.{' '}
                      <Link href="/dashboard/workspaces" className="underline">
                        Create one
                      </Link>{' '}
                      to preview and build; you can save to the library without.
                    </Notice>
                  ) : (
                    <>
                      <select
                        id="stack"
                        value={stackId}
                        onChange={(e) => setStackId(e.target.value)}
                        className={inputClass}
                      >
                        <option value="">Choose a stack …</option>
                        {stacks?.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name}
                          </option>
                        ))}
                      </select>
                      {stack && <p className="text-xs text-gray-400 mt-1">Area: {stackArea(stack)}</p>}
                    </>
                  )}
                </div>
              )}
              <PreviewPanel
                tags={definition.tags}
                valueTag={definition.value_tag}
                valid={tagsValid}
                stack={stack}
                bbox={layerMode ? layer?.bbox : null}
                reach={scoringErrors.reach ? null : Number(form.reach)}
                maxCount={form.maxCount}
              />
            </Card>
          )}

          <Card className="p-5 space-y-3">
            <h2 className="text-base font-semibold text-white">Save</h2>

            {layerMode ? (
              <>
                {dataChanged ? (
                  <Notice tone="warning">
                    <strong className="font-semibold">This change needs a rebuild.</strong> You
                    changed what the layer loads. Its {formatCount(layer?.feature_count ?? 0)}{' '}
                    stored features were found with the old tags, so saving loads the data again.
                    That takes seconds to minutes and does not use another layer of your quota.
                    Until it is done, the layer is left out of scores and analyses of this stack.
                  </Notice>
                ) : (
                  <p className="text-sm text-gray-400 leading-snug">
                    {dirty
                      ? 'You changed only the name or how the layer counts. That applies to the next score at once; no data is loaded again.'
                      : 'Changing the name or the scoring settings applies at once. Changing the tags or the size tag makes the editor rebuild the layer, and it will say so here before you save.'}
                  </p>
                )}
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={saveLayer}
                    disabled={!dirty || busy !== null}
                    className={buttonPrimary}
                  >
                    {busy === 'layer' ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : dataChanged ? (
                      <RefreshCw className="w-4 h-4" />
                    ) : (
                      <Save className="w-4 h-4" />
                    )}
                    {dataChanged ? 'Save and rebuild' : 'Save'}
                  </button>
                  {!isUpload && assets && !linkedAsset && (
                    <button
                      type="button"
                      onClick={keepInLibrary}
                      disabled={dirty || busy !== null}
                      title={dirty ? 'Save the layer first' : 'Keep this definition for other stacks'}
                      className={buttonSecondary}
                    >
                      <BookMarked className="w-4 h-4" />
                      Keep in library
                    </button>
                  )}
                </div>
              </>
            ) : (
              <>
                <p className="text-sm text-gray-400 leading-snug">
                  Saving to the library keeps the definition and loads nothing. Adding it to a stack
                  builds it for that stack&apos;s area; that uses one layer of your quota.
                </p>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => run('asset', async () => void (await saveAsset()))}
                    disabled={busy !== null || (!dirty && Boolean(assetId))}
                    className={stack && !alreadyInStack ? buttonSecondary : buttonPrimary}
                  >
                    {busy === 'asset' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                    {assetId ? (dirty ? 'Save changes' : 'Saved') : 'Save to library'}
                  </button>
                  {stack && !alreadyInStack && (
                    <button
                      type="button"
                      onClick={saveAndBuild}
                      disabled={busy !== null || stack.center_lat == null}
                      className={`${buttonPrimary} max-w-full`}
                    >
                      {busy === 'build' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Hammer className="w-4 h-4" />}
                      <span className="truncate">
                        {assetId && !dirty ? 'Build' : 'Save and build'} in {stack.name}
                      </span>
                    </button>
                  )}
                </div>
                {stack && alreadyInStack && (
                  <p className="text-sm text-gray-400 leading-snug">
                    This layer is already in “{stack.name}”. Choose another stack above to build it
                    there too.
                  </p>
                )}
                {asset && definitionChanged && asset.uses.length > 0 && (
                  <p className="text-sm text-amber-200 leading-snug" data-testid="uses-note">
                    {asset.uses.length === 1
                      ? 'Saving does not change the layer already built from this definition. If it differs from the new definition, it is listed below as out of date until you update it.'
                      : `Saving does not change the ${asset.uses.length} layers already built from this definition. Those that differ from the new definition are listed below as out of date until you update them.`}
                  </p>
                )}
              </>
            )}

            {actionError && <Notice tone="error">{actionError}</Notice>}
            {message && <Notice tone="success">{message}</Notice>}
          </Card>

          {!layerMode && watched && (
            <Card className="p-5">
              <h2 className="text-base font-semibold text-white mb-3">Build</h2>
              <BuildStatus
                workspaceId={watched.workspaceId}
                layerId={watched.layerId}
                stackName={stacks?.find((s) => s.id === watched.workspaceId)?.name}
              />
              <Link
                href={`/dashboard/workspaces/${watched.workspaceId}`}
                className={`${buttonQuiet} mt-3 -ml-2`}
              >
                Open the stack
              </Link>
            </Card>
          )}

          {!layerMode && asset && asset.uses.length > 0 && (
            <Card className="p-5">
              <h2 className="text-base font-semibold text-white mb-1">Used in</h2>
              <p className="text-sm text-gray-400 mb-3 leading-snug">
                Layers built from this definition. “Out of date”: the definition changed after the
                layer was built or last updated. “Differs from library”: the layer was changed in
                its stack. Updating or resetting applies the saved definition after you confirm; if
                the tags or the size tag differ, the layer is rebuilt.
              </p>
              <ul className="space-y-2">
                {asset.uses.map((use) => {
                  const state = libraryState(asset, use)
                  return (
                    <li key={use.layer_id} className="rounded-lg bg-gray-900 px-3 py-2">
                      <div className="flex items-center justify-between gap-2">
                        <Link
                          href={`/dashboard/workspaces/${use.workspace_id}`}
                          className="text-sm text-white hover:underline truncate"
                        >
                          {use.workspace_name}
                        </Link>
                        <StatusBadge status={use.status} />
                      </div>
                      <div className="flex items-center justify-between gap-2 mt-1">
                        <span className="text-xs text-gray-400 truncate">
                          {use.layer_name} · {formatCount(use.feature_count)} features
                        </span>
                        {state === 'current' ? (
                          <span className="text-xs text-green-300 whitespace-nowrap">up to date</span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => applyToUse(use, state)}
                            disabled={busy !== null}
                            className="text-xs font-medium text-amber-200 underline hover:text-white whitespace-nowrap disabled:opacity-50"
                          >
                            {busy === `apply:${use.layer_id}`
                              ? 'Updating …'
                              : state === 'outdated'
                                ? 'Out of date · update'
                                : 'Differs from library · reset'}
                          </button>
                        )}
                      </div>
                    </li>
                  )
                })}
              </ul>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}

/** Before the first save attempt, an untouched form should not shout "needs a tag". */
function withoutEmptyHint(problems: Record<number, string[]>): Record<number, string[]> {
  const { 0: _whole, ...rows } = problems
  return rows
}

export default function LayerEditorPage() {
  return (
    <Suspense
      fallback={
        <div className="flex justify-center py-24">
          <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
        </div>
      }
    >
      <Editor />
    </Suspense>
  )
}
