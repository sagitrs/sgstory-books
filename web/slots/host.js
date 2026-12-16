import { api } from '../transport.js'
import { h, div, row, p, small, title, btn, field, option, modal, dismiss, report } from '../components/ui.js'
import { plate } from '../components/panorama.js'

const slots = (ctx, name) => ctx.state.slots.filter(s => s.slot === name)
export function strip(ctx) {
  return slots(ctx,'stage-top-bar').map(s => div('strip', s.text || s.label,
    s.badges?.filter(v => !s.text?.includes(v)).map(v => small(v))))
}
export function notices(ctx) {
  return slots(ctx,'entry-transform').map(s => div('notice', s.label, ' · ', s.text || '部分记录已省略'))
}
export function actions(ctx) {
  return slots(ctx,'viewport-action').map(s => btn(s.label, () =>
    inspect(ctx, slots(ctx,'inspector-modal').find(v => v.handle === s.handle) || s), 'primary'))
}
export function drawerTabs(ctx) {
  return slots(ctx,'drawer-tab').map(s => ({
    id: s.handle, label: s.label, title: s.label,
    render: () => s.component === 'inspection' ?
      btn(s.label, () => inspect(ctx, s)) :
      div('', s.items?.map(v => div('item', title(v.label), p(v.text), small(v.attribution))))
  }))
}

function inspect(ctx, slot) {
  const controls = row()
  const output = div('inspection')
  const body = div('inspector', controls, output)
  const picker = h('select', { 'aria-label': '选择目标' })
  const angles = h('select', { 'aria-label': '选择视角' })
  const signal = modal(slot.label, body, true, state => {
    const next = state.slots.find(s => s.handle === slot.handle && s.slot === slot.slot &&
      s.component === slot.component && s.label === slot.label)
    if (!next) return dismiss()
    update(next)
  })
  let pending
  signal.addEventListener('abort', () => pending?.abort())
  async function read() {
    pending?.abort()
    pending = new AbortController()
    const { signal } = pending
    const { rev, seat, policyRev } = ctx.state
    const query = new URLSearchParams({ rev })
    if (picker.value) query.set('target',picker.value)
    if (angles.value) query.set('angle',angles.value)
    output.replaceChildren('翻阅中…')
    const doc = await api(ctx.base + 'capabilities/' + slot.handle + '/read?' + query, { signal })
    if (signal.aborted || ctx.state.seat !== seat || ctx.state.rev !== rev ||
        doc.rev !== rev || doc.policyRev !== policyRev) return
    output.replaceChildren(title(doc.title), div('notice', doc.notice),
      ...(doc.frame ? [plate(doc.frame,signal)] : []), p(doc.caption),
      ...doc.entities.map(e => p(e.name || e.label)))
  }
  function choose() {
    const list = (slot.options || []).filter(o => o.handle === picker.value && o.angle)
    const angle = angles.value
    angles.replaceChildren(...list.map(o => option(o.angle, o.label)))
    if (list.some(o => o.angle === angle)) angles.value = angle
    if (list.length && !angles.isConnected) controls.append(field('视角',angles))
    if (!list.length && angles.isConnected) angles.parentNode.remove()
    read().catch(report)
  }
  function update(next) {
    slot = next
    const groups = new Map((slot.options || []).map(o => [o.handle, o.group || o.label]))
    const target = picker.value
    picker.replaceChildren(...Array.from(groups, ([key,label]) => option(key,label)))
    if (groups.has(target)) picker.value = target
    if (groups.size && !picker.isConnected) controls.prepend(field('目标',picker))
    if (!groups.size && picker.isConnected) picker.parentNode.remove()
    choose()
  }
  picker.onchange = choose
  angles.onchange = () => read().catch(report)
  update(slot)
}

let audio, active, enabled = false
export const soundOn = () => enabled
export function toggleSound(ctx) {
  enabled = !enabled
  ambience(ctx)
}
export function ambience(ctx) {
  const slot = ctx && slots(ctx,'ambient-chrome')[0]
  const recipe = slot?.audio || {}
  const key = slot && enabled ? JSON.stringify(recipe) : null
  if (active === key) return
  active = key
  audio?.close()
  audio = null
  if (!key || !window.AudioContext) return
  audio = new AudioContext()
  const bounded = (v,min,max,base) => Number.isFinite(v) ? Math.min(max,Math.max(min,v)) : base
  const buffer = audio.createBuffer(1, audio.sampleRate * 2, audio.sampleRate)
  const data = buffer.getChannelData(0)
  for (let i=0; i<data.length; i++) data[i] = Math.random()*2-1
  const noise = audio.createBufferSource()
  noise.buffer = buffer
  noise.loop = true
  const filter = audio.createBiquadFilter()
  filter.frequency.value = bounded(recipe.filterHz,120,1500,450)
  const level = audio.createGain()
  level.gain.value = bounded(recipe.noiseGain,0,.09,.035)
  noise.connect(filter).connect(level).connect(audio.destination)
  noise.start()
  const hum = audio.createOscillator()
  hum.frequency.value = bounded(recipe.humHz,40,180,76)
  const gain = audio.createGain()
  gain.gain.value = bounded(recipe.humGain,0,.02,.005)
  hum.connect(gain).connect(audio.destination)
  hum.start()
}
