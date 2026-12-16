import { h, div, p, row, small, title, btn, media } from './ui.js'
import { journal } from './journal.js'
import { drawerTabs } from '../slots/host.js'

function scores(label, values, pick) {
  if (!values || !Object.keys(values).length) return
  return [title(label), div('scores', Object.entries(values).map(([k,v]) => pick ?
    btn([k,h('b',null,v)], () => pick(k), 'between') : div('between', k, h('b',null,v))))]
}

function vitals(model, changes = []) {
  if (!model) return
  return [div('vitals', model.tracks?.map(t => {
    const bounded = Number.isFinite(t.current) && Number.isFinite(t.max) && t.max > 0
    return div('track', small(t.label), h('b',null,t.value),
      bounded && h('progress', { max:t.max, value:t.current, 'aria-label':t.label }))
  })), div('badges', model.conditions?.map(c => small(c)), changes.map(c =>
    small(c.label, ' ', c.delta != null ? (c.delta > 0 ? '+' : '') + c.delta : c.condition === 'add' ? '＋' : '−')))]
}

function portrait(profile) {
  return profile?.portrait ? h('img', { src:profile.portrait, alt:'' }) :
    div('monogram', Array.from(profile?.name || '？')[0])
}

export function sheet(model, profile, pick) {
  if (!model && !profile) return p('当前不可查看')
  return div('sheet', row(profile && portrait(profile),
    div('', title(profile?.name || model?.name), small(profile?.occupation))),
  profile?.summary && p(profile.summary), profile?.tagline && p(profile.tagline),
  vitals(model), scores('属性',model?.attributes), scores('技能',model?.skills,pick))
}

async function showMedia(asset, body, signal) {
  const file = await media(asset.url, signal)
  if (signal.aborted || !body.isConnected) return
  if (file.type.startsWith('text/')) body.replaceChildren(p(await file.text()))
  else {
    const src = URL.createObjectURL(file)
    signal.addEventListener('abort', () => URL.revokeObjectURL(src), { once: true })
    body.replaceChildren(h('img', { src, alt: asset.alt }))
  }
}

function inventory(state, edit) {
  const { items, placedItems } = state
  return div('inventory', !items ? p('当前不可查看') : !items.length ? p('暂无随身物品') : [
    !edit && small('可行动时选用'),
    items.map(item => {
      const selected = edit?.draft.itemHandle === item.handle
      return div('item', h('strong',null,item.label), small('× ' + item.count), small(selected ? '已选' : '随身'),
        edit && btn(selected ? '取消选用' : '选用', () => edit.item(selected ? null : item),
          '', { 'aria-pressed':selected }),
        selected && btn('请求放置', () => edit.item(item,true), 'link place'))
    })],
  placedItems?.length > 0 && [title('已放置'), placedItems.map(i => p(i.label + ' × ' + i.count + ' · ' + i.position))])
}

