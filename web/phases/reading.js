import { h, div, row, p, small, btn, form, submit, option, applyTheme, notice } from '../components/ui.js'
import { entry } from '../components/journal.js'
import { panorama, validTarget } from '../components/panorama.js'
import { rail } from '../components/sheet.js'
import { keeper } from '../components/keeper.js'
import { strip, actions, notices } from '../slots/host.js'

function dialogue(ctx) {
  const { commands, entry: line, beatId } = ctx.state
  const send = (op, fields) => ctx.change('receipts', { beatId, op, ...fields })
  if (commands.includes('choose')) return row(line.options.map(o =>
    btn(o.label, () => send('choose', { optionHandle: o.handle }))))
  const labels = { respond:'回应', interject:'插话', propose:'提出行动' }
  const area = div('dialogue')
  const text = h('textarea', { name:'text', maxLength:500, required:true })
  function write(op) {
    text.placeholder = '写下' + labels[op] + '…'
    text.ariaLabel = labels[op] + '内容'
    area.replaceChildren(form(data => send(op,data), text, op !== 'respond' && btn('取消', show), submit(labels[op])))
    text.focus()
  }
  function show() {
    area.replaceChildren(row(commands.includes('continue') && btn('继续', () => send('continue'), 'primary'),
      ['interject','propose'].filter(op => commands.includes(op)).map(op => btn(labels[op], () => write(op))),
      !commands.length && small('等待回应…')))
  }
  if (commands.includes('respond')) write('respond')
  else show()
  return area
}

const states = { active:'守秘人处理中', queued:'排队中', review:'场景有变，请复核目标', yielded:'已让位', rejected:'请修改' }
const label = t => t?.label || (t?.kind === 'self' ? '自身' : '环境')
const carried = (s, draft) => s.items?.find(i => i.handle === draft.itemHandle)

function actionDock(ctx, dock, picture, info) {
  let mode, draft, editing, editor, chips, skill, chipsKey, canEdit
  function select(target) {
    if (!canEdit) return notice('可行动时选择目标')
    draft.target = target
    draft.scene = ctx.state.frame?.sceneId
    draw()
  }
  async function act(op, data = {}) {
    const { intent, worldVersion:baseWorldVersion } = ctx.state
    await ctx.mutate(async () => {
      if (intent) await ctx.post('intents/' + intent.id + '/actions',
        { op, revision:intent.revision, baseWorldVersion, ...data })
      else await ctx.post('intents', { baseWorldVersion, ...data })
      draft = editing = null
    })
  }
  function queue(s, invalid) {
    const { intent:i, commands } = s
    const can = op => commands.includes(op)
    return div('queue', small(states[i.status]), p(i.detail),
      small(errors[invalid] || [i.target && label(i.target),carried(s,i)?.label].filter(Boolean).join(' · ')),
      i.reason && div('whisper',small('仅你可见'),p(i.reason)),
      row(can('revise') && btn('修改', () => { editing = true; draw() }),
        can('yield') && btn('让位', () => act('yield')),
        can('withdraw') && btn('撤回', () => act('withdraw')),
        can('reconfirm') && btn('复核后提交', () => act('reconfirm'), 'primary', { disabled:!!invalid })))
  }
  function invalid(s, d) {
    if (d.target?.dir && (d.scene !== s.frame?.sceneId || !validTarget(s.frame,d.target))) return 'target'
    if (d.itemHandle && !carried(s,d)) return 'item'
    if (d.skill && (!s.sheet?.actions?.includes('check') || !Object.hasOwn(s.sheet.skills || {},d.skill))) return 'skill'
  }
  const errors = { target:'请重新选择目标', item:'请重新选择物品', skill:'请重新选择技能' }
  function build(s) {
    chips = div('chips')
    skill = h('select', { 'aria-label':'技能', onchange: e => { draft.skill = e.target.value; draw() } })
    chipsKey = null
    const details = h('textarea', { name:'detail', 'aria-label':'行动细节', placeholder:'写下行动…',
      required:true, value:draft.detail || '', maxLength:500, oninput:e => { draft.detail = e.target.value } })
    editor = form(({ detail }) => {
      const error = invalid(ctx.state,draft)
      if (error) throw Error(errors[error])
      if (draft.placing && !draft.target?.dir) throw Error('请选择画面中的放置位置。')
      const text = (draft.skill ? '【' + draft.skill + '】' : '') + detail
      if (text.length > 500) throw Error('行动与技能合计最多 500 字。')
      return act(ctx.state.intent ? 'revise' : 'submit', { detail:text, target:draft.target,
        actionId:draft.skill ? 'check' : 'act', itemHandle:draft.itemHandle || undefined })
    }, chips, div('compose-line', details, submit(s.intent ? '提交修改' : '提交行动')))
    dock.replaceChildren(div('composer', s.intent?.reason && div('whisper',small('仅你可见'),p(s.intent.reason)), editor))
  }
  function draw() {
    const s = ctx.state, i = s.intent
    const plan = s.commands.includes('submit') || s.commands.includes('ack')
    if (draft?.id !== i?.id || i?.status === 'active') draft = editing = null
    canEdit = s.commands.includes('submit') ||
      (s.commands.includes('revise') && (editing || i.status === 'rejected'))
    if (!plan) {
      const next = JSON.stringify([s.beatId,s.commands,s.entry?.options])
      if (next !== mode) dock.replaceChildren(dialogue(ctx))
      mode = next
      picture.mark()
      info()
      return
    }
    if (!draft) {
      draft = { ...i, scene:s.frame?.sceneId }
      if (draft.actionId === 'check') {
        draft.skill = Object.keys(s.sheet?.skills || {}).find(k => draft.detail?.startsWith('【' + k + '】'))
        if (draft.skill) draft.detail = draft.detail.slice(draft.skill.length + 2)
      }
    }
    if (!canEdit) {
      const original = { ...i, scene:draft.scene }
      const error = invalid(s,original)
      mode = 'queue'
      dock.replaceChildren(queue(s,error))
      picture.mark(!error && i.target)
      info()
      return
    }
    // Keep the actual text node connected through every ordinary revision and IME event.
    if (mode !== draft) build(s)
    mode = draft
    const skills = s.sheet?.actions?.includes('check') ? Object.entries(s.sheet.skills || {}) : []
    const item = carried(s,draft)
    const error = invalid(s,draft)
    const target = draft.target
    const signature = JSON.stringify([skills,item,target,error,draft.placing])
    if (signature !== chipsKey) {
      chipsKey = signature
      skill.replaceChildren(option('', '技能选择'), ...skills.map(([k,v]) => option(k,k + ' · ' + v)))
      picture.mark(error === 'target' ? null : target)
      const clear = () => select({ kind:'ambient' })
      chips.replaceChildren()
      if (skills.length) chips.append(skill)
      if (target && target.kind !== 'ambient' && error !== 'target')
        chips.append(btn('目标 · ' + label(target) + ' ×',clear))
      if (item) chips.append(btn((draft.placing ? '拟放置 · ' : '') + item.label + ' ×', () => chooseItem()))
      if (error) chips.append(btn(errors[error] + ' ×', () => {
        if (error === 'item') chooseItem()
        else if (error === 'skill') { delete draft.skill; draw() }
        else clear()
      }))
      chips.append(btn('自身', () => select({ kind:'self' })), btn('环境',clear))
      if (i) chips.append(btn('撤回', () => act('withdraw')))
      editor.querySelector('[type=submit]').disabled = !!error
    }
    skill.value = draft.skill || ''
    info({ draft, item:chooseItem, skill:v => { draft.skill = v; draw() } })
  }
  function chooseItem(item, place = false) {
    const details = editor.elements.detail
    const previous = draft.placing
    const original = previous && details.value.endsWith(previous) ?
      details.value.slice(0,-previous.length) : details.value
    const request = place ? '请求将' + item.label + '放在所选位置。' : ''
    if (original.length + request.length > details.maxLength) throw Error('请先缩短行动描述。')
    if (place || previous) {
      details.value = original + request
      draft.detail = details.value
    }
    if (place) {
      ctx.local.closeDrawer?.()
      notice('请选择画面位置，确认描述后提交。')
    }
    draft.itemHandle = item?.handle
    draft.placing = request
    draw()
  }
  return { draw, select }
}

