import { api, write, watch, login, reader } from './transport.js'
import { dismiss, report, notice, syncModal } from './components/ui.js'

export const roomLink = code => '/?room=' + encodeURIComponent(code)
export const bookLink = id => '/?book=' + encodeURIComponent(id)
export const synopsisOf = id => api('books/' + encodeURIComponent(id) + '/synopsis')

// One live instance per open volume. Drafts never cross seats, generations,
// or recognition changes. Serialize refreshes so slow reads can't rewind play.
export function openTable(room, render) {
  const events = new AbortController()
  const base = 'instances/' + room.instanceId + '/'
  const table = 'tables/' + room.code + '/'
  let refreshTask, dirty, busy, listening
  const ctx = {
    room, base, state: null, local: {}, scope: new AbortController(), draw: () => render(ctx),
    stop: () => { events.abort(); ctx.scope.abort() },
    get: path => api(base + path, { signal: events.signal }),
    post: (path, body = {}, rev, method) => write(base + path, { ...body, generation: room.generation }, rev, method),
    table: (path, body = {}) => write(table + path, { ...body, generation: room.generation }, ctx.state.tableRev),
    change: (path, data, rev, method) => mutate(() => ctx.post(path, data, rev, method)),
    transition: op => ctx.change('transitions', { op }, ctx.state.tableRev),
    mutate, refresh
  }
  async function load() {
    let state
    try {
      state = await ctx.get('state')
    } catch (err) {
      if (err.status !== 401) throw err
      await login(reader().recovery)
      state = await ctx.get('state')
    }
    if (events.signal.aborted || busy) return
    ctx.local.sync?.('已同步')
    const old = ctx.state
    const changed = !old || ['seat','role','generation','policyRev'].some(k => old[k] !== state[k])
    const reset = changed || old.phase !== state.phase
    if (!reset && old.rev === state.rev && old.tableRev === state.tableRev) return
    if (reset) {
      ctx.scope.abort()
      ctx.scope = new AbortController()
      const finalView = !changed && old.phase === 'reading' && state.phase === 'epilogue'
      ctx.local = finalView ? { dir:ctx.local.dir } : {}
      ctx.turn = null
      delete ctx.scenario
      dismiss()
      notice('')
      // Keep the outgoing layout measurable until the synchronous phase handoff.
      // Clear it immediately when access changes or the next view needs async reads.
      if (changed || state.role === 'keeper' && state.phase === 'reading')
        document.querySelector('main').replaceChildren()
    }
    if (state.phase === 'reading' && state.role === 'keeper') {
      state.inbox = await ctx.get('keeper/inbox')
      ctx.scenario ||= await ctx.get('keeper/scenario')
    }
    if (events.signal.aborted || busy) return
    ctx.state = state
    syncModal(state)
    ctx.draw()
    if (state.phase === 'bound') events.abort()
    else if (!listening) {
      listening = true
      watch(base, events.signal, rev => {
        if (rev > ctx.state.rev) {
          ctx.local.sync?.('同步中')
          refresh().catch(error => { ctx.local.sync?.('连接中断'); report(error) })
        }
      }, async error => {
        ctx.local.sync?.('重新连接')
        try {
          if (error?.status === 401) await login(reader().recovery)
          const current = await api(table)
          if (current.instanceId !== room.instanceId) return location.reload()
          await refresh()
          if (error) location.reload()
        } catch (e) { report(e) }
      })
    }
  }
  function refresh() {
    dirty = true
    if (busy || events.signal.aborted) return Promise.resolve()
    if (!refreshTask) refreshTask = (async () => {
      try {
        while (dirty && !busy) {
          dirty = false
          await load()
        }
      } finally { refreshTask = null }
    })()
    return refreshTask
  }
  async function mutate(fn) {
    if (busy) return
    busy = true
    try { return await fn() }
    finally {
      busy = false
      await refresh()
    }
  }
  return ctx
}
