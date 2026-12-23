import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { useForm } from 'react-hook-form'
import { Navigate } from 'react-router-dom'
import { z } from 'zod'
import { api, errorText, refresh, setTokens } from './api'

type User = { id: string; roles: string[] }
type Ctx = { user: User | null; load(): Promise<void>; logout(): Promise<void> }
export const AuthContext = createContext<Ctx>(null!)
export const useAuth = () => useContext(AuthContext)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(false)
  const cache = useQueryClient()
  const clear = () => { setUser(null); cache.clear() }
  const load = async () => setUser((await api.get('/auth/me')).data)
  const logout = async () => {
    try { await api.post('/auth/logout', { refresh_token: sessionStorage.getItem('refresh') }) }
    finally { setTokens(null, null); clear() }
  }
  useEffect(() => {
    window.addEventListener('signed-out', clear)
    const start = sessionStorage.getItem('refresh') ? refresh().then(load) : Promise.resolve()
    start.catch(() => {}).finally(() => setReady(true))
    return () => window.removeEventListener('signed-out', clear)
  }, [])
  if (!ready) return <p className="p-6">Loading session…</p>
  return <AuthContext.Provider value={{ user, load, logout }}>{children}</AuthContext.Provider>
}

export function Protected({ roles, children }: { roles?: string[]; children: ReactNode }) {
  const { user } = useAuth()
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.some(r => user.roles.includes(r))) return <p className="card">Access denied.</p>
  return <>{children}</>
}

const schema = z.object({ email: z.string().email(), password: z.string().min(1, 'Required'), code: z.string() })

export function Login() {
  const { user, load } = useAuth()
  const [mfa, setMfa] = useState<string | null>(null)
  const [error, setError] = useState('')
  const { register, handleSubmit, formState: f } = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema), defaultValues: { email: '', password: '', code: '' } })
  if (user) return <Navigate to="/" replace />
  const submit = handleSubmit(async ({ email, password, code }) => {
    setError('')
    try {
      const { data } = mfa
        ? await api.post('/auth/mfa/verify', { mfa_token: mfa, code })
        : await api.post('/auth/login', { email, password })
      if (data.mfa_required) return setMfa(data.mfa_token)
      setTokens(data.access_token, data.refresh_token)
      await load()
    } catch (e) { setError(errorText(e)) }
  })
  return (
    <form onSubmit={submit} className="card mx-auto mt-24 max-w-sm space-y-3">
      <h1 className="text-xl font-semibold">SealedPaper sign in</h1>
      {mfa
        ? <label className="block">Verification code<input className="input" inputMode="numeric" autoComplete="one-time-code" {...register('code')} /></label>
        : <>
            <label className="block">Email<input className="input" {...register('email')} /></label>
            <label className="block">Password<input className="input" type="password" {...register('password')} /></label>
          </>}
      <p role="alert" className="text-sm text-red-700">{error || f.errors.email?.message || f.errors.password?.message}</p>
      <button className="btn w-full" disabled={f.isSubmitting}>{mfa ? 'Verify' : 'Sign in'}</button>
    </form>
  )
}
