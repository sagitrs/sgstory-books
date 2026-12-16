import { h, div, row, p, small, title, btn, modal, form, field, input, submit, spread, dismiss } from '../components/ui.js'

function status(m) {
  if (m.status !== 'active') return '暂离'
  if (m.ready) return '已准备'
  if (m.role === 'keeper') return '已入席'
  return m.card === 'locked' ? '已确认' : m.card ? '编辑中' : '选角中'
}

function rail(ctx, self) {
  const { cast, host, seat } = ctx.state
  const keeper = cast.members.some(m => m.role === 'keeper')
  const invite = () => {
    if (ctx.state.aiKeeperConfigured) {
      return ctx.mutate(() => ctx.table('keeper-invitations', { mode: 'ai' }))
    }
    return modal('邀请 AI 守秘人', form(
      async data => { await ctx.mutate(() => ctx.table('keeper-invitations', data)); dismiss() },
      p('填写本桌服务端配置的守秘人账号与代号。'),
      field('账号', input('accountId','账号', '', 100)), field('代号', input('agentId','代号','',100)),
      submit('发出邀请')))
  }
  return div('rail', div('between', title('同桌'), small('桌号 ' + ctx.room.code)),
    cast.members.map(m => div('between',
      row(m.ready && div('seal', '印'), m.display_name, m.host ? ' · 桌主' : '', m.id === seat ? '（你）' : ''),
      small((m.role === 'keeper' ? '守秘人' : cast.cards.find(c => c.id === m.template_id)?.name || '玩家') + ' · ' + status(m)))),
    !keeper && p(cast.reserved ? '守秘人 · 邀请中' : '守秘人 · 空席'),
    host && !keeper && (cast.reserved ?
      btn('撤销邀请', () => ctx.mutate(() => ctx.table('keeper-invitations/' + cast.invitation + '/cancel'))) :
      row(btn('邀请 AI 守秘人', invite),
        !cast.character && btn('担任守秘人', () => {
          if (confirm('本局将由你担任守秘人，需其他玩家入席。')) return ctx.change('members/' + self.id + '/take-keeper')
        }))))
}

function portrait(card) {
  return card.portrait && h('img', { src: card.portrait, alt: card.name + '肖像' })
}
function preview(ctx, card, self) {
  if (!card) return p('选择一张角色卡，看看谁将走进这段故事。')
  const { cast, seat } = ctx.state
  const holder = cast.members.find(m => m.template_id === card.id)
  const own = cast.character
  const path = own && 'characters/' + own.id
  const claim = () => ctx.change('characters', { mode: 'pregen', templateId: card.id })
  const lock = () => ctx.mutate(async () => {
    const check = await ctx.post(path + '/validate', {}, own.rev)
    await ctx.post(path + '/lock', { validationDigest: check.validationDigest }, check.rev)
  })
  const ready = () => ctx.change('members/' + seat + '/ready', { ready: !self.ready })
  function controls() {
    if (self.role === 'keeper') return btn(self.ready ? '取消准备' : '准备', ready, 'primary')
    if (holder && holder.id !== seat) return small('已由 ' + holder.display_name + ' 认领')
    if (!own) return btn('认领角色', claim, 'primary')
    if (!holder) return small('先回到已认领的角色，再更换角色。')
    if (self.card !== 'locked') return row(btn('确认角色', lock, 'primary'),
      btn('更换角色', () => ctx.change(path, {}, own.rev, 'DELETE')))
    return row(div('seal', '确认'), !self.ready && btn('准备', ready, 'primary'),
      btn(self.ready ? '取消准备并编辑' : '解除确认', () => ctx.change(path + '/unlock', {}, own.rev)))
  }
  return div('preview', row(portrait(card), div('',title(card.name), small(card.occupation))),
    p(card.summary || card.tagline), card.strengths && p('擅长 · ' + card.strengths.join('、')), controls())
}

export function casting(ctx) {
  const { book, cast, seat, host } = ctx.state
  const self = cast.members.find(m => m.id === seat)
  const selected = ctx.local.selected || self.template_id || cast.cards[0]?.id
  const cards = cast.cards.map(card => {
    const holder = cast.members.find(m => m.template_id === card.id)
    return btn([portrait(card), div('', h('strong', null, card.name), small(card.occupation)),
      small(holder ? (holder.id === seat ? '我的角色' : '已认领') : '可认领')], () => {
        ctx.local.selected = card.id
        ctx.draw()
        if (matchMedia('(max-width:959px)').matches) document.querySelector('.preview').scrollIntoView({ block: 'center' })
      }, 'cast-card', { 'aria-pressed': selected === card.id })
  })
  return spread(book, [
    div('between', title('出场角色')), small('推荐角色'), div('cast-list', cards),
    row(btn('返回序言', () => { ctx.local.lookBack = true; ctx.draw() }, 'link'))
  ], [preview(ctx, cast.cards.find(c => c.id === selected), self), rail(ctx, self),
    host ? div('foot', cast.blockers.length > 0 && h('ul', { className: 'blockers' },
      [...new Map(cast.blockers.map(b => [b.code, b])).values()].map(b => h('li', { 'data-code': b.code }, b.message))),
      btn('翻到第一章', () => ctx.transition('start'), 'primary', { disabled: !!cast.blockers.length })) :
      small('等待桌主翻页')], 'casting')
}
