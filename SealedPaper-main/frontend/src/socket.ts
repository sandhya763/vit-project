export type Status = 'connecting' | 'open' | 'closed'
export function connect(url: string, token: () => string | null,
  onEvent: (e: { type: string }) => void, onStatus: (s: Status) => void) {
  let ws: WebSocket, timer: ReturnType<typeof setTimeout>, tries = 0, stopped = false
  const open = () => {
    onStatus('connecting')
    ws = new WebSocket(url)
    ws.onopen = () => { tries = 0; onStatus('open'); ws.send(JSON.stringify({ type: 'auth', token: token() })) }
    ws.onmessage = m => {
      try {
        const e = JSON.parse(m.data)
        if (typeof e?.type === 'string') onEvent(e)
      } catch { /* ignore malformed frames */ }
    }
    ws.onclose = () => {
      onStatus('closed')
      if (!stopped) timer = setTimeout(open, Math.min(30000, 1000 * 2 ** tries++))
    }
  }
  open()
  return () => { stopped = true; clearTimeout(timer); ws.close() }
}
