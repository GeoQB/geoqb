import axios from 'axios'

// Empty = same-origin: the browser calls /api/v1 on the dashboard's own origin and
// the Next server proxies it to the API (see next.config.js). A non-empty value is an
// absolute API base the browser calls directly.
const API_URL = process.env.NEXT_PUBLIC_API_URL || ''
const TOKEN_KEY = 'geoqb_access_token'

export interface User {
  id: string
  email: string
  full_name: string
  plan: string
  status: string
  is_verified: boolean
  created_at: string
  last_login: string | null
}

export interface Workspace {
  id: string
  user_id: string
  name: string
  description: string | null
  tigergraph_graphname: string | null
  center_lat: number | null
  center_lon: number | null
  radius_km: number | null
  resolution: number | null
  created_at: string
  updated_at: string
  layer_count: number
}

export type Polarity = 'positive' | 'negative'

export type LayerStatus = 'pending' | 'processing' | 'completed' | 'failed'

export interface Layer {
  id: string
  workspace_id: string
  name: string
  layer_type: string
  tags: Record<string, string>
  bbox: number[]
  resolution: number
  polarity: Polarity
  weight: number
  reach_m: number | null
  max_count: number
  value_tag: string | null
  status: LayerStatus
  error_message: string | null
  feature_count: number
  ingestion_started_at: string | null
  ingestion_completed_at: string | null
  metadata: Record<string, unknown> | null
  created_at: string
  updated_at: string
  /** Pending or processing, but the API process that was to build it has stopped. */
  build_stopped: boolean
}

export interface LoginData {
  email: string
  password: string
}

export interface SignupData extends LoginData {
  full_name: string
}

export interface WorkspaceCreateData {
  name: string
  description?: string
  center_lat?: number
  center_lon?: number
  radius_km?: number
  resolution?: number
}

/** What a layer loads and how it counts. Shared by assets and layers of a stack. */
export interface LayerDefinition {
  tags: Record<string, string>
  polarity: Polarity
  weight: number
  reach_m: number | null
  max_count: number
  value_tag: string | null
}

export interface LayerCreateData extends Partial<LayerDefinition> {
  name: string
  layer_type: string
  tags: Record<string, string>
  bbox?: number[]
  resolution?: number
}

export type LayerUpdateData = Partial<LayerDefinition> & { name?: string }

export interface CatalogEntry {
  id: string
  topic: string
  label: string
  tags: Record<string, string>
  polarity: Polarity
  reach_m: number
  max_count: number
  value_tag: string | null
}

export interface CatalogResult {
  topics: string[]
  count: number
  entries: CatalogEntry[]
}

export interface LayerAssetUse {
  workspace_id: string
  workspace_name: string
  layer_id: string
  layer_name: string
  status: LayerStatus
  feature_count: number
  /** The version of the definition the layer was built or last updated from. */
  asset_version: number
  /** False whenever layer and definition differ, for any reason; see libraryState(). */
  is_current: boolean
}

export interface LayerAsset extends LayerDefinition {
  id: string
  name: string
  description: string | null
  topic: string | null
  catalog_id: string | null
  version: number
  source: string
  license: string
  created_at: string
  updated_at: string
  uses: LayerAssetUse[]
}

export interface LayerAssetWrite extends LayerDefinition {
  name: string
  description: string | null
  topic: string | null
  catalog_id?: string | null
}

export interface TagCount {
  tag: string
  count: number
}

export interface PreviewFeature {
  osm_type: string
  osm_id: string
  name: string | null
  lat: number
  lon: number
  value: number
  matched: Record<string, string>
}

export interface LayerPreview {
  tags: Record<string, string>
  bbox: number[]
  resolution: number
  feature_count: number
  named_count: number
  cells_with_features: number
  cells_in_area: number
  coverage: number
  top_values: TagCount[]
  features_per_key: Record<string, number>
  value_tag: string | null
  features_with_value: number | null
  value_total: number | null
  sample: PreviewFeature[]
  points: [number, number][]
  points_complete: boolean
  source: string
  license: string
  fetched_at: string
  from_cache: boolean
}

export interface LayerPreviewRequest {
  tags: Record<string, string>
  value_tag?: string | null
  workspace_id?: string
  bbox?: number[]
}

export interface LayerStats {
  layer_id: string
  name: string
  feature_count: number
  cells_with_features: number
  cells_in_area: number
  coverage: number
  top_values: TagCount[]
}

export interface StackStats {
  layers: LayerStats[]
  layers_not_ready: { layer_id: string; name: string; status: string }[]
}

