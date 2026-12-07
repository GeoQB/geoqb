/**
 * The editor's view of a layer definition, and the rules the API applies to it.
 *
 * The API stores tags as {key: "a|b"}: a feature belongs to the layer when it
 * matches ANY key, and "|" separates alternative values. "*" means any value.
 * The editor shows this as rows of a key with a list of values.
 */
import type { LayerAsset, LayerAssetUse, LayerDefinition } from './api'

export interface TagRow {
  id: number
  key: string
  values: string[]
  anyValue: boolean
}

// Same character sets as validate_tags in geoqb-api/app/services/overpass.py.
// "|" and "*" are syntax there, so a single value must not contain them here.
const KEY_PATTERN = /^[A-Za-z0-9_:\-]{1,64}$/
const VALUE_PATTERN = /^[A-Za-z0-9_:\-]+$/
const MAX_VALUE_LENGTH = 255

export const LIMITS = {
  reachMin: 50,
  reachMax: 10000,
  weightMax: 100,
  maxCountMax: 5,
  radiusKmMax: 25,
  defaultReach: 1000,
}

let nextRowId = 1

export function newRow(key = '', values: string[] = [], anyValue = false): TagRow {
  return { id: nextRowId++, key, values, anyValue }
}

export function rowsFromTags(tags: Record<string, string>): TagRow[] {
  const rows = Object.entries(tags).map(([key, value]) =>
    value === '*' ? newRow(key, [], true) : newRow(key, value.split('|').filter(Boolean))
  )
  return rows.length > 0 ? rows : [newRow()]
}

export function tagsFromRows(rows: TagRow[]): Record<string, string> {
  const tags: Record<string, string> = {}
  for (const row of rows) {
    const key = row.key.trim()
    if (!key) continue
    tags[key] = row.anyValue ? '*' : row.values.join('|')
  }
  return tags
}

export function valueProblem(value: string): string | null {
  if (!VALUE_PATTERN.test(value)) {
    return `"${value}" is not accepted: only letters, digits, "_", ":" and "-" are allowed, no spaces or umlauts. OSM values look like "community_centre".`
  }
  return null
}

/** Problems per row id, plus problems of the whole set under the key 0. */
export function tagProblems(rows: TagRow[]): Record<number, string[]> {
  const problems: Record<number, string[]> = {}
  const add = (id: number, text: string) => {
    problems[id] = [...(problems[id] ?? []), text]
  }
  const seen = new Map<string, number>()
  let usable = 0

  for (const row of rows) {
    const key = row.key.trim()
    const untouched = !key && row.values.length === 0 && !row.anyValue
    if (untouched) continue

    if (!key) {
      add(row.id, 'Give the tag a key, for example "amenity" or "shop".')
    } else if (!KEY_PATTERN.test(key)) {
      add(
        row.id,
        `The key "${key}" is not accepted: only letters, digits, "_", ":" and "-" are allowed (at most 64 characters).`
      )
    } else if (seen.has(key)) {
      add(row.id, `The key "${key}" is used twice. Put all its values into one row.`)
    } else {
      seen.set(key, row.id)
    }

    if (!row.anyValue) {
      if (row.values.length === 0) {
        add(row.id, 'Add at least one value, or switch to "any value".')
      }
      for (const value of row.values) {
        const problem = valueProblem(value)
        if (problem) add(row.id, problem)
      }
      if (row.values.join('|').length > MAX_VALUE_LENGTH) {
        add(row.id, `Too many values: together they may be at most ${MAX_VALUE_LENGTH} characters.`)
      }
    }
    if (!problems[row.id]) usable += 1
  }

  if (usable === 0 && Object.keys(problems).length === 0) {
    problems[0] = ['A layer needs at least one tag.']
  }
  return problems
}

export function valueTagProblem(valueTag: string): string | null {
  if (!valueTag) return null
  return KEY_PATTERN.test(valueTag)
    ? null
    : 'Not accepted: a tag key has only letters, digits, "_", ":" and "-", for example "capacity" or "building:levels".'
}

/** A sentence for a set of tags, e.g. "amenity is library or school". */
export function describeTags(tags: Record<string, string>): string {
  const parts = Object.entries(tags).map(([key, value]) =>
    value === '*' ? `${key} has any value` : `${key} is ${value.split('|').join(' or ')}`
  )
  return parts.join(', or ')
}

export function sameTags(a: Record<string, string>, b: Record<string, string>): boolean {
  const keys = Object.keys(a)
  return keys.length === Object.keys(b).length && keys.every((key) => a[key] === b[key])
}

/** True when the two definitions load different data, so a build is needed. */
export function loadsDifferentData(
  a: Pick<LayerDefinition, 'tags' | 'value_tag'>,
  b: Pick<LayerDefinition, 'tags' | 'value_tag'>
): boolean {
  return !sameTags(a.tags, b.tags) || (a.value_tag || null) !== (b.value_tag || null)
}

/** True when the two definitions load the same data and count the same way. */
export function sameDefinition(a: LayerDefinition, b: LayerDefinition): boolean {
  return (
    !loadsDifferentData(a, b) &&
    a.polarity === b.polarity &&
    a.weight === b.weight &&
    (a.reach_m ?? null) === (b.reach_m ?? null) &&
    a.max_count === b.max_count
  )
}

// --- Layers built from a library definition --------------------------------

