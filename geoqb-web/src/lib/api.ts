import axios from 'axios'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'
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
  created_at: string
  updated_at: string
  layer_count: number
}

export type LayerStatus = 'pending' | 'processing' | 'completed' | 'failed'

export interface Layer {
  id: string
  workspace_id: string
  name: string
  layer_type: string
  tags: Record<string, string>
  bbox: number[]
  resolution: number
  polarity: 'positive' | 'negative'
  weight: number
  status: LayerStatus
  error_message: string | null
  feature_count: number
  ingestion_started_at: string | null
  ingestion_completed_at: string | null
  metadata: Record<string, unknown> | null
  created_at: string
  updated_at: string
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
}

export interface LayerCreateData {
  name: string
  layer_type: string
  tags: Record<string, string>
  bbox: number[]
  resolution: number
}

function getToken(): string | null {
  if (typeof window === 'undefined') return null
  return window.localStorage.getItem(TOKEN_KEY)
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
