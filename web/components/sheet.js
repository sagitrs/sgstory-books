import { h, div, p, row, small, title, btn, modal, credits, media, report } from './ui.js'
import { journal } from './journal.js'
import { drawerTabs } from '../slots/host.js'

function scores(label, values) {
  if (!values || !Object.keys(values).length) return
  return [title(label), div('scores', Object.entries(values).map(([k,v]) => div('between', k, h('b',null,v))))]
}
export function sheet(model) {
  if (!model) return
  return div('sheet', title(model.name), row(model.tracks?.map(t => div('track', t.label, ' ', t.value))),
    row(model.conditions?.map(c => small(c))), scores('属性',model.attributes), scores('技能',model.skills))
}
async function showMedia(asset, body, signal) {
  const file = await media(asset.url, signal)
  if (signal.aborted || !body.isConnected) return
  if (file.type.startsWith('text/')) body.append(p(await file.text()))
  else {
    const src = URL.createObjectURL(file)
    signal.addEventListener('abort', () => URL.revokeObjectURL(src), { once: true })
    body.append(h('img', { src, alt: asset.alt }))
  }
}
export function ribbon(ctx) {
  const s = ctx.state
  const tabs = [
    ['角色', () => div('', sheet(s.sheet), s.background && div('whisper', small('仅你可见'), p(s.background)))],
    ['物品', () => div('', s.items?.length ? s.items.map(t => p(t.label + ' × ' + t.count)) : p('暂无物品'))],
    ['线索', () => div('clues', s.media?.length ? s.media.map(asset => {
      const area = div('clue')
      return div('', btn(asset.alt || '查看', () => showMedia(asset, area, signal).catch(report)), area)
    }) : p('暂无记录'))],
    ['回顾', () => journal(s.journal)],
    ...drawerTabs(ctx),
    ['署名', () => credits(s.book)]
  ]
  let signal
  const panel = div('panel')
  const nav = row()
  function activate(index) {
    if (tabs[index][2]) return tabs[index][2]()
    panel.replaceChildren(tabs[index][1]())
    Array.from(nav.children).forEach((b, i) => b.ariaPressed = String(i === index))
  }
  tabs.forEach(([label], i) => nav.append(btn(label, () => activate(i))))
  signal = modal('书签', div('', nav, panel), true)
  activate(0)
}
