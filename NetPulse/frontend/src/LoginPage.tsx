import { useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError } from './api'
import { useAuth } from './auth'

export function Brand() {
  return (
    <div className="brand">
      <span className="brand-mark" aria-hidden="true"><i /><i /><i /><i /></span>
      <span>NetPulse</span>
    </div>
  )
}

export function LoginPage() {
  const { signIn, expired } = useAuth()
  const [visible, setVisible] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (loading) return

    const form = event.currentTarget
    const fields = new FormData(form)
    const username = String(fields.get('username')).trim()
    const password = String(fields.get('password'))
    if (!username) {
      setError('Enter your username.')
      return
    }

    setError('')
    setLoading(true)
    try {
      await signIn(username, password)
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') return
      setError(error instanceof ApiError && [401, 422].includes(error.status)
        ? 'Unable to sign in with those credentials.'
        : 'Could not connect to NetPulse. Try again.')
    } finally {
      setVisible(false)
      const passwordInput = form.elements.namedItem('password') as HTMLInputElement
      passwordInput.value = ''
      setLoading(false)
    }
  }

  return (
    <main className="login">
      <section className="login-brand" aria-label="NetPulse">
        <Brand />
        <div className="login-art" aria-hidden="true">
          <span className="orbit orbit-outer" />
          <span className="orbit orbit-inner" />
          <span className="orbit-node node-top" />
          <span className="orbit-node node-right" />
          <span className="orbit-node node-bottom" />
          <span className="orbit-node node-left" />
          <span className="orbit-center"><i /><i /><i /><i /></span>
        </div>
        <p>Network device monitoring</p>
      </section>
      <section className="login-main" aria-labelledby="sign-in-title">
        <form className="login-form" onSubmit={submit}>
          <h1 id="sign-in-title">Sign in</h1>
          {expired && <p className="form-notice" role="status">Your session ended. Please sign in again.</p>}
          {error && <p className="form-error" role="alert">{error}</p>}
          <label className="field" htmlFor="username">
            Username
            <input id="username" name="username" autoComplete="username" required disabled={loading} />
          </label>
          <label className="field" htmlFor="password">
            Password
            <span className="password-field">
              <input id="password" name="password" autoComplete="current-password"
                type={visible ? 'text' : 'password'} required disabled={loading} />
              <button className="button button-quiet password-toggle" type="button"
                aria-controls="password" disabled={loading}
                onClick={() => setVisible(!visible)}>{visible ? 'Hide' : 'Show'}</button>
            </span>
          </label>
          <button className="button button-primary" disabled={loading} type="submit">
            {loading ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      </section>
    </main>
  )
}
