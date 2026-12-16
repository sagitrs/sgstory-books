import { h, div, row, p, small, title, btn, form, submit, option, spread, modal, creditButton } from '../components/ui.js'
import { entry, journal } from '../components/journal.js'
import { panorama } from '../components/panorama.js'
import { ribbon } from '../components/sheet.js'
import { keeper } from '../components/keeper.js'
import { strip, actions, notices } from '../slots/host.js'

function dialogue(ctx) {
  const { commands, entry: line, beatId } = ctx.state
  const send = (op, fields) => ctx.change('receipts', { beatId, op, ...fields })
  if (commands.includes('choose')) return row(line.options.map(o =>
    btn(o.label, () => send('choose', { optionHandle: o.handle }))))
  const respond = commands.includes('respond') ? 'respond' : commands.includes('interject') && 'interject'
  return div('dialogue', commands.includes('continue') && btn('继续', () => send('continue'), 'primary'),
    respond && form(data => send(respond, data),
      h('input', { name: 'text', placeholder: '写下回应…', 'aria-label': '回应内容', maxLength: 500, required: true }),
      submit('回应')), !commands.length && small('等待回应…'))
}

function composer(ctx, draft, select) {
  const { state, local } = ctx
  const { intent, sheet, worldVersion, commands } = state
  const can = op => commands.includes(op)
  if (!can('submit') && !can('ack')) return dialogue(ctx)
  const act = async (op, data = {}) => {
    const result = intent ? await ctx.post('intents/' + intent.id + '/actions',
      { op, revision: intent.revision, baseWorldVersion: worldVersion, ...data }) :
      await ctx.post('intents', { baseWorldVersion: worldVersion, ...data })
    delete local.draft
    delete local.editing
    return result
  }
  const states = { active: '守秘人处理中', queued: '排队中', review: '场景有变，请复核目标', yielded: '已让位', rejected: '请修改' }
  const queue = intent && div('queue', small('✎ ' + states[intent.status]),
    p(intent.detail), intent.target && small(intent.target.label || (intent.target.kind === 'self' ? '自身' : '环境')),
    intent.reason && div('whisper', small('仅你可见'), p(intent.reason)),
    row(can('revise') && btn('修改', () => { local.editing = true; ctx.draw() }),
      can('yield') && btn('让位', () => ctx.mutate(() => act('yield'))),
      can('withdraw') && btn('撤回', () => ctx.mutate(() => act('withdraw'))),
      can('reconfirm') && btn('复核后提交', () => ctx.mutate(() => act('reconfirm')), 'primary')))
  if (intent && !local.editing && intent.status !== 'rejected') return queue
  const skills = sheet?.actions.includes('check') ? Object.keys(sheet.skills || {}) : []
  if (draft.actionId === 'check' && draft.skill == null) {
    draft.skill = skills.find(k => draft.detail?.startsWith('【' + k + '】')) || ''
    if (draft.skill) draft.detail = draft.detail.slice(draft.skill.length + 2)
  }
  const skill = h('select', { 'aria-label': '技能', onchange: e => draft.skill = e.target.value },
    option('', '行动'), skills.map(k => option(k, k + ' · ' + sheet.skills[k])))
  skill.value = draft.skill || ''
  const item = h('select', { 'aria-label': '物品', onchange: e => draft.itemHandle = e.target.value },
    option('', '不用物品'), state.items?.map(v => option(v.handle,v.label)))
  item.value = draft.itemHandle || ''
  const details = h('textarea', { name: 'detail', 'aria-label': '行动细节', placeholder: '写下行动…', required: true,
    value: draft.detail || '', maxLength: 500, oninput: e => draft.detail = e.target.value })
  const editor = form(({ detail }) => {
    if (draft.stale) throw Error('请重新选择目标。')
    // The action contract accepts a check and prose, never client scores.
    const text = skill.value ? '【' + skill.value + '】' + detail : detail
    if (text.length > 500) throw Error('行动与技能合计最多 500 字。')
    return ctx.mutate(() => act(intent ? 'revise' : 'submit', { detail: text, target: draft.target,
      actionId: skill.value ? 'check' : 'act', itemHandle: item.value || undefined }))
  }, row(skills.length > 0 && skill, !!state.items?.length && item), details,
  row(btn('自身', () => select({ kind: 'self' })), btn('环境', () => select({ kind: 'ambient' })),
    submit(intent ? '提交修改' : '提交行动')))
  return div('composer', queue, editor)
}

export function reading(ctx) {
  const { state: s, local } = ctx
  if (s.role === 'keeper') return keeper(ctx)
  if (s.intent?.status === 'active') delete local.draft
  const draft = s.intent?.status === 'active' ? {} : (local.draft ||= { ...s.intent })
  if (draft.target?.dir && local.scene && local.scene !== s.frame?.sceneId) {
    delete draft.target
    draft.stale = true
  }
  const target = small()
  function select(value) {
    draft.target = value
    draft.stale = false
    target.textContent = '目标 · ' + (value.label || (value.kind === 'self' ? '自身' : '环境'))
  }
  const picture = panorama(ctx, select)
  if (draft.stale) target.textContent = '场景已改变，请重新选择目标'
  else select(draft.target || { kind: 'ambient' })
  const prior = s.entry ? s.journal.slice(0,-1) : s.journal
  const current = s.entry && { ...s.entry, changes: s.changes }
  const book = spread(s.book, [
    div('between', title('第一章 · ' + (s.frame?.scene || '正文')), btn('书签', () => ribbon(ctx), 'ribbon')),
    strip(ctx), picture, row(target, btn('取消选择', () => select({ kind: 'ambient' }), 'link'), actions(ctx))
  ], [
    div('between', title('正文'), small(String(s.cursor).padStart(3,'0')),
      btn('回顾', () => modal('回顾', journal(s.journal)), 'link')),
    notices(ctx), div('lines', div('prior', prior.slice(-2).map(entry)), div('live', entry(current))),
    div('foot', composer(ctx,draft,select), creditButton(s.book))
  ], 'reading')
  if (s.slots.some(slot => slot.slot === 'ambient-chrome')) book.classList.add('atmosphere')
  return book
}
