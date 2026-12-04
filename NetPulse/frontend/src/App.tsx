import { useCallback, useEffect, useRef, useState } from 'react'
import { AnalyticsPanels } from './AnalyticsPanels'
import { errorMessage } from './api'
import type { Device, DeviceStatus, Filters, NetPulseApi, Profile } from './api'
import { useAuth } from './auth'
import { DeviceForm, deviceTypes } from './DeviceForm'
import type { Registration } from './DeviceForm'
import { Brand, LoginPage } from './LoginPage'

const emptyFilters: Filters = { search: '', status: '', device_type: '' }

type Resource<T> =
  | { status: 'loading' }
  | { status: 'ready'; data: T }
  | { status: 'error'; message: string }

type Write =
  | { kind: 'register'; device: Registration }
  | { kind: 'status'; device: Device; status: DeviceStatus }

function useResource<T>(load: (signal: AbortSignal) => Promise<T>, version: number): Resource<T> {
  const [resource, setResource] = useState<Resource<T>>({ status: 'loading' })

  useEffect(() => {
    const operation = new AbortController()
    setResource({ status: 'loading' })
    void load(operation.signal).then(
      data => {
        if (!operation.signal.aborted) setResource({ status: 'ready', data })
      },
      error => {
        if (!operation.signal.aborted) setResource({ status: 'error', message: errorMessage(error) })
      },
    )
    return () => operation.abort()
  }, [load, version])

  return resource
}

function LoadMessage({ resource, loadingText, retry }: {
  resource: Resource<unknown>
  loadingText: string
  retry: () => void
}) {
  if (resource.status === 'loading') return <p className="section-message" role="status">{loadingText}</p>
  if (resource.status !== 'error') return null

  return (
    <div className="section-message section-error">
      <p role="alert">{resource.message}</p>
      <button className="button button-secondary" type="button" onClick={retry}>Retry</button>
    </div>
  )
}