/** Readable message from a failed request; FastAPI sends "detail" as text or a list. */
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail
        .map((d) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`)
        .join('; ')
    }
    if (error.code === 'ERR_CANCELED') return 'Cancelled.'
    if (!error.response) return 'The GeoQB API cannot be reached.'
    return `Request failed (${error.response.status}).`
  }
  return error instanceof Error ? error.message : 'Something went wrong.'
}

/**
 * True when a request got no answer at all: the API is not running, or the browser blocked
 * the request because the API does not allow this page's origin (CORS_ORIGINS).
 */
export function noAnswer(error: unknown): boolean {
  return axios.isAxiosError(error) && !error.response && error.code !== 'ERR_CANCELED'
}

/** errorMessage(), with a hint on what to check when the API did not answer at all. */
export function loginErrorMessage(error: unknown): string {
  if (!noAnswer(error) || typeof window === 'undefined') return errorMessage(error)
  return `${errorMessage(error)} Check that it is running and that its CORS_ORIGINS setting lists ${window.location.origin}.`
}

function getToken(): string | null {
  if (typeof window === 'undefined') return null
  return window.localStorage.getItem(TOKEN_KEY)
}

/** True when a login token is stored. Without one, every dashboard request is refused. */
export function hasToken(): boolean {
  return getToken() !== null
}

function setToken(token: string | null) {
  if (typeof window === 'undefined') return
  if (token) {
    window.localStorage.setItem(TOKEN_KEY, token)
  } else {
    window.localStorage.removeItem(TOKEN_KEY)
  }
}

export const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // A rejected token is useless; drop it so the next page load goes to login.
    if (error.response?.status === 401) {
      setToken(null)
    }
    return Promise.reject(error)
  }
)

export const authApi = {
  async signup(data: SignupData): Promise<User> {
    const response = await api.post<User>('/auth/signup', data)
    return response.data
  },

  async login(data: LoginData): Promise<void> {
    const response = await api.post<{ access_token: string }>('/auth/login', data)
    setToken(response.data.access_token)
  },

  async getCurrentUser(): Promise<User> {
    const response = await api.get<User>('/auth/me')
    return response.data
  },

  logout() {
    setToken(null)
  },
}

export const workspaceApi = {
  async list(): Promise<Workspace[]> {
    const response = await api.get<Workspace[]>('/workspaces')
    return response.data
  },

  async get(id: string): Promise<Workspace> {
    const response = await api.get<Workspace>(`/workspaces/${id}`)
    return response.data
  },

  async create(data: WorkspaceCreateData): Promise<Workspace> {
    const response = await api.post<Workspace>('/workspaces', data)
    return response.data
  },

  async delete(id: string): Promise<void> {
    await api.delete(`/workspaces/${id}`)
  },
}

export const layerApi = {
  async list(workspaceId: string): Promise<Layer[]> {
    const response = await api.get<Layer[]>(`/workspaces/${workspaceId}/layers`)
    return response.data
  },

  async create(workspaceId: string, data: LayerCreateData): Promise<Layer> {
    const response = await api.post<Layer>(`/workspaces/${workspaceId}/layers`, data)
    return response.data
  },

  async get(workspaceId: string, layerId: string): Promise<Layer> {
    const response = await api.get<Layer>(`/workspaces/${workspaceId}/layers/${layerId}`)
    return response.data
  },

  async update(workspaceId: string, layerId: string, data: LayerUpdateData): Promise<Layer> {
    const response = await api.patch<Layer>(
      `/workspaces/${workspaceId}/layers/${layerId}`,
      data
    )
    return response.data
  },

  async delete(workspaceId: string, layerId: string): Promise<void> {
    await api.delete(`/workspaces/${workspaceId}/layers/${layerId}`)
  },

  async reingest(workspaceId: string, layerId: string): Promise<Layer> {
    const response = await api.post<Layer>(
      `/workspaces/${workspaceId}/layers/${layerId}/reingest`
    )
    return response.data
  },
}

export const catalogApi = {
  async search(q?: string, topic?: string): Promise<CatalogResult> {
    const response = await api.get<CatalogResult>('/catalog/tags', {
      params: { q: q || undefined, topic: topic || undefined },
    })
    return response.data
  },
}

export const assetApi = {
  async list(): Promise<LayerAsset[]> {
    const response = await api.get<LayerAsset[]>('/layer-assets')
    return response.data
  },

  async get(id: string): Promise<LayerAsset> {
    const response = await api.get<LayerAsset>(`/layer-assets/${id}`)
    return response.data
  },

  async create(data: LayerAssetWrite): Promise<LayerAsset> {
    const response = await api.post<LayerAsset>('/layer-assets', data)
    return response.data
  },

  async update(id: string, data: Partial<LayerAssetWrite>): Promise<LayerAsset> {
    const response = await api.patch<LayerAsset>(`/layer-assets/${id}`, data)
    return response.data
  },

  async delete(id: string): Promise<void> {
    await api.delete(`/layer-assets/${id}`)
  },

  /** Keep the definition of a layer of a stack as an asset. */
  async fromLayer(
    workspaceId: string,
    layerId: string,
    extra: { name?: string; description?: string | null; topic?: string | null } = {}
  ): Promise<LayerAsset> {
    const response = await api.post<LayerAsset>('/layer-assets/from-layer', {
      workspace_id: workspaceId,
      layer_id: layerId,
      ...extra,
    })
    return response.data
  },

  /** Build a layer from the asset in a stack. Counts against the layer quota. */
  async addToStack(id: string, workspaceId: string): Promise<Layer> {
    const response = await api.post<Layer>(`/layer-assets/${id}/layers`, {
      workspace_id: workspaceId,
    })
    return response.data
  },

  /** Bring a layer up to the asset's definition; rebuilds when the tags or the value tag differ. */
  async applyToLayer(id: string, workspaceId: string, layerId: string): Promise<Layer> {
    const response = await api.post<Layer>(
      `/layer-assets/${id}/apply/${workspaceId}/${layerId}`
    )
    return response.data
  },
}

export const previewApi = {
  async run(data: LayerPreviewRequest, signal?: AbortSignal): Promise<LayerPreview> {
    const response = await api.post<LayerPreview>('/layer-preview', data, { signal })
    return response.data
  },
}

export const statsApi = {
  /** Counts as one query against the quota, so call it on demand, not in a loop. */
  async get(workspaceId: string): Promise<StackStats> {
    const response = await api.get<StackStats>(`/workspaces/${workspaceId}/query/stats`)
    return response.data
  },
}

// --- Potential grid (the overlay map) ----------------------------------------

export interface PotentialGridLayer {
  layer_id: string
  name: string
  /** The weight this layer scores with in the stack (0 keeps it out). */
  weight: number
}

export interface PotentialGridCell {
  h3_index: string
  lat: number
  lon: number
  /** The H3 cell outline, [lat, lon] per corner. */
  boundary: [number, number][]
  /** Each layer's potential at this cell, 0 to 1, by layer id. */
  potentials: Record<string, number>
}

export interface PotentialGrid {
  workspace_id: string
  workspace_name: string
  resolution: number
  cells_evaluated: number
  layers: PotentialGridLayer[]
  cells: PotentialGridCell[]
  layers_not_ready: { layer_id: string; name: string; status: string }[]
  provenance: Provenance
}

export const potentialGridApi = {
  /** Counts as one query. Toggle layers client-side from the result; do not refetch. */
  async get(
    workspaceId: string,
    params?: { reach_m?: number; profile?: string }
  ): Promise<PotentialGrid> {
    const response = await api.get<PotentialGrid>(
      `/workspaces/${workspaceId}/query/potential-grid`,
      { params }
    )
    return response.data
  },
}

// --- Examples -----------------------------------------------------------------

export interface ExampleLayer {
  catalog_id: string
  name: string
  /** Why the layer is part of the example. */
  role: string
  tags: Record<string, string>
  polarity: Polarity
  reach_m: number | null
  max_count: number
}

export interface ExampleProfile {
  name: string
  description: string
  /** By catalog id. */
  weights: Record<string, number>
}

export interface ExampleQuestion {
  question: string
  /** The query that answers it: stats, top-cells, describe or score. */
  query: string
  arguments: Record<string, unknown>
}

export interface Example {
  id: string
  name: string
  summary: string
  description: string
  center_lat: number
  center_lon: number
  radius_km: number
  resolution: number
  layers: ExampleLayer[]
  profiles: ExampleProfile[]
  questions: ExampleQuestion[]
  /** The account's copy of the example, or null. */
  workspace_id: string | null
}

export interface Profile {
  name: string
  description: string | null
  /** By layer id. */
  weights: Record<string, number>
  updated_at: string
}

export interface ExampleSetup {
  /** False when the account already had the example; nothing was created then. */
  created: boolean
  example: Example
  workspace: Workspace
  layers: Layer[]
  profiles: Profile[]
}

export const exampleApi = {
  async list(): Promise<Example[]> {
    const response = await api.get<Example[]>('/examples')
    return response.data
  },

  /** Creates the example's stack, or returns the account's copy if it has one. */
  async setUp(id: string): Promise<ExampleSetup> {
    const response = await api.post<ExampleSetup>(`/examples/${id}`)
    return response.data
  },
}

export const profileApi = {
  async list(workspaceId: string): Promise<Profile[]> {
    const response = await api.get<Profile[]>(`/workspaces/${workspaceId}/profiles`)
    return response.data
  },
}

// --- Best places ----------------------------------------------------------------

export interface ScoreContribution {
  layer_id: string
  name: string
  weight: number
  reach_m: number
  nearest_distance_m: number | null
  count_within_reach: number
  potential: number
  contribution: number
}

export interface TopCell {
  h3_index: string
  lat: number
  lon: number
  score: number
  breakdown: ScoreContribution[]
}

/** Where the data behind an answer comes from. */
export interface Provenance {
  source: string | null
  license: string | null
  layers: {
    layer_id: string
    name: string
    source: string
    license: string | null
    /** UTC, without a time zone. */
    fetched_at: string | null
  }[]
}

export interface TopCells {
  profile: string | null
  /** The signed weight each layer was ranked with, by layer id. */
  weights: Record<string, number>
  resolution: number
  cells_evaluated: number
  cells: TopCell[]
  layers_not_ready: { layer_id: string; name: string; status: string }[]
  provenance: Provenance
}

export const topCellsApi = {
  /** Counts as one query against the quota, so call it on demand, not in a loop. */
  async get(workspaceId: string, params: { profile?: string; limit?: number }): Promise<TopCells> {
    const response = await api.get<TopCells>(`/workspaces/${workspaceId}/query/top-cells`, {
      params,
    })
    return response.data
  },
}