function stage(ctx, roomBar) {
  const scene = h('h2', { tabIndex:-1 })
  const status = div('status')
  const buttons = div('scene-actions')
  const picture = panorama(ctx, t => composer.select(t))
  const lines = div('lines')
  const dock = div('dock')
  const sidebar = div('info-rail',roomBar())
  const expand = btn('展开场景', el => {
    el.textContent = root.classList.toggle('show-art') ? '收起场景' : '展开场景'
  },'expand-scene')
  const main = div('stage', div('scene',scene,status,expand),div('turn-bar',picture.controls,buttons),
    picture.picture,lines,dock)
  const root = applyTheme(div('reading',main,sidebar),ctx.state.book.theme)
  const info = rail(ctx,sidebar)
  const composer = actionDock(ctx,dock,picture,info)
  let lastBeat, transcript, slots
  return () => {
    const s = ctx.state
    scene.textContent = s.frame?.scene || '正文'
    picture.update(s.frame)
    if (slots !== JSON.stringify(s.slots)) {
      slots = JSON.stringify(s.slots)
      status.replaceChildren(...strip(ctx))
      buttons.replaceChildren(...actions(ctx))
    }
    const key = JSON.stringify([s.beatId,s.journal,s.entry,s.changes,s.slots.filter(v => v.slot === 'entry-transform')])
    if (key !== transcript) {
      transcript = key
      const prior = s.entry ? s.journal.slice(0,-1) : s.journal
      const current = s.entry && { ...s.entry, changes:s.changes }
      const live = div('live', small(String(s.cursor).padStart(3,'0')), notices(ctx), entry(current))
      const offset = lines.scrollTop
      lines.replaceChildren(div('prior',prior.slice(-2).map(entry)),live)
      const position = () => {
        lines.scrollTop = lastBeat === s.beatId ? offset : live.offsetTop
        lastBeat = s.beatId
      }
      if (lines.isConnected) position()
      else requestAnimationFrame(position)
    }
    composer.draw()
    return root
  }
}

export function reading(ctx, roomBar) {
  if (ctx.state.role === 'keeper') return keeper(ctx,roomBar)
  ctx.local.update ||= stage(ctx,roomBar)
  return ctx.local.update()
}
