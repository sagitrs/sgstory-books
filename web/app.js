import { api, bootstrap, reader, remembered, login } from './transport.js'
import { synopsisOf, openTable } from './store.js'
import { h, div, row, p, btn, field, input, form, submit, modal, dismiss, report, notice, credits, small } from './components/ui.js'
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
function soundButton() {
  return btn(soundOn() ? '声音 开' : '声音 关', () => {
    toggleSound(live)
    for (const button of document.querySelectorAll('.sound')) button.textContent = soundOn() ? '声音 开' : '声音 关'
  }, 'link sound')
}
function menu(book) {
  return btn('菜单', () => {
    const state = live?.state
    modal('菜单', div('menu',
      live && small('桌号 ' + live.room.code),
      book && btn('ℹ 版权与署名', () => modal('创作署名与许可', credits(book))),
      state?.opening && btn('重温开篇人物志', () => {
        const opening = live.state.opening
        const { cast, intro } = opening
        modal('开篇人物志', div('credits', cast.map(c => div('',
          h('h3',null,c.name,c.self && '（你）'), small(c.occupation), p(c.summary || c.tagline))),
        intro && [h('h3',null,intro.scene), small(intro.speaker), p(intro.text)]), false, next => {
          if (JSON.stringify(next.opening) !== JSON.stringify(opening)) dismiss()
        })
      }),
      state?.phase === 'reading' && matchMedia('(max-width:959px)').matches && soundButton(),
      btn('访客书签 / 恢复', settings), btn('显示与无障碍设置', settings),
      btn('返回书桌', () => location.assign('/'))))
  }, 'menu-button')
}
function roomBar() {
  const sync = small('已同步')
  live.local.sync = status => { sync.textContent = status }
  return div('room-bar', small('桌号 ' + live.room.code), sync, soundButton(), menu(live.state.book))
}
function header(book) {
  mast.replaceChildren(btn('故事书', () => location.assign('/'), 'brand', { title: '我的书架' }),
    live ? small('桌号 ' + live.room.code) : '',
    row(soundButton(), btn('设置', settings,'link'), book && menu(book)))
}
function mount(next, content, book = live?.state?.book) {
  if (main.firstChild === content) return
  const changed = stage !== next
  const active = document.activeElement
  const key = active?.name || active?.getAttribute('aria-label') || active?.textContent
  const offset = active?.selectionStart
  const old = stage
  stage = next
  document.body.dataset.phase = next
  main.replaceChildren(content)
  if (changed) {
    if (next === 'reading') mast.replaceChildren()
    else header(book)
    main.focus({ preventScroll: true })
    window.scrollTo(0,0)
    const motion = next === 'closed' ? 'close' : old === 'invite' || !old ? 'open' : 'turn'
    if (next !== 'reading') content.classList.add('motion-' + motion)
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
  ambience(s.phase === 'reading' ? ctx : null)
  if (ctx.local.lookBack || ['cover','synopsis'].includes(s.phase)) {
    mount('synopsis', synopsis({ book: s.book, room, ctx }))
  } else if (s.phase === 'casting') mount('casting', casting(ctx))
  else if (s.phase === 'reading') {
    const view = reading(ctx, roomBar)
    view.dataset.rev = s.rev
    mount('reading',view)
  } else mount(s.closed || s.phase === 'bound' ? 'closed' : 'epilogue', epilogue(ctx))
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
    const flip = () => room.joined ? enter(room) : mount('synopsis',synopsis({ book, room, enter }),book)
    mount('invite',invited(room,book,flip),book)
  } else if (edition) {
    const { book, content } = await bound(edition[1])
    mount('bound',content,book)
  } else if (id) {
    const [book, { books, presetOnly }] = await Promise.all([synopsisOf(id),api('desk')])
    mount('synopsis',synopsis({ book, books, presetOnly, enter }),book)
  } else mount('desk',await desk())
}

window.addEventListener('popstate', () => {
  if (dialog.open && !history.state?.modal) dismiss(false)
  else if (live?.local.closeDrawer && !history.state?.drawer) live.local.closeDrawer(false)
  else if (!history.state?.modal && location.hash !== currentHash) location.reload()
})
const currentHash = location.hash
if (history.state?.modal || history.state?.drawer) history.replaceState(null,'')
document.addEventListener('keydown', e => {
  if (e.isComposing || dialog.open) return
  if (live?.local.closeDrawer) {
    if (e.key === 'Escape') live.local.closeDrawer()
    return
  }
  if (!live?.turn || e.altKey || e.ctrlKey || e.metaKey ||
    e.target.closest('input,textarea,select,button')) return
  if (['ArrowLeft','ArrowRight'].includes(e.key)) {
    e.preventDefault()
    live.turn(e.key === 'ArrowLeft' ? -1 : 1)
  }
})
function viewport() {
  const v = window.visualViewport
  if (!v || v.scale !== 1) return
  document.documentElement.style.setProperty('--visible-height', v.height + 'px')
  document.body.classList.toggle('keyboard', innerHeight - v.height > 130)
}
window.visualViewport?.addEventListener('resize', viewport)
viewport()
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
