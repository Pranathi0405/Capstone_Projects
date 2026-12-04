import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import type { DeviceStatus, DeviceType } from './api'

export const deviceTypes = [
  { value: 'router', label: 'Router' },
  { value: 'switch', label: 'Switch' },
  { value: 'server', label: 'Server' },
] as const

export interface Registration {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

interface DeviceFormProps {
  pending: boolean
  error: string
  onClose: () => void
  onSubmit: (device: Registration) => Promise<void>
}

export function DeviceForm({ pending, error, onClose, onSubmit }: DeviceFormProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [validation, setValidation] = useState('')

  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    return () => element?.close()
  }, [])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return

    const form = new FormData(event.currentTarget)
    const deviceId = String(form.get('device_id')).trim()
    const name = String(form.get('name')).trim()
    const ipAddress = String(form.get('ip_address')).trim()
    const octets = ipAddress.split('.')
    if (!/^[a-zA-Z0-9_-]{1,64}$/.test(deviceId)) {
      setValidation('Enter a device ID using up to 64 letters, numbers, underscores, or hyphens.')
      return
    }
    if (!name || name.length > 100) {
      setValidation('Enter a device name of up to 100 characters.')
      return
    }
    if (octets.length !== 4 || !octets.every(octet => /^(0|[1-9]\d{0,2})$/.test(octet) && Number(octet) < 256)) {
      setValidation('Enter a valid IPv4 address, such as 192.168.80.10.')
      return
    }

    setValidation('')
    void onSubmit({
      device_id: deviceId,
      name,
      device_type: form.get('device_type') as DeviceType,
      ip_address: ipAddress,
      status: form.get('status') as DeviceStatus,
    })
  }

  return (
    <dialog className="device-dialog" ref={dialog} aria-labelledby="add-device-title"
      onCancel={event => { event.preventDefault(); if (!pending) onClose() }}>
      <form onSubmit={submit}>
        <h2 id="add-device-title">Add Device</h2>
        {(validation || error) && <p className="form-error" role="alert">{validation || error}</p>}
        <fieldset disabled={pending}>
          <label className="field" htmlFor="device-id">
            Device ID
            <input id="device-id" name="device_id" maxLength={64} required />
          </label>
          <label className="field" htmlFor="device-name">
            Device name
            <input id="device-name" name="name" maxLength={100} required />
          </label>
          <label className="field" htmlFor="device-type">
            Device type
            <select id="device-type" name="device_type" defaultValue="" required>
              <option value="" disabled>Select a type</option>
              {deviceTypes.map(({ value, label }) => <option value={value} key={value}>{label}</option>)}
            </select>
          </label>
          <label className="field" htmlFor="device-ip">
            IPv4 address
            <input id="device-ip" name="ip_address" maxLength={15} placeholder="192.168.80.10" required />
          </label>
          <label className="field" htmlFor="device-status">
            Initial status
            <select id="device-status" name="status" defaultValue="online">
              <option value="online">Online</option>
              <option value="offline">Offline</option>
            </select>
          </label>
        </fieldset>
        <div className="form-actions">
          <button className="button button-secondary" type="button" onClick={onClose} disabled={pending}>Cancel</button>
          <button className="button button-primary" type="submit" disabled={pending}>{pending ? 'Adding…' : 'Add Device'}</button>
        </div>
      </form>
    </dialog>
  )
}
