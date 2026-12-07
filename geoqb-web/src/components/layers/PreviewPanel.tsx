'use client'

import { useEffect, useRef, useState } from 'react'
import dynamic from 'next/dynamic'
import { ExternalLink, Eye, Loader2, X } from 'lucide-react'
import { LayerPreview, Workspace, errorMessage, previewApi } from '@/lib/api'
import { featuresWithinReach, formatMeters } from '@/lib/layerDefinition'
import { Notice, buttonPrimary, buttonSecondary, formatCount, formatPercent } from './ui'

const MapView = dynamic(() => import('@/components/MapView'), { ssr: false })

interface PreviewPanelProps {
  tags: Record<string, string>
  valueTag: string | null
  /** False while the form has problems; a preview would be rejected. */
  valid: boolean
  stack: Workspace | null
  /** Preview for this box instead of the stack's area (a layer with its own box). */
  bbox?: number[] | null
  reach: number | null
  maxCount: number
}

function ValueBars({ preview }: { preview: LayerPreview }) {
  const largest = Math.max(1, ...preview.top_values.map((v) => v.count))
  return (
    <ul className="space-y-1">
      {preview.top_values.map((value) => (
        <li key={value.tag} className="grid grid-cols-[minmax(0,1fr)_auto] gap-2 items-center">
          <div className="relative h-5 rounded bg-gray-900 overflow-hidden">
            <div
              className="absolute inset-y-0 left-0 bg-amber-400/30"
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
  )
}

/** What the numbers of a preview mean for the scores this layer will give. */
function Reading({ preview, reach, maxCount }: { preview: LayerPreview; reach: number | null; maxCount: number }) {
  const notes: { tone: 'warning' | 'info'; text: string }[] = []
  const emptyKeys = Object.entries(preview.features_per_key)
    .filter(([, count]) => count === 0)
    .map(([key]) => key)

  if (preview.feature_count === 0) {
    notes.push({
      tone: 'warning',
      text: 'Nothing in this area has these tags. Check the spelling of key and values against OpenStreetMap, or the topic may simply not be mapped here. A layer without features scores 0 everywhere.',
    })
  } else {
    if (emptyKeys.length > 0) {
      notes.push({
        tone: 'warning',
        text: `No feature here has the tag ${emptyKeys.map((k) => `“${k}”`).join(', ')}. It adds nothing; remove it or check its values.`,
      })
    }
    if (reach) {
      const typical = featuresWithinReach(preview.feature_count, preview.bbox, reach)
      const shown = typical >= 10 ? Math.round(typical) : Math.round(typical * 10) / 10
      if (typical > maxCount * 4) {
        notes.push({
          tone: 'warning',
          text: `Dense: an average spot has about ${formatCount(shown)} of these within ${formatMeters(reach)}, but only the nearest ${maxCount} count. The layer will be close to its maximum almost everywhere and hardly tell places apart. Narrow the tags or shorten the reach, unless it is meant as demand (where people are).`,
        })
      } else if (typical < 0.1) {
        notes.push({
          tone: 'info',
          text: `Sparse: an average spot has about ${shown} of these within ${formatMeters(reach)}. Most of the area will get 0 from this layer, which is right for rare places and a sign of a too short reach for everyday ones.`,
        })
      } else {
        notes.push({
          tone: 'info',
          text: `An average spot has about ${shown} of these within ${formatMeters(reach)}; the nearest ${maxCount} count.`,
        })
      }
    }
    if (preview.value_tag) {
      const share = (preview.features_with_value ?? 0) / preview.feature_count
      notes.push({
        tone: share < 0.3 ? 'warning' : 'info',
        text: `${formatCount(preview.features_with_value ?? 0)} of ${formatCount(preview.feature_count)} features (${formatPercent(share)}) carry “${preview.value_tag}”; the others count as 1. Total value: ${formatCount(preview.value_total ?? 0)}.${
          share < 0.3 ? ' With so few, sizes mostly reflect who mapped the tag, not real size.' : ''
        }`,
      })
    }
  }

  return (
    <div className="space-y-2">
      {notes.map((note) => (
        <Notice key={note.text} tone={note.tone}>
          {note.text}
        </Notice>
      ))}
    </div>
  )
}

export default function PreviewPanel({
  tags,
  valueTag,
  valid,
  stack,
  bbox,
  reach,
  maxCount,
}: PreviewPanelProps) {
  const [preview, setPreview] = useState<LayerPreview | null>(null)
  const [shownFor, setShownFor] = useState('')
  const [loading, setLoading] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const controller = useRef<AbortController | null>(null)

  const hasArea = Boolean(bbox) || (stack?.center_lat != null && stack?.radius_km != null)
  const request = JSON.stringify({ tags, valueTag, stack: stack?.id, bbox })
  const outdated = preview !== null && shownFor !== request

  useEffect(() => {
    if (!loading) return
    const started = Date.now()
    const timer = setInterval(() => setSeconds(Math.round((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [loading])

  useEffect(() => () => controller.current?.abort(), [])

  const run = async () => {
    if (!stack) return
    controller.current?.abort()
    controller.current = new AbortController()
    setLoading(true)
    setSeconds(0)
    setError(null)
    try {
      const result = await previewApi.run(
        { tags, value_tag: valueTag, workspace_id: stack.id, bbox: bbox ?? undefined },
        controller.current.signal
      )
      setPreview(result)
      setShownFor(request)
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setLoading(false)
    }
  }

  const area =
    stack?.center_lat != null && stack.center_lon != null && stack.radius_km != null
      ? { lat: stack.center_lat, lon: stack.center_lon, radiusKm: stack.radius_km }
      : null

  return (
    <div className="space-y-3">
      <p className="text-sm text-gray-400 leading-snug">
        Counts what these tags find in the box a build loads: the stack&apos;s area and at least
        2 km around it. Nothing is built and no quota is used. The answer is kept, so building
        right after does not load it again.
      </p>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={run}
          disabled={!valid || !stack || !hasArea || loading}
          className={preview && !outdated ? buttonSecondary : buttonPrimary}
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Eye className="w-4 h-4" />}
          {loading ? `Asking OpenStreetMap … ${seconds} s` : preview ? 'Preview again' : 'Preview'}
        </button>
        {loading && (
          <button type="button" onClick={() => controller.current?.abort()} className={buttonSecondary}>
            <X className="w-4 h-4" />
            Cancel
          </button>
        )}
      </div>

      {!stack ? (
        <p className="text-sm text-gray-400">Choose a stack above: its area is where the preview looks.</p>
      ) : !hasArea ? (
        <Notice tone="warning">
          “{stack.name}” has no area, so there is nowhere to look. Create a stack with a center and a
          radius.
        </Notice>
      ) : !valid ? (
        <p className="text-sm text-amber-200">Fix the problems marked in the form to preview.</p>
      ) : null}

      {loading && seconds >= 5 && (
        <p className="text-sm text-gray-400">
          The public OpenStreetMap servers answer a new question in seconds to a few minutes. You
          can keep editing the scoring settings meanwhile.
        </p>
      )}
      {error && <Notice tone="error">{error}</Notice>}

      {preview && (
        <div className={`space-y-3 ${outdated ? 'opacity-60' : ''}`} data-testid="preview-result">
          {outdated && (
            <Notice tone="warning">
              The tags or the stack changed since this preview. Preview again to see the current
              result.
            </Notice>
          )}
          <div className="grid grid-cols-3 gap-2">
            <div className="rounded-lg bg-gray-900 px-3 py-2">
              <p className="text-xl font-semibold text-white tabular-nums">
                {formatCount(preview.feature_count)}
              </p>
              <p className="text-xs text-gray-400">features</p>
            </div>
            <div className="rounded-lg bg-gray-900 px-3 py-2">
              <p className="text-xl font-semibold text-white tabular-nums">
                {formatCount(preview.cells_with_features)}
              </p>
              <p className="text-xs text-gray-400">
                of {formatCount(preview.cells_in_area)} cells (H3 res {preview.resolution})
              </p>
            </div>
            <div className="rounded-lg bg-gray-900 px-3 py-2">
              <p className="text-xl font-semibold text-white tabular-nums">
                {formatPercent(preview.coverage)}
              </p>
              <p className="text-xs text-gray-400">of the loaded box has one</p>
            </div>
          </div>

          <MapView area={area} bbox={preview.bbox} points={preview.points} className="h-72" />
          <p className="text-xs text-gray-400 -mt-1">
            {preview.points_complete
              ? 'Every feature is a dot.'
              : `${formatCount(preview.points.length)} of ${formatCount(preview.feature_count)} features shown as dots.`}{' '}
            Circle: the stack&apos;s area. Dashed box: what is loaded, at least 2 km beyond the
            circle so scores at the edge are not too low. Features, cells and coverage count the
            whole box.
          </p>

          <Reading preview={preview} reach={reach} maxCount={maxCount} />

          {preview.top_values.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-200 mb-1.5">What the tags found</h4>
              <ValueBars preview={preview} />
            </div>
          )}

          {preview.sample.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-200 mb-1.5">
                Examples{' '}
                <span className="font-normal text-gray-400">
                  ({formatCount(preview.named_count)} of {formatCount(preview.feature_count)} have a
                  name)
                </span>
              </h4>
              <ul className="max-h-48 overflow-y-auto rounded-lg bg-gray-900 divide-y divide-gray-800">
                {preview.sample.map((feature) => (
                  <li
                    key={`${feature.osm_type}/${feature.osm_id}`}
                    className="flex items-center justify-between gap-2 px-2.5 py-1.5 text-sm"
                  >
                    <span className={`truncate ${feature.name ? 'text-gray-100' : 'text-gray-500 italic'}`}>
                      {feature.name ?? 'no name'}
                    </span>
                    <span className="flex items-center gap-2 flex-shrink-0">
                      <span className="font-mono text-xs text-gray-400">
                        {Object.values(feature.matched).join(', ')}
                      </span>
                      <a
                        href={`https://www.openstreetmap.org/${feature.osm_type}/${feature.osm_id}`}
                        target="_blank"
                        rel="noreferrer"
                        aria-label="Open in OpenStreetMap"
                        className="text-blue-300 hover:text-blue-200"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <p className="text-xs text-gray-500">
            {preview.source}, {preview.license}. Data as of{' '}
            {new Date(`${preview.fetched_at}Z`).toLocaleString()}
            {preview.from_cache ? ' (kept answer, at most 24 hours old)' : ' (fresh)'}.
          </p>
        </div>
      )}
    </div>
  )
}
