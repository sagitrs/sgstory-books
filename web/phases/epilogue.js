import { h, div, row, small, p, title, btn, field, input, option, spread, duration } from '../components/ui.js'
import { plate } from '../components/panorama.js'
import { cover } from './desk.js'
import { entry } from '../components/journal.js'

function volume(ctx) {
  const s = ctx.state
  const bound = s.phase === 'bound'
  const read = () => location.assign('/#edition/' + s.editionId)
  const shelf = () => location.assign('/')
  const date = new Date(s.endedAt * 1000).toLocaleDateString('zh-CN')
  const canRead = bound && s.editionId
  return div('invited archive', title(bound ? '已装订' : '等待装订'),
    small(ctx.room.title || ctx.room.code),
    cover(s.book, canRead ? read : shelf, canRead ? '翻阅本局' : '我的书架',
      date + ' · 第 ' + s.generation + ' 局'),
    canRead && btn('翻阅本局',read,'gold'),
    !bound && p('全员合书后自动装订，最迟 ' + new Date(s.signUntil * 1000).toLocaleString('zh-CN')),
    bound && s.canReplace && btn('再开一局', async () => {
      if (!confirm('重置本桌并重新入席？本局仍会保留在个人书架。')) return
      await ctx.table('reset')
      location.reload()
    }))
}

function signing(ctx) {
  const s = ctx.state
  const signature = input('signature','留名',s.displayName)
  const stamp = h('select', { 'aria-label':'印章' }, option('', '不盖章'), s.stamps?.map(id => option(id,id)))
  const review = div('sign-line')
  let choice = {}
  function sign() {
    choice = { signature:signature.value.trim(), stampId:stamp.value }
    review.replaceChildren(choice.signature, ...(choice.stampId ? [div('seal',choice.stampId)] : []))
  }
  signature.oninput = stamp.onchange = sign
  const skip = () => { choice = {}; review.replaceChildren('留白') }
  const close = async button => {
    button.textContent = '正在合书…'
    fields.disabled = true
    try {
      await ctx.mutate(async () => {
        const result = await ctx.post('epilogue/close', choice)
        ctx.closeCommitted = result.closed
      })
    } finally {
      fields.disabled = false
      button.textContent = '合上书本'
    }
  }
  const fields = h('fieldset', { className:'foot' },
    small('留名可选，将与同桌分享。'), field('署名',signature), stamp,
    row(btn('留名盖章',sign),btn('跳过',skip)), review,
    small('签名截止 ' + new Date(s.signUntil*1000).toLocaleString('zh-CN')),
    btn('合上书本', close, 'primary'))
  return fields
}

function details(heading, lines) {
  const text = lines?.filter(line => typeof line === 'string' && line)
  if (text?.length) return [title(heading), text.map(line => p(line))]
}

export function epilogue(ctx,previous) {
  const s = ctx.state
  if (s.phase === 'bound' || s.closed) return ctx.local.volume ||= volume(ctx)
  // Other signatures change the room revision without changing this reader's page.
  if (ctx.local.finalPage) return ctx.local.finalPage
  const views = s.frame?.views || []
  const view = views.find(v => v.dir === ctx.local.dir) || views.find(v => v.dir === s.frame.defaultDir) || views[0]
  const ending = s.ending || s.entry?.ending
  const art = view?.url && plate(view,ctx.scope.signal,previous)
  ctx.local.finalPage = spread(s.book, [
    art, title('尾声 · 全书终'), s.entry && entry({ ...s.entry, ending:null }),
    ending && ending !== s.entry?.text && p(ending), details('众人的去向',s.epilogue?.fates)
  ], [details('已知真相',s.epilogue?.truths), title('留名'), small('本局 · ' + duration(s.durationSeconds)),
    signing(ctx)], 'epilogue')
  return ctx.local.finalPage
}
