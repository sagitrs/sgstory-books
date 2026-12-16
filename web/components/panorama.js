import { h, div, btn, media, report } from './ui.js'

const radians = Math.PI * 2
const cardinal = { north: '北', east: '东', south: '南', west: '西' }
const direction = dir => cardinal[dir] || dir
const compass = ['北','东','南','西']
const byFog = (a,b) => Number(b.state === 'fog') - Number(a.state === 'fog')

function layer(g, v, image) {
  const { width, height } = g.canvas
  const X = width / 100, Y = height / 100
  const x = v.x * X, y = v.y * Y
  const rect = a => a.map((n,i) => n * (i % 2 ? Y : X))
  g.save()
  if (v.kind === 'filter') {
    g.filter = 'brightness(' + v.brightness + ') saturate(' + v.saturation + ')'
    g.drawImage(g.canvas, 0, 0)
  } else if (v.kind === 'crack') {
    g.translate(x,y)
    g.strokeStyle = '#eeeeeeaa'
    for (let ray = 0; ray < 6; ray++) {
      g.rotate(radians/6)
      g.beginPath()
      g.moveTo(0,0)
      g.lineTo(X,-Y)
      g.lineTo(2*X,0)
      g.lineTo(3*X,Y)
      g.stroke()
    }
  } else if (v.kind === 'copy') {
    g.drawImage(g.canvas, ...rect(v.source), ...rect(v.dest))
  } else if (v.kind === 'shade' || v.kind === 'glow') {
    g.fillStyle = v.color
    g.globalAlpha = v.opacity ?? 0.34
    if (v.kind === 'glow') {
      const glow = g.createRadialGradient(x,y,0,x,y,v.radius * X)
      glow.addColorStop(0, v.color)
      glow.addColorStop(1, 'transparent')
      g.fillStyle = glow
      g.globalCompositeOperation = 'screen'
    }
    g.fillRect(0,0,width,height)
  } else if (image && v.crop) {
    const [l,t,r,b] = rect(v.crop)
    g.beginPath()
    g.rect(l,t,r-l,b-t)
    g.clip()
    g.drawImage(image,0,0,width,height)
  } else if (image && (v.size || v.height)) {
    const a = (v.height || v.size) * Y
    const w = v.width ? v.width * X : a * image.width / image.height
    g.translate(x,y)
    g.rotate(v.angle || 0)
    g.drawImage(image,-w/2,v.width ? -a/2 : -a,w,a)
  } else if (image) g.drawImage(image,0,0,width,height)
  g.restore()
}

function overlays(g, view) {
  const X = g.canvas.width / 100, Y = g.canvas.height / 100
  for (const m of [...(view.masks || [])].sort(byFog).reverse()) {
    for (const [x,y,a,b] of m.shapes) {
      g.save()
      g.beginPath()
      g.ellipse(x*X,y*Y,a*X,b*Y,0,0,radians)
      if (m.state === 'blur') {
        g.save()
        g.clip()
        g.filter = 'blur(14px)'
        g.drawImage(g.canvas,0,0)
        g.restore()
      }
      g.fillStyle = { fog: '#394645', blur: '#cbc1a355', failed: '#281c1cee' }[m.state]
      g.shadowColor = g.fillStyle
      g.shadowBlur = 27
      g.fill()
      g.restore()
    }
  }
}

export function plate(view, signal, previous) {
  const canvas = h('canvas', { width: 1344, height: 756, role: 'img', 'aria-label': view.alt || '场景插图' })
  if (view.paintKey) canvas.dataset.view = view.paintKey
  if (view.paintKey && previous?.dataset.view === view.paintKey && previous.dataset.painted) {
    canvas.width = previous.width
    canvas.height = previous.height
    canvas.getContext('2d').drawImage(previous,0,0)
    canvas.dataset.painted = 'true'
    return canvas
  }
  async function paint() {
    const layers = view.layers || []
    const images = await Promise.all([view,...layers].map(async part =>
      part.url ? createImageBitmap(await media(part.url, signal)) : null))
    try {
      if (signal?.aborted) return
      const base = images[0]
      const g = canvas.getContext('2d')
      if (base && view.crop) {
        const [x,y,r,b] = view.crop
        canvas.width = (r-x)*base.width/100
        canvas.height = (b-y)*base.height/100
        g.drawImage(base,x*base.width/100,y*base.height/100,canvas.width,canvas.height,0,0,canvas.width,canvas.height)
      } else if (base) g.drawImage(base,0,0,canvas.width,canvas.height)
      layers.forEach((v,i) => layer(g,v,images[i+1]))
      overlays(g,view)
      canvas.dataset.painted = 'true'
      canvas.dispatchEvent(new Event('painted'))
    } finally { images.forEach(image => image?.close()) }
  }
  paint().catch(error => { if (canvas.isConnected && !signal?.aborted) report(error) })
  return canvas
}

