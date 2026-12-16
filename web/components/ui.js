import { blob } from '../transport.js'

// Text children are never parsed as HTML, including Keeper and pack content.
export function h(tag, props, ...children) {
  const el = document.createElement(tag)
  for (const [key, value] of Object.entries(props || {})) {
    if (value == null) continue
    if (key.startsWith('on')) el.addEventListener(key.slice(2), value)
    else if (key.startsWith('aria-') || key.startsWith('data-')) el.setAttribute(key, value)
    else el[key] = value
  }
  el.append(...children.flat(Infinity).filter(v => v != null && v !== false))
  return el
}
export const div = (className, ...children) => h('div', { className }, children)
export const row = (...children) => div('row', ...children)
export const p = (...children) => h('p', null, ...children)
export const small = (...children) => h('small', null, ...children)
export const title = text => h('h2', null, text)
export const field = (label, input) => h('label', null, label, input)
export const option = (value, label) => h('option', { value }, label)
export const input = (name, placeholder, value = '', maxLength = 24) =>
  h('input', { name, placeholder, value, required: true, maxLength, 'aria-label': placeholder })
export const submit = text => h('button', { className: 'primary', type: 'submit' }, text)
export const form = (fn, ...kids) => h('form', {
  onsubmit(e) {
    e.preventDefault()
    run(e.submitter || e.target, () => fn(Object.fromEntries(new FormData(e.target))))
  }
}, ...kids)
export const btn = (text, fn, className = '', props = {}) => h('button', {
  type: 'button', className, onclick: e => run(e.currentTarget, fn), ...props
}, text)

let timer
export function notice(message, delay = 5500) {
  // A native modal makes the document behind it inert, including live regions.
  const node = document.querySelector('dialog[open] .toast') || document.querySelector('#message')
  if (timer) {
    clearTimeout(timer.id)
    timer.node.textContent = ''
  }
  node.textContent = message
  timer = { node, id:setTimeout(() => { node.textContent = ''; timer = null },delay) }
}
export function report(err) {
  if (err.name === 'AbortError') return
  const messages = {
    revision: '桌面已更新，请再试一次。', conflict: '席位或角色已被占用。',
    full: '本桌玩家已满。', started: '故事已经开始。', reserved: '守秘人席位已预留。',
    invalid_session: '书签无效或已过期。', review: '场景已变化，请复核行动。',
    audience_violation: '内容超出读者的可见范围。', invalid: '请核对填写的内容。',
    busy: '暂时繁忙，请稍后重试。', target_changed: '请重新选择目标。', item_changed: '请重新选择物品。'
  }
  const message = err.reasons?.map(r => r.message).join(' ') ||
    messages[err.code] || err.message || '无法连接，请重试。'
  const alert = document.querySelector('dialog[open] [role=alert]')
  if (alert) alert.textContent = message
  else notice(message)
}
async function run(el, fn) {
  if (el.ariaBusy === 'true') return
  el.ariaBusy = 'true'
  try { await fn(el) } catch (error) { report(error) }
  finally { el.ariaBusy = 'false' }
}

export function applyTheme(el, theme = {}) {
  const faces = { song: 'var(--song)', hei: 'var(--hei)', kai: 'KaiTi, var(--song)', mono: 'monospace' }
  for (const key of ['cloth','paper','ink','seal','accent']) {
    const color = theme[key]
    if (/^#[a-f0-9]{6}$/i.test(color)) el.style.setProperty('--book-' + key, color)
    else el.style.removeProperty('--book-' + key)
  }
  for (const key of ['title','body','ui']) {
    const face = theme[key + 'Face']
    el.style.setProperty('--book-' + key + '-face', Object.hasOwn(faces, face) ? faces[face] : '')
  }
  el.dataset.binding = ['cloth','linen','leather','paper'].includes(theme.binding) ? theme.binding : ''
  el.dataset.stock = ['rag','laid','wove','parchment'].includes(theme.stock) ? theme.stock : ''
  return el
}
export const spread = (book, left, right, cls = '') => applyTheme(div('spread ' + cls,
  h('section', { className: 'leaf' }, left), h('section', { className: 'leaf' }, right)), book.theme)

const dialog = document.querySelector('dialog')
let origin, modalSignal, refreshModal
export function syncModal(state) {
  refreshModal?.(state)
}
export function dismiss(back = true) {
  if (!dialog.open) return
  refreshModal = null
  modalSignal.abort()
  dialog.close()
  dialog.replaceChildren()
  origin?.focus({ preventScroll: true })
  origin = null
  if (back && history.state?.modal) history.back()
}
dialog.oncancel = e => { e.preventDefault(); dismiss() }
export function modal(label, content, wide = false, refresh) {
  if (!dialog.open) {
    origin = document.activeElement
    history.pushState({ modal: true }, '')
  }
  refreshModal = refresh
  modalSignal?.abort()
  modalSignal = new AbortController()
  dialog.className = wide ? 'wide' : ''
  dialog.replaceChildren(div('between', h('h2', { id: 'dialog-title' }, label),
    btn('关闭', () => dismiss())), div('errors', h('span', { role: 'alert' })),
    h('div', { className:'toast', role:'status' }), content)
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop = 0
  return modalSignal.signal
}
export function download(file, name) {
  const link = h('a', { href: URL.createObjectURL(file), download: name })
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 30000)
}
export function credits(book) {
  const info = book.credits || {}
  const link = (url, label) => /^https?:\/\//.test(url) ?
    h('a', { href: url, rel: 'noopener noreferrer', target: '_blank' }, label) : label
  return div('credits', title(book.title), p(book.byline),
    row(link(info.source, info.sourceLabel), link(info.license, book.license)),
    p(book.attribution), book.allowDownload !== false && btn('下载署名文本', () => download(
      new Blob([book.attribution], { type: 'text/plain' }), '署名.txt')))
}
export const creditButton = book => btn('创作署名与许可', () => modal('创作署名与许可', credits(book)), 'link')
export const duration = seconds => [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
  .map(v => String(v).padStart(2, '0')).join(':')

export async function media(url, signal) {
  if (!/^\/api\/v1\/(media|public)\/[a-z0-9]+$/i.test(url)) throw Error('插图地址无效')
  return blob(url.slice(8), signal)
}
