import { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { createApi, startSession } from './api'
import type { NetPulseApi, Profile } from './api'

interface AuthContextValue {
  profile: Profile | null
  api: NetPulseApi | null
  expired: boolean
  signIn: (username: string, password: string) => Promise<void>
  signOut: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Awaited<ReturnType<typeof startSession>> | null>(null)
  const [expired, setExpired] = useState(false)
  const currentSession = useRef(session)
  const pendingLogin = useRef<AbortController | null>(null)

  useEffect(() => () => pendingLogin.current?.abort(), [])

  async function signIn(username: string, password: string) {
    pendingLogin.current?.abort()
    const operation = new AbortController()
    pendingLogin.current = operation
    try {
      const credentials = await startSession({ username, password }, operation.signal)
      if (operation.signal.aborted) return
      currentSession.current = credentials
      setSession(credentials)
      setExpired(false)
    } finally {
      if (pendingLogin.current === operation) pendingLogin.current = null
    }
  }

  function signOut() {
    pendingLogin.current?.abort()
    currentSession.current = null
    setSession(null)
    setExpired(false)
  }

  const api = useMemo(() => {
    if (!session) return null
    return createApi(session.token, () => {
      if (currentSession.current !== session) return
      currentSession.current = null
      setSession(null)
      setExpired(true)
    })
  }, [session])

  return (
    <AuthContext.Provider value={{
      profile: session?.profile ?? null, api, expired, signIn, signOut,
    }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('The AuthProvider is missing.')
  return auth
}
