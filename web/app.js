import { api, bootstrap, reader, remembered, login } from './transport.js'
import { synopsisOf, openTable } from './store.js'
import { h, div, row, p, btn, field, input, form, submit, modal, dismiss, report, notice } from './components/ui.js'
import { desk, invited } from './phases/desk.js'
import { synopsis } from './phases/synopsis.js'
import { casting } from './phases/casting.js'
import { reading } from './phases/reading.js'
import { epilogue } from './phases/epilogue.js'
import { bound } from './phases/bound.js'
import { ambience, soundOn, toggleSound } from './slots/host.js'

const main = document.querySelector('main')
const mast = document.querySelector('#mast')
const dialog = document.querySelector('dialog')
let live, stage
const preferences = [['contrast','高对比'],['large','大字'],['quiet-motion','减少动态']]
for (const [key] of preferences) document.documentElement.classList.toggle(key, localStorage.getItem(key) === '1')

function settings() {
  const remember = h('input', { type: 'checkbox', checked: !!remembered(),
    onchange: () => {
      if (remember.checked) localStorage.setItem('recovery',reader().recovery)
      else localStorage.removeItem('recovery')
    } })
  const recovery = input('recovery','恢复书签','',100)
  recovery.autocomplete = 'off'
  modal('阅读设置',div('settings', preferences.map(([key,text]) => btn(text, el => {
    const on = document.documentElement.classList.toggle(key)
    localStorage.setItem(key, on ? '1' : '0')
    el.ariaPressed = String(on)
  }, '', { 'aria-pressed': document.documentElement.classList.contains(key) })),
  reader() && [h('h3',null,'访客书签'),p('关掉标签页前，请保存书签，以便找回席位和藏本。书签等同于钥匙，请勿分享。'),
    field('在这台设备记住我',remember),
    btn('显示我的书签', el => el.replaceWith(h('code',null,reader().recovery)))],
  form(async data => {
    if (reader() && !confirm('恢复后将切换访客，请先保存现在的书签。')) return
    await login(data.recovery.trim())
    if (remember.checked) localStorage.setItem('recovery', reader().recovery)
    else localStorage.removeItem('recovery')
    location.reload()
  },recovery,submit('恢复书签'))))
}
function header() {
  mast.replaceChildren(btn('故事书', () => location.assign('/'), 'brand', { title: '我的书架' }),
    live ? h('small',null,'桌号 ' + live.room.code) : '',
    row(btn(soundOn() ? '声音 开' : '声音 关', el => {
      toggleSound(live)
      el.textContent = soundOn() ? '声音 开' : '声音 关'
    }, 'link'), btn('设置', settings,'link')))
}
function mount(next, content) {
  const changed = stage !== next
  const active = document.activeElement
  const key = active?.name || active?.getAttribute('aria-label') || active?.textContent
  const offset = active?.selectionStart
  const old = stage
  stage = next
  main.replaceChildren(content)
  if (changed) {
    header()
    main.focus({ preventScroll: true })
    window.scrollTo(0,0)
    const motion = next === 'closed' ? 'close' : old === 'invite' || !old ? 'open' : 'turn'
    content.classList.add('motion-' + motion)
    notice(({ synopsis: '序言', casting: '出场角色', reading: '第一章', epilogue: '全书终', bound: '已装订' })[next] || '')
  } else if (active && !active.isConnected && key) {
    const target = Array.from(main.querySelectorAll('input,select,textarea,button')).find(v =>
      (v.name || v.getAttribute('aria-label') || v.textContent) === key)
    target?.focus({ preventScroll: true })
    if (offset != null && target?.setSelectionRange) target.setSelectionRange(offset,offset)
  }
}
function draw(ctx) {
  const { state: s, room } = ctx
  ctx.turn = null
  ambience(s.phase === 'reading' ? ctx : null)
  if (ctx.local.lookBack || ['cover','synopsis'].includes(s.phase)) {
    mount('synopsis', synopsis({ book: s.book, room, ctx }))
  } else if (s.phase === 'casting') mount('casting', casting(ctx))
  else if (s.phase === 'reading') mount('reading',reading(ctx))
  else mount(s.closed || s.phase === 'bound' ? 'closed' : 'epilogue', epilogue(ctx))
}
async function enter(room) {
  live?.stop()
  live = openTable(room,draw)
  await live.refresh()
  return live
}

async function route() {
  const query = new URLSearchParams(location.search)
  const code = query.get('room')
  const id = query.get('book')
  const edition = location.hash.match(/^#edition\/([\w-]+)$/)
  if (code) {
    if (!/^[\w-]{3,32}$/.test(code)) throw Error('无法打开这张桌签')
    const room = await api('tables/' + code)
    const book = await synopsisOf(room.bookId)
    const flip = () => room.joined ? enter(room) : mount('synopsis',synopsis({ book, room, enter }))
    mount('invite',invited(room,book,flip))
  } else if (edition) mount('bound',await bound(edition[1]))
  else if (id) {
    const [book, { books, presetOnly }] = await Promise.all([synopsisOf(id),api('desk')])
    mount('synopsis',synopsis({ book, books, presetOnly, enter }))
  } else mount('desk',await desk())
}

window.addEventListener('popstate', () => {
  if (dialog.open) dismiss(false)
  else if (!history.state?.modal && location.hash !== currentHash) location.reload()
})
const currentHash = location.hash
if (history.state?.modal) history.replaceState(null,'')
document.addEventListener('keydown', e => {
  if (dialog.open || !live?.turn || e.altKey || e.ctrlKey || e.metaKey ||
    e.target.closest('input,textarea,select,button')) return
  if (['ArrowLeft','ArrowRight'].includes(e.key)) {
    e.preventDefault()
    live.turn(e.key === 'ArrowLeft' ? -1 : 1)
  }
})
window.visualViewport?.addEventListener('resize', () => {
  if (document.activeElement.matches('input,textarea')) document.activeElement.scrollIntoView({ block: 'nearest' })
})
window.addEventListener('pagehide', () => { live?.stop(); ambience(null) })
window.addEventListener('pageshow', e => { if (e.persisted) location.reload() })
header()
try {
  await bootstrap()
  try { await route() }
  catch (e) {
    if (e.status !== 401) throw e
    await login(reader().recovery)
    await route()
  }
} catch (err) {
  const query = new URLSearchParams(location.search)
  const label = query.has('room') ? '无法打开这张桌签' : query.has('book') ? '此书暂未上架' : '无法打开书架'
  mount('error',div('invited',p(label),btn('我的书架', () => location.assign('/'))))
  report(err)
}
