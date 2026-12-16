import { h, div, row, p, small, title, btn, field, option, input, form, submit, spread, creditButton } from './ui.js'
import { journal, dice } from './journal.js'
import { sheet } from './sheet.js'

function masks(ctx, post) {
  const { world, worldVersion, characters } = ctx.state.inbox
  const scene = ctx.scenario.world.scenes[world['@scene']]
  const entries = Object.entries(scene.views).flatMap(([dir,v]) =>
    (v.masks || []).map(m => option(m.id, dir + ' · ' + m.id)))
  if (!entries.length) return
  return form(({ target, id, value }) => post('mask', { worldVersion, masks: { [target]: { [id]: value } } }),
    title('遮挡区域 · ' + scene.label),
    row(h('select', { name: 'target', 'aria-label': '可见范围' }, option('*','全桌'),
      characters.map(c => option(c.seat,c.sheet.name))),
    h('select', { name: 'id', 'aria-label': '区域' }, entries),
    h('select', { name: 'value', 'aria-label': '遮挡' }, option('cleared','清除'), option('fog','遮挡'),
      option('blur','模糊'), option('failed','失败')), submit('更新遮挡')))
}

function editor(ctx, post, actor) {
  const { local, state: { inbox } } = ctx
  const cmd = inbox.pending_commands[0]
  if (local.cmd !== cmd.id) {
    local.cmd = cmd.id
    local.draft = {}
    local.roll = null
  }
  const { draft, roll } = local
  const skills = Object.keys({ ...actor.sheet.attributes, ...actor.sheet.skills })
  const roller = inbox.eligibleActions.includes('check') && skills.length > 0 &&
    form(data => post('roll', { check: data }), row(h('select', { name: 'skill', 'aria-label': '检定技能' },
      skills.map(k => option(k,k))), submit('掷骰')), dice(roll?.card))
  const text = (name, label, maxLength) => h('textarea', {
    name, placeholder: label, 'aria-label': label, maxLength, value: draft[name] || '',
    oninput: e => draft[name] = e.target.value
  })
  const recipients = h('select', { name: 'to', 'aria-label': '发布给', onchange: e => draft.to = e.target.value },
    option('', '全桌'), inbox.characters.map(c => option(c.seat, c.sheet.name)))
  recipients.value = draft.to || ''
  const publish = form(data => {
    let beats
    if (data.batch.trim()) {
      try { beats = JSON.parse(data.batch) } catch { throw Error('请检查段落 JSON。') }
      if (!Array.isArray(beats) || !beats.length) throw Error('请输入非空段落数组。')
    } else {
      if (!data.text.trim()) throw Error('请填写正文。')
      const beat = { type: 'decision', text: data.text }
      if (data.to) beat.to = data.to
      if (data.ending) beat.ending = data.ending
      beats = [beat]
    }
    if (roll) beats[0].rollId = roll.rollId
    return post('publish', { beats, replace: true })
  }, title('写下下一段'), recipients, text('text','正文',8000), text('ending','结局与去向（留空则继续）',2000),
  h('details', { open: !!draft.batch },h('summary',null,'多段发布与效果'),
    small('使用段落 JSON 数组替代上方内容。最后一段需为决策、回应或选择。'), text('batch','段落 JSON',100000)),
  small('发布将替换待发段落' + (roll ? '，附上本次掷骰' : '')), submit('发布正文'))
  return [roller, publish, form(data => post('reject', data), row(input('reason','退回原因','',500), submit('退回行动'))),
    masks(ctx,post)]
}
export function keeper(ctx) {
  const { book, inbox } = ctx.state
  const pending = inbox.pending_commands
  const [cmd_id, ...extra_cmd_ids] = pending.map(c => c.id)
  const actor = inbox.characters.find(c => c.seat === inbox.actor)
  const post = (op, data) => ctx.mutate(async () => {
    const result = await ctx.post('keeper/' + op, { ...data, epoch: inbox.epoch, cmd_id, extra_cmd_ids })
    if (op === 'roll') ctx.local.roll = result
  })
  const name = sid => inbox.characters.find(c => c.seat === sid)?.sheet.name
  return spread(book, [div('between', title('守秘人桌'), creditButton(book)), title('收件箱'),
    pending.length ? pending.map(c => {
      const v = c.untrusted
      return div('queue', small(name(c.seat), ' · ', c.kind), p(v.detail || v.text),
        small(v.target?.label, v.itemHandle && ' · 已选物品'))
    }) : p('等待玩家行动…'),
    inbox.characters.map(c => h('details', null, h('summary',null,c.sheet.name),
      sheet(c.sheet), p(c.binding.background), journal(c.journal))),
    h('details',null,h('summary', null, '世界与待发段落'),
      h('pre',null,JSON.stringify({ world: inbox.world, tail: inbox.tail },null,2)))
  ], actor ? editor(ctx,post,actor) : [title('正文'),journal(inbox.characters[0]?.journal || [])], 'keeper')
}