function hit(view, x, y) {
  const targets = [...view.masks].sort(byFog).concat(view.hotspots)
  const t = targets.find(v => v.shapes.some(([cx,cy,a,b]) => ((x-cx)/a)**2 + ((y-cy)/b)**2 <= 1))
  return { kind: !t ? 'point' : t.state ? 'zone' : 'hotspot', label: t?.label || '位置',
    handle: t?.handle, dir: view.dir, x, y }
}

export function validTarget(frame, target) {
  if (!target?.dir) return true
  const view = frame?.views.find(v => v.dir === target.dir)
  if (!view) return false
  const actual = hit(view, target.x, target.y)
  return actual.kind === target.kind && actual.handle === (target.handle ?? undefined) &&
    actual.label === target.label
}

export function panorama(ctx, select) {
  const { local } = ctx
  const picture = div('picture')
  const heading = h('strong')
  const list = div('target-list')
  const toggle = btn('目标列表', () => expand(list.hidden), '', { 'aria-expanded': false })
  const controls = div('directions',
    btn('‹', () => turn(-1), 'arrow', { 'aria-label': '向左转' }), heading,
    btn('›', () => turn(1), 'arrow', { 'aria-label': '向右转' }), toggle, list)
  function expand(open) {
    toggle.ariaExpanded = String(open)
    list.hidden = !open
  }
  controls.onkeydown = e => {
    if (e.key === 'Escape' && !list.hidden) { expand(false); toggle.focus() }
  }
  document.addEventListener('pointerdown', e => {
    if (!controls.contains(e.target)) expand(false)
  }, { signal: ctx.scope.signal })
  let frame, views, paint, selected, current
  ctx.scope.signal.addEventListener('abort', () => paint?.abort())
  function turn(step) {
    if (views.length) show(views[(views.indexOf(current) + step + views.length) % views.length])
  }
  ctx.turn = turn
  function mark(target) {
    selected = target
    picture.querySelector('.selected-pin')?.remove()
    if (current && target?.dir === current.dir) pin(target.x, target.y, 'selected-pin')
  }
  function pin(x,y,cls) {
    const dot = div(cls)
    dot.style.left = x + '%'
    dot.style.top = y + '%'
    picture.append(dot)
  }
  function show(view) {
    expand(false)
    current = view
    paint?.abort()
    const pick = value => { expand(false); select(value) }
    list.replaceChildren(btn('自身', () => pick({ kind:'self' })), btn('环境', () => pick({ kind:'ambient' })))
    for (const b of controls.querySelectorAll('.arrow')) b.disabled = views.length < 2
    heading.textContent = direction(view?.dir) || '—'
    if (!view) return picture.replaceChildren('插图暂不可见')
    local.dir = view.dir
    paint = new AbortController()
    const canvas = plate(view, paint.signal)
    let start, moved
    canvas.onpointerdown = e => {
      start = e.isPrimary ? e : null
      moved = !start
    }
    canvas.onpointercancel = () => { start = null; moved = true }
    canvas.onpointerup = e => {
      if (!start || e.pointerId !== start.pointerId) return
      const dx = e.clientX - start.clientX, dy = e.clientY - start.clientY
      moved = Math.hypot(dx,dy) > 12
      if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy) * 1.5) turn(dx < 0 ? 1 : -1)
    }
    canvas.onclick = e => {
      if (moved) return
      const bounds = canvas.getBoundingClientRect()
      pick(hit(view, (e.clientX-bounds.left)*100/bounds.width, (e.clientY-bounds.top)*100/bounds.height))
    }
    picture.replaceChildren(canvas)
    for (const spot of view.hotspots) pin(...spot.shapes[0].slice(0,2),'pin')
    mark(selected)
    for (const t of [...view.masks,...view.hotspots]) {
      list.append(btn(t.label, () => pick(hit(view,...t.shapes[0].slice(0,2))), 'target'))
    }
  }
  function update(next) {
    if (views && JSON.stringify(next) === JSON.stringify(frame)) return
    frame = next
    views = [...(frame?.views || [])].sort((a,b) => compass.indexOf(direction(a.dir)) - compass.indexOf(direction(b.dir)))
    if (local.scene !== frame?.sceneId) {
      local.scene = frame?.sceneId
      local.dir = frame?.defaultDir
    }
    const nextView = views.find(v => v.dir === local.dir) || views[0]
    // Keep the current pixels, but always use the latest grants when turning.
    if (nextView?.paintKey && current?.paintKey === nextView.paintKey &&
        picture.querySelector('canvas[data-painted]')) {
      current = nextView
      for (const b of controls.querySelectorAll('.arrow')) b.disabled = views.length < 2
    } else show(nextView)
  }
  return { controls, picture, mark, update }
}
