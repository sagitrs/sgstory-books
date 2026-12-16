// Only the session bearer authenticates a request. Even media and downloads
// go through fetch so neither browser history nor links contain credentials.
let session = JSON.parse(sessionStorage.getItem('reader') || 'null')
export const reader = () => session
export const remembered = () => localStorage.getItem('recovery')

async function request(path, { body, rev, method, signal } = {}) {
  const headers = {}
  if (session && path !== 'sessions') headers.Authorization = 'Bearer ' + session.token
  if (body) headers['Content-Type'] = 'application/json'
  if (rev != null) headers['If-Match'] = '"' + rev + '"'
  const res = await fetch('/api/v1/' + path, {
    method: method || (body ? 'POST' : 'GET'), headers, signal, body: JSON.stringify(body)
  })
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}))
    throw Object.assign(new Error(detail.code || res.statusText), detail, { status: res.status })
  }
  return res
}

export const api = async (path, options) => (await request(path, options)).json()
export const blob = async (path, signal) => (await request(path, { signal })).blob()
export const write = (path, data, rev, method) => api(path, {
  body: { ...data, requestId: crypto.randomUUID() }, rev, method
})

export async function login(recovery) {
  const result = await api('sessions', { body: recovery ? { recovery } : { remember: true } })
  session = { ...result, recovery: recovery || result.recovery }
  sessionStorage.setItem('reader', JSON.stringify(session))
}
export async function bootstrap() {
  if (!session) await login(remembered())
}

export async function watch(path, signal, changed, offline) {
  let delay = 800
  while (!signal.aborted) {
    try {
      const res = await request(path + 'events', { signal })
      const stream = res.body.pipeThrough(new TextDecoderStream()).getReader()
      let buffer = ''
      while (!signal.aborted) {
        const { value, done } = await stream.read()
        if (done) break
        buffer += value
        const lines = buffer.split('\n')
        buffer = lines.pop()
        for (const line of lines) {
          if (line.startsWith('data:')) {
            delay = 800
            changed(JSON.parse(line.slice(5)).rev)
          }
        }
      }
    } catch (error) {
      if (signal.aborted) return
      if ([401, 404].includes(error.status)) return offline(error)
    }
    if (signal.aborted) return
    await new Promise(resolve => setTimeout(resolve, delay))
    delay = Math.min(delay * 2, 12000)
    if (!signal.aborted) await offline()
  }
}
