'use client'

import { useState } from 'react'
import Link from 'next/link'
import { BarChart3, ExternalLink, Loader2, MapPin, RefreshCw } from 'lucide-react'
import type { Example, Layer, Profile, TopCells } from '@/lib/api'
import { isBuilding } from '@/components/layers/BuildStatus'
import { sameTags } from '@/lib/layerDefinition'
import {
  Card,
  Notice,
  buttonPrimary,
  buttonSecondary,
  formatCount,
} from '@/components/layers/ui'

/** Where the example's questions are asked with curl and with an agent. */
const GETTING_STARTED =
  'https://github.com/GeoQB/geoqb/blob/main/docs/GETTING_STARTED.md#2-start-from-the-example'

/** When no layer has changed for this long during a build, the panel says that it is slow. */
const SLOW_MINUTES = 5

/** A time the API gives in UTC without a time zone, in milliseconds. */
function utc(time: string): number {
  return Date.parse(`${time}Z`)
}

/**
 * What the example stack is, what is happening to it and what to do next. Shown on
 * the stack page of the account's copy of an example.
 */
export default function ExampleGuide({
  example,
  layers,
  layersCheckedAt,
  profile,
  stats,
  best,
  retrying,
  onShowStats,
  onShowBest,
  onRetry,
}: {
  example: Example
  layers: Layer[] | undefined
  /** When the layers were last loaded; the page checks them every 2 s while they build. */
  layersCheckedAt: number
  /** The example's profile as the stack has it now; null when it was deleted. */
  profile: Profile | null
  stats: { loading: boolean; shown: boolean }
  best: { loading: boolean; data: TopCells | undefined; error: string | null }
  /** True while the example is being asked for again. */
  retrying: boolean
  onShowStats: () => void
  onShowBest: () => void
  /** Asks for the example again, which builds its failed and stopped layers again. */
  onRetry: () => void
}) {
  const total = layers?.length ?? 0
  const built = layers?.filter((l) => l.status === 'completed').length ?? 0
  const building = layers?.some(isBuilding) ?? false
  const failed = layers?.filter((l) => l.status === 'failed').length ?? 0
  // Builds stop when the API process stops; the API says which layers wait for one
  const stopped = layers?.filter((l) => l.build_stopped).length ?? 0
  const running = layers?.some((l) => isBuilding(l) && !l.build_stopped) ?? false
  // Each start, end or failure of a build changes a layer. The time without a change is
  // measured in the browser, from when this page first saw the latest one: the API's
  // times are not compared with the browser's clock, which may be off.
  const lastChange = Math.max(0, ...(layers ?? []).map((l) => utc(l.updated_at)))
  const [seen, setSeen] = useState({ change: lastChange, at: layersCheckedAt })
  if (seen.change !== lastChange) setSeen({ change: lastChange, at: layersCheckedAt })
  const slow = running && layersCheckedAt - seen.at > SLOW_MINUTES * 60_000

  // Layers of the example that the copy no longer has with the example's tags
  const changed = layers
    ? example.layers.filter((el) => !layers.some((l) => sameTags(l.tags, el.tags)))
    : []

  // The profile's weights by layer name, highest first
  const weights = profile
    ? Object.entries(profile.weights)
        .map(([layerId, weight]) => ({
          name: layers?.find((l) => l.id === layerId)?.name,
          weight,
        }))
        .filter((entry): entry is { name: string; weight: number } => entry.name !== undefined)
        .sort((a, b) => b.weight - a.weight)
    : []

  const retryButton = (
    <button
      type="button"
      onClick={onRetry}
      disabled={retrying}
      title="Build the example's layers again whose build failed or stopped"
      className={`${buttonSecondary} px-3 py-1.5`}
    >
      {retrying ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
      Try again
    </button>
  )
  const ready = `${built} of ${total} layers are ready.`
  const progress = `Building: ${ready}`
  const layerCount = (count: number) => (count === 1 ? 'one layer' : `${count} layers`)

  // During the first minutes the build is the only thing that changes, so it comes first.
  // Try again is offered only where it starts something: for failed and stopped builds.
  const buildState =
    failed > 0 || stopped > 0 ? (
      <Notice tone="warning">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span>
            {running ? progress : ready}
            {failed > 0 &&
              ` ${failed === 1 ? 'One layer' : `${failed} layers`} could not be built. This is usually the public OpenStreetMap service being busy, not the example.`}
            {stopped > 0 &&
              ` The build of ${layerCount(stopped)} stopped because the API was stopped or restarted during it.`}
          </span>
          {retryButton}
        </div>
      </Notice>
    ) : slow ? (
      <Notice tone="info">
        {progress} No layer has changed for {SLOW_MINUTES} minutes, so the OpenStreetMap
        servers are probably slow. The build continues; a layer that gets no answer fails
        after a while and can then be built again.
      </Notice>
    ) : building ? (
      <Notice tone="info">
        {progress} They load from OpenStreetMap one after the other, usually in a few minutes,
        or in seconds if the same data was loaded recently. You can leave this page; the build
        continues.
      </Notice>
    ) : total > 0 ? (
      <p className="text-sm text-green-300">All {total} layers are built.</p>
    ) : null

  return (
    <Card className="p-5 mb-6 border-sky-500/40">
      <div className="flex flex-wrap items-center gap-2 mb-3">
        <span className="px-2 py-0.5 rounded-full text-xs font-medium text-sky-200 bg-sky-500/15">
          Example
        </span>
        <h2 className="text-lg font-semibold text-white">About this example</h2>
      </div>

      {buildState && <div className="mb-4">{buildState}</div>}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-x-8 gap-y-4">
        <div className="space-y-3 text-sm text-gray-300 leading-relaxed">
          <p>{example.description}</p>
          {profile && (
            <p>
              <span className="font-medium text-white">Profile {profile.name}:</span>{' '}
              {profile.description}
              {weights.length > 0 &&
                ` Its weights: ${weights.map((w) => `${w.name} ${w.weight}`).join(', ')}.`}
            </p>
          )}
          {changed.length > 0 && (
            <Notice tone="info">
              Changed or deleted in this copy: {changed.map((l) => l.name).join(', ')}. The text
              above describes the example as it was set up. To start over, delete this stack on
              the Stacks page and set up the example again.
            </Notice>
          )}
        </div>

        <div>
          <h3 className="text-sm font-semibold text-white mb-2">Questions to ask</h3>
          <ol className="space-y-2.5 text-sm">
            {example.questions.map((question, index) => (
              <li key={question.question} className="flex gap-3">
                <span className="flex-shrink-0 w-5 h-5 rounded-full bg-gray-700 text-gray-200 text-xs font-semibold flex items-center justify-center mt-0.5">
                  {index + 1}
                </span>
                <div className="min-w-0">
                  <p className="text-gray-200">{question.question}</p>
                  {question.query === 'stats' ? (
                    <>
                      <button
                        type="button"
                        onClick={onShowStats}
                        disabled={stats.loading || built === 0}
                        className={`${buttonSecondary} mt-1.5 px-3 py-1.5`}
                      >
                        {stats.loading ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <BarChart3 className="w-4 h-4" />
                        )}
                        {stats.shown ? 'Refresh statistics' : 'Show statistics'}
                      </button>
                      {stats.shown && (
                        <p className="text-xs text-gray-400 mt-1.5">
                          Shown{' '}
                          <a href="#layers" className="text-sky-300 underline hover:text-white">
                            in each layer below
                          </a>
                          . The numbers count the whole loaded box: the stack&apos;s area and a
                          margin around it.
                        </p>
                      )}
                    </>
                  ) : question.query === 'top-cells' ? (
                    <button
                      type="button"
                      onClick={onShowBest}
                      disabled={best.loading || built === 0}
                      className={`${buttonPrimary} mt-1.5 px-3 py-1.5`}
                    >
                      {best.loading ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <MapPin className="w-4 h-4" />
                      )}
                      {best.data ? 'Show the best places again' : 'Show the best places'}
                    </button>
                  ) : (
                    <p className="text-xs text-gray-400 mt-0.5">
                      Not in the dashboard yet: ask an agent connected to GeoQB, or call the API
                      query <span className="font-mono">{question.query}</span>.{' '}
                      <a
                        href={GETTING_STARTED}
                        target="_blank"
                        rel="noreferrer"
                        className="text-sky-300 underline hover:text-white"
                      >
                        Getting started
                      </a>{' '}
                      shows both.
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ol>
          <p className="text-xs text-gray-400 mt-3">
            {built === 0
              ? 'Statistics and the best places can be shown once a layer is built. Each counts as one query.'
              : 'Statistics and the best places count as one query each.'}
            {built > 0 && building && ' Layers that are not built yet are left out.'}
          </p>
        </div>
      </div>

      {best.error && (
        <div className="mt-4">
          <Notice tone="error">{best.error}</Notice>
        </div>
      )}
      {best.data && <BestPlaces result={best.data} profile={profile} />}

      <div className="mt-4 pt-4 border-t border-gray-700 space-y-2 text-sm text-gray-400 leading-relaxed">
        <p>
          This stack is your own copy, so try a change: open a layer with Edit, change its
          reach, save, and show the best places again. A layer you add counts in the best
          places only once the profile gives it a weight. The dashboard cannot change profiles
          yet; the API and agents can.
        </p>
        <p>
          For a question of your own,{' '}
          <Link href="/dashboard/workspaces" className="text-sky-300 underline hover:text-white">
            create a stack for your area
          </Link>{' '}
          and add layers from the library. The dashboard ranks only this example so far; rank
          your own stacks through the API or an agent. The example&apos;s {total} layers count
          against your plan&apos;s layer limit, so delete it on the Stacks page when you need
          the room. You can set it up again at any time.
        </p>
      </div>
    </Card>
  )
}

/** The calendar day of a fetch time the API gives in UTC without a time zone. */
function day(fetchedAt: string): string {
  return new Date(`${fetchedAt}Z`).toLocaleDateString()
}

function BestPlaces({
  result,
  profile,
}: {
  result: TopCells
  profile: Profile | null
}) {
  // A negative weight lowers the score, so it can fall below 0
  const signed = Object.values(result.weights).some((weight) => weight < 0)
  // When a profile ranks the places, a layer it does not weight changes nothing, so do
  // not ask the user to wait for it. result.weights holds only built layers, so use the
  // profile's own weights; a layer the profile leaves out has no entry. Without a profile
  // every layer that is not built still counts.
  const waitingFor =
    result.profile && profile
      ? result.layers_not_ready.filter((l) => (profile.weights[l.layer_id] ?? 0) !== 0)
      : result.layers_not_ready
  const days = Array.from(
    new Set(
      result.provenance.layers
        .map((layer) => layer.fetched_at)
        .filter((fetchedAt): fetchedAt is string => Boolean(fetchedAt))
        .sort()
        .map(day)
    )
  )
  const asOf =
    days.length === 0 ? '' : days.length === 1 ? days[0] : `${days[0]} to ${days[days.length - 1]}`
  // The provenance lists the layers that were ranked: those that were built
  const ranked = result.provenance.layers.length > 0
  const rows = result.cells.length > 0

  return (
    <div className="mt-4 pt-4 border-t border-gray-700" data-testid="best-places">
      <h3 className="text-sm font-semibold text-white mb-2">
        {result.profile
          ? `Best places for the profile ${result.profile}`
          : 'Best places by the layers’ own weights'}
        {rows && ', numbered on the map above'}
      </h3>
      {ranked && waitingFor.length > 0 && (
        <div className="mb-2">
          <Notice tone="warning">
            Left out because they are not built:{' '}
            {waitingFor.map((l) => l.name).join(', ')}. Show the best places again
            when they are.
          </Notice>
        </div>
      )}
      {!rows ? (
        <p className="text-sm text-gray-400">
          {ranked
            ? 'No cell has a place of any layer in reach.'
            : 'No layer is built yet, so there is nothing to rank. Show the best places again when one is.'}
        </p>
      ) : (
        <ol className="space-y-2">
          {result.cells.map((cell, index) => (
            <li
              key={cell.h3_index}
              className="flex flex-wrap items-start gap-x-3 gap-y-1 rounded-lg bg-gray-900/60 border border-gray-700 px-3 py-2"
            >
              <span className="flex-shrink-0 w-6 h-6 rounded-full bg-amber-400 text-gray-900 text-xs font-bold flex items-center justify-center">
                {index + 1}
              </span>
              <span className="w-12 text-base font-semibold text-white tabular-nums">
                {cell.score.toFixed(2)}
              </span>
              <a
                href={`https://www.openstreetmap.org/?mlat=${cell.lat}&mlon=${cell.lon}#map=17/${cell.lat}/${cell.lon}`}
                target="_blank"
                rel="noreferrer"
                title="Open this place on openstreetmap.org"
                className="ml-auto sm:order-last inline-flex items-center gap-1 text-xs text-sky-300 hover:text-white whitespace-nowrap mt-1"
              >
                Map
                <ExternalLink className="w-3 h-3" />
              </a>
              <span className="basis-full sm:basis-0 sm:flex-1 min-w-0 text-xs text-gray-300 leading-relaxed sm:mt-0.5">
                {cell.breakdown
                  .map((part) =>
                    part.nearest_distance_m == null
                      ? `${part.name}: none in reach`
                      : `${part.name} ${formatCount(part.nearest_distance_m)} m`
                  )
                  .join(' · ')}
              </span>
            </li>
          ))}
        </ol>
      )}
      {rows && (
        <p className="text-xs text-gray-400 mt-2 leading-snug">
          Each row is one hexagon cell with its score and the distance from its center to the
          nearest place of each layer.{' '}
          {signed
            ? 'Scores run from -1 to 1: layers with a negative weight lower them.'
            : '0 means no place of any layer in reach; 1 would mean several places of every layer right at the center.'}{' '}
          Distances are straight lines, and the {result.profile ? "profile's " : ''}weights are
          assumptions. {formatCount(result.cells_evaluated)} cells in the area ranked. Data ©
          OpenStreetMap contributors, ODbL{asOf && `, as of ${asOf}`}.
        </p>
      )}
    </div>
  )
}