// One persistent panel. On narrow screens its tabs stay outside the scrolling area.
export function rail(ctx, root) {
  const { local, scope } = ctx
  const mobile = matchMedia('(max-width:959px)')
  const face = btn('', () => activate('sheet'), 'face', { 'aria-label':'查看角色' })
  const card = btn('角色卡', () => activate('sheet'), 'card-button')
  const identity = div('identity', face, card)
  const nav = h('nav', { className:'tabs', 'aria-label':'资料' })
  const heading = title('')
  const grow = btn('展开', () => {
    grow.textContent = panel.classList.toggle('tall') ? '缩小' : '展开'
  })
  const close = btn('收起', () => collapse())
  const scroll = div('panel-scroll')
  const panel = div('panel', div('panel-head',heading,grow,close),scroll)
  const shade = div('shade')
  shade.onclick = () => collapse()
  root.append(identity,nav,shade,panel)
  let key = 'items', tabs, origin, request, previous, previousIdentity
  const offsets = new Map()
  const search = h('input', { type:'search', placeholder:'搜索资料', 'aria-label':'搜索资料' })
  const results = div('clues')
  const clues = div('clues', search,results)
  search.oninput = () => renderAssets()
  function renderAssets() {
    request?.abort()
    request = new AbortController()
    const assets = ctx.state.media?.filter(v => v.alt?.includes(search.value.trim()) || !search.value)
    results.replaceChildren(...(assets?.length ? assets.map(asset => {
      const area = div('clue')
      return div('', btn(asset.alt || '查看', () => showMedia(asset,area,request.signal)),area)
    }) : [p('暂无记录')]))
  }
  function block(value) {
    root.previousElementSibling.inert = value
    for (const el of root.children) {
      if (![nav,panel,shade].includes(el)) el.inert = value
    }
  }
  function collapse(back = true) {
    if (!local.closeDrawer) return
    offsets.set(key,scroll.scrollTop)
    delete local.closeDrawer
    root.classList.remove('drawer-open')
    panel.classList.remove('tall')
    grow.textContent = '展开'
    block(false)
    origin?.focus({ preventScroll:true })
    origin = null
    if (back && history.state?.drawer) history.back()
    render()
  }
  scope.signal.addEventListener('abort', () => {
    request?.abort()
    if (local.closeDrawer && history.state?.drawer) history.back()
  })
  mobile.addEventListener('change', () => {
    collapse()
    render()
  }, { signal:scope.signal })
  function activate(id) {
    const opening = mobile.matches && !local.closeDrawer
    if (opening) {
      origin = document.activeElement
      history.pushState({ drawer:true },'')
      local.closeDrawer = collapse
      root.classList.add('drawer-open')
      block(true)
    }
    if (!opening) offsets.set(key, scroll.scrollTop)
    key = id
    render()
    if (opening) close.focus({ preventScroll:true })
  }
  function render() {
    const open = !mobile.matches || !!local.closeDrawer
    const tab = tabs.find(t => t.id === key)
    for (const b of nav.children) b.ariaPressed = String(open && b.dataset.id === key)
    card.ariaPressed = String(open && key === 'sheet')
    if (!open || key !== 'clues') results.replaceChildren()
    if (!open) {
      heading.textContent = ''
      request?.abort()
      scroll.replaceChildren()
      previous = null
      return
    }
    heading.textContent = tab.title
    const signature = JSON.stringify([key,tab.data])
    if (signature === previous) return
    const same = scroll.dataset.tab === key && previous != null
    const offset = same ? scroll.scrollTop : offsets.get(key)
    const active = document.activeElement
    const index = Array.from(scroll.querySelectorAll('button')).indexOf(active)
    previous = signature
    request?.abort()
    scroll.dataset.tab = key
    const content = tab.render()
    if (scroll.firstChild !== content) scroll.replaceChildren(content)
    scroll.scrollTop = offset ?? (key === 'log' ? scroll.scrollHeight : 0)
    if (same && index >= 0) scroll.querySelectorAll('button')[index]?.focus({ preventScroll:true })
  }
  return edit => {
    const s = ctx.state
    const { profile, sheet:model } = s
    const signature = JSON.stringify([profile,model,s.changes])
    if (signature !== previousIdentity) {
      previousIdentity = signature
      face.replaceChildren(portrait(profile), div('',h('strong',null,profile?.name || '角色'), small(profile?.occupation)))
      identity.querySelectorAll('.vitals,.badges').forEach(n => n.remove())
      identity.append(...(vitals(model,s.changes) || []))
      identity.classList.toggle('compact', !model?.tracks?.length)
    }
    const count = s.items ? ' ' + s.items.length : ''
    tabs = [
      { id:'sheet', label:'角色卡', title:'角色卡', data:[profile,model,s.background,!!edit],
        render:() => div('sheet',sheet(model,profile,model?.actions?.includes('check') && edit?.skill),
          s.background && div('whisper',small('仅你可见'),p(s.background))) },
      { id:'items', label:'物品' + count, title:'持有物品',
        data:[s.items,s.placedItems,!!edit,edit?.draft.itemHandle],
        render:() => inventory(s,edit) },
      { id:'clues', label:'线索', title:'可查看资料', data:s.media,
        render:() => { renderAssets(); return clues } },
      ...drawerTabs(ctx).map(t => ({ ...t, data:s.slots })),
      { id:'log', label:'日志', title:'日志', data:s.journal, render:() => journal(s.journal) }
    ]
    if (!tabs.some(t => t.id === key)) {
      key = 'items'
      collapse()
    }
    if (tabs.some((t,i) => nav.children[i]?.dataset.id !== t.id) || nav.childElementCount !== tabs.length) {
      nav.replaceChildren(...tabs.map(t => btn(t.label, () => activate(t.id), '', { 'data-id':t.id })))
    }
    tabs.forEach((t,i) => {
      if (nav.children[i].textContent !== t.label) nav.children[i].textContent = t.label
    })
    render()
  }
}