/**
 * How a layer stands against the definition it was built from. The API only says whether
 * the two are equal (is_current). When they are not, the version tells why: "outdated" when
 * the definition changed after the layer was built or last updated from it, "local" when
 * the definition is unchanged and the layer was changed in its stack. A layer can also be
 * both; the API keeps no history to tell, so that shows as "outdated".
 */
export type LibraryState = 'current' | 'outdated' | 'local'

export function libraryState(
  asset: Pick<LayerAsset, 'version'>,
  use: Pick<LayerAssetUse, 'is_current' | 'asset_version'>
): LibraryState {
  if (use.is_current) return 'current'
  return use.asset_version < asset.version ? 'outdated' : 'local'
}

/** The question to ask before the library definition replaces a layer's settings. */
export function applyQuestion(
  state: Exclude<LibraryState, 'current'>,
  assetName: string,
  layerName: string,
  stackName: string
): string {
  const rebuild = 'If the tags or the size tag differ, the layer is rebuilt.'
  return state === 'outdated'
    ? `Update “${layerName}” in “${stackName}” to the current definition of “${assetName}”? Its settings are replaced, also any that were changed only in this stack. ${rebuild}`
    : `“${layerName}” was changed in “${stackName}” and differs from “${assetName}”. Reset it to the library definition? The changes made in the stack are lost. ${rebuild}`
}

// --- Scoring -----------------------------------------------------------------
// Mirrors geoqb-api/app/services/potential.py, for explanation only: the score
// itself is always computed by the API.

const SIGMA_FRACTION = 1 / 3

export function decay(distance: number, reach: number): number {
  if (distance >= reach) return 0
  const sigma = reach * SIGMA_FRACTION
  return Math.exp(-0.5 * (distance / sigma) ** 2)
}

/** Distance at which a feature counts half. */
export function halfDistance(reach: number): number {
  return reach * SIGMA_FRACTION * Math.sqrt(2 * Math.log(2))
}

/** Share of the layer's potential that the nearest, second nearest, ... feature can give. */
export function rankShares(maxCount: number): number[] {
  const weights = Array.from({ length: Math.max(1, maxCount) }, (_, rank) => 0.5 ** rank)
  const total = weights.reduce((sum, weight) => sum + weight, 0)
  return weights.map((weight) => weight / total)
}

export function walkingMinutes(meters: number): number {
  return Math.round(meters / 80) // about 4.8 km/h
}

export function formatMeters(meters: number): string {
  return meters >= 1000
    ? `${(meters / 1000).toLocaleString('en', { maximumFractionDigits: 1 })} km`
    : `${Math.round(meters)} m`
}

export function bboxAreaKm2(bbox: number[]): number {
  const [latMin, lonMin, latMax, lonMax] = bbox
  const height = (latMax - latMin) * 111.32
  const width = (lonMax - lonMin) * 111.32 * Math.cos((((latMin + latMax) / 2) * Math.PI) / 180)
  return height * width
}

/** How many features lie within reach of an average point of the area. */
export function featuresWithinReach(featureCount: number, bbox: number[], reach: number): number {
  const area = bboxAreaKm2(bbox)
  if (area <= 0) return 0
  return (featureCount / area) * Math.PI * (reach / 1000) ** 2
}

// --- Suggestions -------------------------------------------------------------

/** Frequent OSM keys with a hint and typical values, to start typing from. */
export const COMMON_KEYS: Record<string, { hint: string; values: string[] }> = {
  amenity: {
    hint: 'Facilities people use: schools, cafés, doctors, libraries',
    values: [
      'library', 'school', 'kindergarten', 'university', 'community_centre', 'cafe',
      'restaurant', 'pharmacy', 'doctors', 'hospital', 'bar', 'pub', 'theatre', 'cinema',
      'place_of_worship', 'post_office', 'bank', 'coworking_space', 'social_facility',
    ],
  },
  shop: {
    hint: 'Shops of all kinds',
    values: ['supermarket', 'convenience', 'bakery', 'greengrocer', 'books', 'bicycle', 'chemist'],
  },
  leisure: {
    hint: 'Places for free time',
    values: ['park', 'playground', 'sports_centre', 'pitch', 'garden', 'swimming_pool', 'fitness_centre'],
  },
  tourism: {
    hint: 'Sights and places to stay',
    values: ['museum', 'hotel', 'hostel', 'guest_house', 'attraction', 'gallery', 'viewpoint'],
  },
  public_transport: {
    hint: 'Stops and stations',
    values: ['station', 'stop_position', 'platform'],
  },
  railway: { hint: 'Rail infrastructure', values: ['station', 'halt', 'tram_stop'] },
  highway: {
    hint: 'Roads and paths (as centre points of their segments)',
    values: ['motorway', 'trunk', 'primary', 'bus_stop', 'cycleway'],
  },
  building: {
    hint: 'Buildings by use; "any value" would load every building',
    values: ['apartments', 'residential', 'house', 'school', 'retail', 'office', 'industrial'],
  },
  landuse: {
    hint: 'How land is used',
    values: ['industrial', 'commercial', 'retail', 'residential', 'allotments', 'forest'],
  },
  office: {
    hint: 'Offices by kind',
    values: ['educational_institution', 'government', 'ngo', 'association', 'coworking'],
  },
  healthcare: {
    hint: 'Health services in detail',
    values: ['doctor', 'dentist', 'physiotherapist', 'psychotherapist', 'pharmacy'],
  },
  natural: { hint: 'Natural features', values: ['water', 'wood', 'tree', 'beach'] },
}

export const COMMON_VALUE_TAGS = ['capacity', 'beds', 'building:levels', 'seats', 'population']
