import { h, div, btn, row, media, report } from './ui.js'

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
  for (const spot of view.hotspots || []) {
    const [x,y] = spot.shapes[0]
    g.beginPath()
    g.arc(x*X,y*Y,X*0.88,0,radians)
    g.strokeStyle = 'white'
    g.lineWidth = 2.5
    g.fillStyle = '#271e1977'
    g.fill()
    g.stroke()
  }
}

export function plate(view, signal) {
  const canvas = h('canvas', { width: 1344, height: 756, role: 'img', 'aria-label': view.alt || '场景插图' })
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

export function panorama(ctx, select) {
  const { local, state: { frame } } = ctx
  if (!frame?.views.length) return div('empty-plate','插图暂不可见')
  const views = [...frame.views].sort((a,b) => compass.indexOf(direction(a.dir)) - compass.indexOf(direction(b.dir)))
  if (local.scene !== frame.sceneId) {
    local.scene = frame.sceneId
    local.dir = frame.defaultDir
  }
  const picture = div('picture')
  const targets = row()
  const directions = row()
  const turn = n => show(views[(views.findIndex(v => v.dir === local.dir) + n + views.length) % views.length])
  const prev = btn('‹', () => turn(-1), 'arrow prev', { 'aria-label': '向左转' })
  const next = btn('›', () => turn(1), 'arrow next', { 'aria-label': '向右转' })
  function show(view) {
    local.dir = view.dir
    const canvas = plate(view)
    let start, moved
    canvas.onpointerdown = e => { start = e.clientX; moved = false }
    canvas.onpointerup = e => {
      if (Math.abs(e.clientX-start) > 40) {
        moved = true
        turn(e.clientX < start ? 1 : -1)
      }
    }
    canvas.onclick = e => {
      if (moved) return
      const bounds = canvas.getBoundingClientRect()
      select(hit(view, (e.clientX-bounds.left)*100/bounds.width, (e.clientY-bounds.top)*100/bounds.height))
    }
    picture.replaceChildren(canvas)
    if (views.length > 1) picture.append(prev,next)
    targets.replaceChildren(...[...view.masks,...view.hotspots].map(t =>
      btn(t.label, () => select(hit(view,...t.shapes[0].slice(0,2))), 'target')))
    Array.from(directions.children).forEach((b,i) => b.ariaPressed = String(views[i] === view))
  }
  views.forEach(v => directions.append(btn(direction(v.dir), () => show(v))))
  ctx.turn = turn
  show(views.find(v => v.dir === local.dir) || views[0])
  return div('panorama', picture, div('between', directions, targets))
}
