import { QueryClient, QueryClientProvider, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import { getAccess } from './api'
import { AuthProvider, Login, Protected, useAuth } from './auth'
import './index.css'
import { Investigation, Investigations } from './pages'
import { connect, type Status } from './socket'

function Shell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()
  const cache = useQueryClient()
  const [live, setLive] = useState<Status>('closed')
  const [events, setEvents] = useState<string[]>([])
  useEffect(() => connect(import.meta.env.VITE_WS_URL, getAccess, e => {
    setEvents(list => [`${new Date().toLocaleTimeString()} ${e.type}`, ...list].slice(0, 5))
    cache.invalidateQueries()
  }, setLive), [cache])
  return <div className="min-h-screen md:flex">
    <nav className="bg-slate-900 p-4 text-white md:w-52">
      <p className="font-semibold">SealedPaper</p>
      {user!.roles.some(r => r === 'investigator' || r === 'auditor') && <Link className="mt-3 block" to="/">Investigations</Link>}
    </nav>
    <main className="min-w-0 flex-1 space-y-4 p-4">
      <header className="flex justify-between text-sm">
        <span>Live updates: {live}</span>
        <button className="underline" onClick={logout}>Sign out</button>
      </header>
      {events.length > 0 && <ul className="card text-sm" aria-live="polite">{events.map((e, i) => <li key={i}>{e}</li>)}</ul>}
      {children}
    </main>
  </div>
}

const page = (el: ReactNode) => <Protected><Shell><Protected roles={['investigator', 'auditor']}>{el}</Protected></Shell></Protected>

createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={new QueryClient()}><BrowserRouter><AuthProvider><Routes>
    <Route path="/login" element={<Login />} />
    <Route path="/" element={page(<Investigations />)} />
    <Route path="/investigations/:id" element={page(<Investigation />)} />
  </Routes></AuthProvider></BrowserRouter></QueryClientProvider>)
