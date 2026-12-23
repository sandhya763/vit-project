import axios from 'axios'

const baseURL = import.meta.env.VITE_API_URL
export const api = axios.create({ baseURL, timeout: 60000 })
let access: string | null = null
export const getAccess = () => access
export function setTokens(a: string | null, r: string | null) {
  access = a
  if (r) sessionStorage.setItem('refresh', r)
  else sessionStorage.removeItem('refresh')
}

api.interceptors.request.use(c => {
  if (access) c.headers.Authorization = `Bearer ${access}`
  return c
})

let refreshing: Promise<void> | null = null
export function refresh() {
  refreshing ??= axios
    .post(`${baseURL}/auth/refresh`, { refresh_token: sessionStorage.getItem('refresh') })
    .then(r => setTokens(r.data.access_token, r.data.refresh_token ?? sessionStorage.getItem('refresh')))
    .catch(e => { setTokens(null, null); window.dispatchEvent(new Event('signed-out')); throw e })
    .finally(() => { refreshing = null })
  return refreshing
}

api.interceptors.response.use(undefined, async error => {
  const c = error.config
  if (error.response?.status === 401 && !c._retried && !c.url.startsWith('/auth/')) {
    c._retried = true
    await refresh()
    return api(c)
  }
  throw error
})

export function errorText(e: unknown): string {
  if (!axios.isAxiosError(e)) return 'Unexpected error'
  if (!e.response) return 'Cannot reach the server'
  const { status, data } = e.response
  if (status === 403) return 'You do not have permission for this action'
  return typeof data?.detail === 'string' ? data.detail : `Request failed (${status})`
}
