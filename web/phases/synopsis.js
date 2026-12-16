import { write } from '../transport.js'
import { bookLink, roomLink } from '../store.js'
import { mark } from './desk.js'
import { h, div, row, p, small, title, input, field, option, form, submit, btn, spread, creditButton } from '../components/ui.js'

function switcher(ctx, books, book) {
  const choices = ctx?.state.volumes || books
  if (!choices || choices.length < 2) return
  const pick = h('select', { 'aria-label': '切换故事书' }, choices.map(v => option(v.id, v.title)))
  pick.value = book.id
  return row(pick, btn('换一本', async () => {
    if (pick.value === book.id) return
    if (!ctx) return location.assign(bookLink(pick.value))
    if (!confirm('更换书本将清除本桌所有席位、角色草稿、准备状态和邀请。大家需要重新入席。继续吗？')) return
    await ctx.table('replace-book', { bookId: pick.value })
    location.reload()
  }))
}
export function synopsis({ book, room, ctx, enter, books, presetOnly }) {
  const info = book.public
  const { min, max } = info.players
  const state = ctx?.state
  const back = () => {
    location.assign(room ? roomLink(room.code) : '/')
  }
  function proceed() {
    if (ctx?.local.lookBack) return btn('回到出场角色', () => {
      ctx.local.lookBack = false
      ctx.draw()
    }, 'primary')
    if (state) {
      if (!state.host) return p('已入席，等待桌主翻页。')
      return btn('翻到出场角色 ›', async () => {
        if (state.phase === 'cover') await ctx.transition('open')
        await ctx.transition('cast')
      }, 'primary')
    }
    if (room && !['cover','synopsis','casting'].includes(room.phase)) return p('这场故事已开篇，入席已关闭。')
    if (presetOnly && !room) return btn('输入桌号', back, 'primary')
    const name = input('displayName', '你的称呼', sessionStorage.getItem('name') || '')
    const role = h('select', { name: 'role', 'aria-label': '席位' }, option('player','玩家'),
      room?.keeperAvailable !== false && option('keeper','担任守秘人'))
    return form(async data => {
      sessionStorage.setItem('name', data.displayName)
      let card = room
      if (room) await write('tables/' + room.code + '/join', { ...data, generation: room.generation })
      else {
        card = await write('tables', { ...data, bookId: book.id })
        history.replaceState(null, '', roomLink(card.code))
      }
      const live = await enter(card)
      if (live.state.host) {
        if (live.state.phase === 'cover') await live.transition('open')
        if (live.state.phase === 'synopsis') await live.transition('cast')
      }
    }, !room && field('桌名', input('title','桌名',book.title,100)), row(name, role),
    submit(room ? '入席并翻到出场角色 ›' : '新开一桌'))
  }
  return spread(book, div('frontispiece', small('扉 页　·　i'), mark(book), h('h1', null, book.title),
    p([info.setting || info.era, info.tone].filter(Boolean).join(' · ')),
    row(small(min + '–' + max + ' 人'), info.minutes && small(info.minutes.join('–') + ' 分钟')),
    switcher(ctx, books, book), btn('合起封面', back, 'link')),
  [div('between', title('序言'), creditButton(book)), p(info.synopsis),
    Boolean(info.hooks?.length) && [h('h3', null, '此行'), p(info.hooks.join('　/　'))],
    info.rulesSummary && [h('h3', null, '规则'), p(info.rulesSummary)],
    div('foot', room && small(room.title + ' · ' + room.code), proceed())], 'synopsis')
}