function Dashboard({ api, profile, signOut }: {
  api: NetPulseApi
  profile: Profile
  signOut: () => void
}) {
  const isAdmin = profile.role === 'admin'
  const [filters, setFilters] = useState<Filters>(emptyFilters)
  const [version, setVersion] = useState(0)
  const [showForm, setShowForm] = useState(false)
  const [pendingWrite, setPendingWrite] = useState<Write | null>(null)
  const [formError, setFormError] = useState('')
  const [registrationNotice, setRegistrationNotice] = useState('')
  const [statusFeedback, setStatusFeedback] = useState<{ text: string; isError: boolean } | null>(null)
  const writeRequest = useRef<AbortController | null>(null)

  useEffect(() => () => writeRequest.current?.abort(), [])

  const loadInventory = useCallback((signal: AbortSignal) => api.listDevices(filters, signal), [api, filters])
  const inventory = useResource(loadInventory, version)
  const summary = useResource(api.summary, version)
  const analytics = useResource(api.analytics, version)
  const filtered = Boolean(filters.search.trim() || filters.status || filters.device_type)

  function refresh() {
    setVersion(previous => previous + 1)
  }

  async function writeDevice(write: Write) {
    if (!isAdmin || writeRequest.current) return

    const operation = new AbortController()
    writeRequest.current = operation
    setPendingWrite(write)
    setRegistrationNotice('')
    setStatusFeedback(null)
    setFormError('')

    try {
      const result = write.kind === 'register'
        ? await api.addDevice(write.device, operation.signal)
        : await api.updateStatus(write.device.device_id, write.status, operation.signal)

      if (operation.signal.aborted) return
      if (write.kind === 'register') {
        setShowForm(false)
        setRegistrationNotice(`${result.name} was added.`)
      } else {
        setStatusFeedback({ text: `${result.name} is now ${result.status}.`, isError: false })
      }
      refresh()
    } catch (error) {
      if (operation.signal.aborted) return
      if (write.kind === 'register') setFormError(errorMessage(error))
      else setStatusFeedback({ text: errorMessage(error), isError: true })
    } finally {
      if (writeRequest.current === operation) writeRequest.current = null
      if (!operation.signal.aborted) setPendingWrite(null)
    }
  }

  function changeFilter<K extends keyof Filters>(key: K, value: Filters[K]) {
    setFilters(previous => ({ ...previous, [key]: value }))
  }

  const counts = summary.status === 'ready' ? summary.data : null
  const stats = [
    { className: 'total', label: 'Total devices', count: counts?.total_devices },
    { className: 'online', label: 'Online devices', count: counts?.online_count },
    { className: 'offline', label: 'Offline devices', count: counts?.offline_count },
  ]

  return (
    <div className="dashboard">
      <header className="app-header">
        <div className="header-inner">
          <Brand />
          <div className="session-controls">
            <div className="session-account">
              <strong>{profile.username}</strong>
              <span className="role-badge">{isAdmin ? 'Admin' : 'Viewer'}</span>
            </div>
            <button className="button button-secondary" type="button" onClick={signOut}>Log out</button>
          </div>
        </div>
      </header>

      <main className="workspace">
        <div className="page-heading">
          <h1>Network overview</h1>
          {isAdmin && (
            <button
              className="button button-primary"
              type="button"
              disabled={pendingWrite !== null}
              onClick={() => { setFormError(''); setShowForm(true) }}
            >
              <span aria-hidden="true">+</span> Add Device
            </button>
          )}
        </div>

        {registrationNotice && <p className="form-notice" role="status">{registrationNotice}</p>}

        <section className="summary-section" aria-label="Device summary">
          <div className="summary-grid">
            {stats.map(stat => (
              <div className={`summary-card ${stat.className}`} key={stat.label}>
                <span className="summary-label">{stat.label}</span>
                <strong className="summary-value">{stat.count ?? '—'}</strong>
              </div>
            ))}
          </div>
          {summary.status !== 'ready' && (
            <div className="summary-feedback">
              <LoadMessage resource={summary} loadingText="Loading device totals…" retry={refresh} />
            </div>
          )}
        </section>

        {analytics.status === 'ready' ? <AnalyticsPanels analytics={analytics.data} /> : (
          <section className="panel" aria-labelledby="analytics-title">
            <div className="panel-heading"><h2 id="analytics-title">Analytics</h2></div>
            <LoadMessage resource={analytics} loadingText="Loading analytics…" retry={refresh} />
          </section>
        )}

        <section className="panel inventory" aria-labelledby="inventory-title">
          <div className="panel-heading">
            <h2 id="inventory-title">Device inventory</h2>
            {inventory.status === 'ready' && (
              <span className="inventory-count">{inventory.data.length} shown</span>
            )}
          </div>

          <div className="filters">
            <label className="field" htmlFor="inventory-search">
              Search
              <input
                id="inventory-search"
                type="search"
                placeholder="Name, ID, or IP address"
                maxLength={256}
                value={filters.search}
                onChange={event => changeFilter('search', event.target.value)}
              />
            </label>
            <label className="field" htmlFor="inventory-status">
              Status
              <select
                id="inventory-status"
                value={filters.status}
                onChange={event => changeFilter('status', event.target.value as Filters['status'])}
              >
                <option value="">All statuses</option>
                <option value="online">Online</option>
                <option value="offline">Offline</option>
              </select>
            </label>
            <label className="field" htmlFor="inventory-type">
              Device type
              <select
                id="inventory-type"
                value={filters.device_type}
                onChange={event => changeFilter('device_type', event.target.value as Filters['device_type'])}
              >
                <option value="">All types</option>
                {deviceTypes.map(type => <option key={type.value} value={type.value}>{type.label}</option>)}
              </select>
            </label>
            <button
              className="button button-secondary"
              type="button"
              disabled={!filters.search && !filters.status && !filters.device_type}
              onClick={() => setFilters(emptyFilters)}
            >
              Clear Filters
            </button>
          </div>

          {statusFeedback && (
            <p
              className={statusFeedback.isError ? 'form-error' : 'form-notice'}
              role={statusFeedback.isError ? 'alert' : 'status'}
            >
              {statusFeedback.text}
            </p>
          )}

          {inventory.status !== 'ready' ? (
            <LoadMessage resource={inventory} loadingText="Loading network devices…" retry={refresh} />
          ) : inventory.data.length === 0 ? (
            <p className="section-message">{filtered ? 'No devices match these filters.' : 'No devices registered yet.'}</p>
          ) : (
            <div className="table-wrap" tabIndex={0} role="region" aria-label="Device inventory table">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Device ID</th>
                    <th scope="col">Name</th>
                    <th scope="col">Type</th>
                    <th scope="col">IP address</th>
                    <th scope="col">Status</th>
                    {isAdmin && <th scope="col">Actions</th>}
                  </tr>
                </thead>
                <tbody>
                  {inventory.data.map(device => {
                    const nextStatus = device.status === 'online' ? 'offline' : 'online'
                    const changing = pendingWrite?.kind === 'status' && pendingWrite.device.device_id === device.device_id
                    return (
                      <tr key={device.device_id}>
                        <td className="device-id">{device.device_id}</td>
                        <th scope="row">{device.name}</th>
                        <td><span className="type-badge">{device.device_type}</span></td>
                        <td className="device-ip">{device.ip_address}</td>
                        <td>
                          <span className={`status-badge ${device.status}`}>
                            {device.status === 'online' ? 'Online' : 'Offline'}
                          </span>
                        </td>
                        {isAdmin && (
                          <td>
                            <button
                              className="button button-quiet status-action"
                              type="button"
                              aria-label={`Set ${device.name} ${nextStatus}`}
                              disabled={pendingWrite !== null}
                              onClick={() => void writeDevice({ kind: 'status', device, status: nextStatus })}
                            >
                              {changing ? 'Updating…' : `Set ${nextStatus}`}
                            </button>
                          </td>
                        )}
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>

      {isAdmin && showForm && (
        <DeviceForm
          pending={pendingWrite?.kind === 'register'}
          error={formError}
          onClose={() => setShowForm(false)}
          onSubmit={device => writeDevice({ kind: 'register', device })}
        />
      )}
    </div>
  )
}

export function App() {
  const { api, profile, signOut } = useAuth()
  if (!api || !profile) return <LoginPage />
  return <Dashboard api={api} profile={profile} signOut={signOut} />
}
