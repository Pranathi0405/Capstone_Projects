export type DeviceStatus = 'online' | 'offline'
export type DeviceType = 'router' | 'switch' | 'server'
export type Role = 'admin' | 'viewer'

export interface Device {
  device_id: string
  name: string
  device_type: string
  ip_address: string
  status: DeviceStatus
}

export interface DeviceSummary {
  total_devices: number
  online_count: number
  offline_count: number
  device_types: string[]
}

export interface Filters {
  search: string
  status: DeviceStatus | ''
  device_type: DeviceType | ''
}

export interface TypeCounts {
  device_type: string
  total_devices: number
  online_count: number
  offline_count: number
}

export interface AlertCount {
  device_id: string
  device_name: string
  alert_count: number
}

export interface Alert {
  id: number
  device_id: string
  device_name: string
  message: string
  created_at: string
}

export interface Analytics {
  total_devices: number
  online_count: number
  offline_count: number
  counts_by_type: TypeCounts[]
  counts_by_status: { status: DeviceStatus; device_count: number }[]
  total_alerts: number
  alert_counts_by_device: AlertCount[]
  repeated_alert_devices: AlertCount[]
  latest_alerts: Alert[]
}

export interface Profile {
  username: string
  role: Role
  is_active: boolean
  created_at: string
}

interface Credentials {
  username: string
  password: string
}

interface AccessToken {
  access_token: string
  token_type: 'bearer'
}

export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`Request failed with HTTP ${status}`)
  }
}

export function errorMessage(error: unknown) {
  if (error instanceof ApiError) {
    switch (error.status) {
      case 403: return 'You do not have permission to perform this action.'
      case 404: return 'The requested record is no longer available.'
      case 409: return 'A device with this ID already exists.'
      case 422: return 'Check the device details and try again.'
      default: return 'NetPulse could not complete the request. Try again.'
    }
  }
  return 'Could not connect to NetPulse. Try again.'
}

async function request<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(options.headers)
  headers.set('Accept', 'application/json')
  if (options.body) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const response = await fetch(`/api${path}`, {
    ...options, headers, cache: 'no-store', redirect: 'error',
  })
  if (!response.ok) throw new ApiError(response.status)
  return response.json() as Promise<T>
}

export async function startSession(credentials: Credentials, signal: AbortSignal) {
  const token = await request<AccessToken>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(credentials),
    signal,
  })
  const profile = await request<Profile>('/auth/me', { signal }, token.access_token)
  return { token: token.access_token, profile }
}

export function createApi(token: string, expireSession: () => void) {
  async function authenticated<T>(path: string, options: RequestInit) {
    try {
      return await request<T>(path, options, token)
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) expireSession()
      throw error
    }
  }

  return {
    listDevices(filters: Filters, signal: AbortSignal) {
      const query = new URLSearchParams()
      if (filters.search.trim()) query.set('search', filters.search.trim())
      if (filters.status) query.set('status', filters.status)
      if (filters.device_type) query.set('device_type', filters.device_type)
      return authenticated<Device[]>(`/devices${query.size ? `?${query}` : ''}`, { signal })
    },
    summary(signal: AbortSignal) {
      return authenticated<DeviceSummary>('/devices/summary', { signal })
    },
    analytics(signal: AbortSignal) {
      return authenticated<Analytics>('/analytics/devices', { signal })
    },
    addDevice(device: Device & { device_type: DeviceType }, signal: AbortSignal) {
      return authenticated<Device>('/devices', {
        method: 'POST', body: JSON.stringify(device), signal,
      })
    },
    updateStatus(deviceId: string, status: DeviceStatus, signal: AbortSignal) {
      return authenticated<Device>(`/devices/${encodeURIComponent(deviceId)}/status`, {
        method: 'PATCH', body: JSON.stringify({ status }), signal,
      })
    },
  }
}

export type NetPulseApi = ReturnType<typeof createApi>
