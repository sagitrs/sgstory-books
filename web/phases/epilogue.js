import { h, div, row, small, p, title, btn, field, input, option, spread, duration } from '../components/ui.js'
import { plate } from '../components/panorama.js'
import { cover } from './desk.js'
import { entry } from '../components/journal.js'

export function epilogue(ctx) {
  const s = ctx.state
  const book = s.book
  const bound = s.phase === 'bound'
  if (bound || s.closed) {
    const read = () => location.assign('/#edition/' + s.editionId)
    const shelf = () => location.assign('/')
    return div('invited archive', title(bound ? '已装订' : '等待装订'),
      cover(book, bound && s.editionId ? read : shelf, bound ? '翻阅本局' : '我的书架',
        new Date().toLocaleDateString('zh-CN') + ' · 第 ' + s.generation + ' 局'),
      bound && s.editionId && btn('翻阅本局',read,'gold'),
      !bound && p('全员合书后自动装订，最迟 ' + new Date(s.signUntil * 1000).toLocaleString('zh-CN')),
      bound && s.canReplace && btn('再开一局', async () => {
        if (!confirm('重置本桌并重新入席？本局仍会保留在个人书架。')) return
        await ctx.table('reset')
        location.reload()
      }))
  }
  // Other signatures change the room revision without changing this reader's page.
  if (ctx.local.finalPage) return ctx.local.finalPage
  const view = s.frame?.views.find(v => v.dir === s.frame.defaultDir) || s.frame?.views[0]
  const draft = ctx.local.signing ||= { name: s.displayName, stamp: '', choice: {} }
  const signature = input('signature','留名',draft.name)
  signature.oninput = () => { draft.name = signature.value; if (draft.choice.signature) sign() }
  const stamp = h('select', { 'aria-label': '印章' }, option('', '不盖章'), s.stamps?.map(id => option(id,id)))
  const review = div('sign-line')
  stamp.value = draft.stamp
  stamp.onchange = () => { draft.stamp = stamp.value; if (draft.choice.signature) sign() }
  function show({ signature, stampId }) {
    review.replaceChildren(signature || '', stampId ? div('seal', stampId) : '')
  }
  show(draft.choice)
  const sign = () => {
    draft.choice = { signature: signature.value.trim(), stampId: stamp.value }
    show(draft.choice)
  }
  const skip = () => { draft.choice = {}; review.replaceChildren('留白') }
  ctx.local.finalPage = spread(book, [title('尾声'), view && plate(view, ctx.scope.signal), s.entry && entry({ ...s.entry, ending: null }),
    title('众人的去向'), p(s.ending)],
  [title('全书终'), small('本局 · ' + duration(s.durationSeconds)),
    div('foot', small('留名可选，将与同桌分享。'), field('署名',signature), stamp,
      row(btn('留名盖章',sign),btn('跳过',skip)), review,
      small('签名截止 ' + new Date(s.signUntil*1000).toLocaleString('zh-CN')),
      btn('合上书本', () => ctx.change('epilogue/close', draft.choice), 'primary'))], 'epilogue')
  return ctx.local.finalPage
}
