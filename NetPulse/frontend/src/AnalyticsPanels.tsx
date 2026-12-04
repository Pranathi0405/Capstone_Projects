import type { Analytics } from './api'
import { deviceTypes } from './DeviceForm'

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

export function AnalyticsPanels({ analytics }: { analytics: Analytics }) {
  const knownTypes = new Set<string>(deviceTypes.map(type => type.value))
  const typeRows = [
    ...deviceTypes.map(type => ({
      label: type.label,
      device_type: type.value,
      total_devices: 0,
      online_count: 0,
      offline_count: 0,
      ...analytics.counts_by_type.find(row => row.device_type === type.value),
    })),
    ...analytics.counts_by_type
      .filter(row => !knownTypes.has(row.device_type))
      .map(row => ({ ...row, label: row.device_type || 'Unspecified' })),
  ]

  return (
    <div className="analytics-grid">
      <section className="panel" aria-labelledby="device-analytics-title">
        <div className="panel-heading"><h2 id="device-analytics-title">Device analytics</h2></div>
        <div className="panel-body">
          {analytics.total_devices === 0 ? <p className="section-message">Register devices to see their distribution.</p> : (
            <ul className="type-rows">
              {typeRows.map(row => {
                const total = row.total_devices || 1
                return (
                  <li className="type-row" key={row.device_type}>
                    <div className="type-heading"><strong>{row.label}</strong><span>{row.total_devices}</span></div>
                    <div className="status-bar" aria-hidden="true">
                      <span className="bar-online" style={{ width: `${100 * row.online_count / total}%` }} />
                      <span className="bar-offline" style={{ width: `${100 * row.offline_count / total}%` }} />
                    </div>
                    <div className="type-counts">
                      <span>{row.online_count} online</span>
                      <span>{row.offline_count} offline</span>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      </section>

      <section className="panel" aria-labelledby="alert-analytics-title">
        <div className="panel-heading"><h2 id="alert-analytics-title">Alert analytics</h2></div>
        <div className="panel-body">
          <div className="alert-metrics">
            <div className="alert-metric"><span>Total alerts</span><strong>{analytics.total_alerts}</strong></div>
            <div className="alert-metric">
              <span>Devices with repeated alerts</span>
              <strong>{analytics.repeated_alert_devices.length}</strong>
            </div>
          </div>

          <h3>Repeated-alert devices</h3>
          {analytics.repeated_alert_devices.length === 0 ? <p className="section-message">No repeated alerts.</p> : (
            <div className="table-wrap" tabIndex={0} role="region" aria-label="Repeated-alert devices table">
              <table className="data-table table-compact">
                <thead><tr><th scope="col">Device ID</th><th scope="col">Name</th><th scope="col">Alerts</th></tr></thead>
                <tbody>
                  {analytics.repeated_alert_devices.map(device => (
                    <tr key={device.device_id}>
                      <td className="device-id">{device.device_id}</td>
                      <th scope="row">{device.device_name}</th>
                      <td>{device.alert_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <h3>Latest alerts</h3>
          {analytics.latest_alerts.length === 0 ? <p className="section-message">No alerts recorded yet.</p> : (
            <ul className="latest-alerts">
              {analytics.latest_alerts.map(alert => (
                <li className="latest-alert" key={alert.id}>
                  <div className="alert-title">
                    <strong>{alert.device_name}</strong>
                    <time className="alert-date" dateTime={alert.created_at}>
                      {dateFormat.format(new Date(alert.created_at))}
                    </time>
                  </div>
                  <p>{alert.message}</p>
                  <span className="alert-device">{alert.device_id}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  )
}
