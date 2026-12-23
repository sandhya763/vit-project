// @vitest-environment jsdom
import { render, screen } from '@testing-library/react'
import { AxiosError } from 'axios'
import { MemoryRouter } from 'react-router-dom'
import { expect, test, vi } from 'vitest'
import { errorText } from './api'
import { AuthContext, Protected } from './auth'
import { connect } from './socket'

test('protected route enforces roles', () => {
  const value = { user: { id: '1', roles: ['auditor'] }, load: vi.fn(), logout: vi.fn() }
  render(<MemoryRouter><AuthContext.Provider value={value}><Protected roles={['investigator']}>secret</Protected></AuthContext.Provider></MemoryRouter>)
  expect(screen.queryByText('secret')).toBeNull()
  expect(screen.getByText('Access denied.')).toBeTruthy()
})

test('network errors are reported', () => {
  expect(errorText(new AxiosError('x'))).toBe('Cannot reach the server')
})

test('socket reconnects until stopped', () => {
  vi.useFakeTimers()
  const made: any[] = []
  vi.stubGlobal('WebSocket', class { onclose = () => {}; close() {} constructor() { made.push(this) } })
  const stop = connect('ws://test', () => null, vi.fn(), vi.fn())
  made[0].onclose()
  vi.advanceTimersByTime(1000)
  expect(made).toHaveLength(2)
  stop()
  made[1].onclose()
  vi.advanceTimersByTime(60000)
  expect(made).toHaveLength(2)
})
