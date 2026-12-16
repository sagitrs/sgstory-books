import { api } from '../transport.js'
import { h, div, row, p, small, title, btn, field, option, modal, report } from '../components/ui.js'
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
  return slots(ctx,'drawer-tab').map(s => s.component === 'inspection' ?
    [s.label, null, () => inspect(ctx, s)] :
    [s.label, () => div('', s.items?.map(v => div('item', title(v.label), p(v.text), small(v.attribution))))])
}

function inspect(ctx, slot) {
  const { rev, policyRev, seat } = ctx.state
  const body = div('inspector')
  const signal = modal(slot.label, body, true)
  const options = slot.options || []
  const groups = [...new Map(options.map(o => [o.handle, o.group || o.label]))]
  const picker = h('select', { 'aria-label': '选择目标' }, groups.map(([key,label]) => option(key,label)))
  const angles = h('select', { 'aria-label': '选择视角' })
  const controls = row()
  const output = div('inspection')
  body.append(controls,output)
  let serial = 0
  async function read() {
    const request = ++serial
    const query = new URLSearchParams({ rev })
    if (picker.value) query.set('target',picker.value)
    if (angles.value) query.set('angle',angles.value)
    output.replaceChildren('翻阅中…')
    const doc = await api(ctx.base + 'capabilities/' + slot.handle + '/read?' + query, { signal })
    if (signal.aborted || request !== serial || ctx.state.seat !== seat || ctx.state.rev !== rev ||
        doc.rev !== rev || doc.policyRev !== policyRev) return
    output.replaceChildren(title(doc.title), div('notice', doc.notice),
      ...(doc.frame ? [plate(doc.frame,signal)] : []), p(doc.caption),
      ...doc.entities.map(e => p(e.name || e.label)))
  }
  function choose() {
    const list = options.filter(o => o.handle === picker.value && o.angle)
    angles.replaceChildren(...list.map(o => option(o.angle, o.label)))
    if (!controls.childElementCount && groups.length) controls.append(field('目标',picker))
    if (list.length && !angles.isConnected) controls.append(field('视角',angles))
    if (!list.length && angles.isConnected) angles.parentNode.remove()
    read().catch(report)
  }
  picker.onchange = choose
  angles.onchange = () => read().catch(report)
  choose()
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
