import { h, div, small, p, btn, applyTheme } from './ui.js'
import { inscription, likeness } from './inscription.js'

const narrow = matchMedia('(max-width:959px)')
const reduced = matchMedia('(prefers-reduced-motion:reduce)')
const quiet = () => reduced.matches || document.documentElement.classList.contains('quiet-motion')
const ease = 'cubic-bezier(.22,.72,.18,1)'
const width = () => narrow.matches ? 1 : 2
const start = page => Math.floor(page / width()) * width()

function read(key) {
  try { return JSON.parse(sessionStorage.getItem(key)) } catch { return null }
}
function save(key, stage, page) {
  try { sessionStorage.setItem(key,JSON.stringify({ stage, page })) } catch { /* tab storage unavailable */ }
}

function castPage(cards, page) {
  const first = start(page)
  const visible = cards.slice(first,first + width())
  const solo = cards.length === 1 && !narrow.matches
  const leaves = visible.map(card => div('leaf',inscription(card,{ solo })))
  if (solo) leaves.unshift(div('leaf solo',likeness(cards[0])))
  else if (leaves.length < width()) leaves.push(div('leaf party',h('h3',null,'同行者'),
    cards.map((c,i) => p(String(i+1).padStart(2,'0'),'　',c.name,c.self && '（你）'))))
  return div('folio',leaves)
}

function introPage(state, exit) {
  const { intro } = state.opening
  const text = div('leaf introduction',small('第一章'),h('h2',null,intro?.scene || '故事导入'),
    intro?.speaker && small(intro.speaker), p(intro?.text))
  const picture = btn('',exit,'inset',{ 'aria-label':'从插图进入故事', hidden:true })
  return div('folio opening',text,div('leaf illustration',picture))
}

// The opening has no media cache. Only copy a painted first-beat canvas from
// the current projection. Subsequent beats and other directions use text alone.
function mirror(stage, inset, ctx) {
  const source = stage?.querySelector('canvas[data-painted]')
  const { cursor, frame } = ctx.state
  const view = frame?.views.find(v => v.dir === ctx.local.dir)
  const show = source && cursor === 1 && view?.url && view.dir === frame.defaultDir
  inset.hidden = !show
  inset.replaceChildren()
  if (show) inset.append(copy(source))
}

function copy(source) {
  const canvas = h('canvas',{ width:source.width, height:source.height, 'aria-hidden':true })
  canvas.getContext('2d').drawImage(source,0,0)
  return canvas
}

function swipe(surface, move) {
  let origin
  surface.onpointerdown = e => { origin = e.isPrimary ? e : null }
  surface.onpointercancel = () => { origin = null }
  surface.onpointerup = e => {
    if (!origin || e.pointerId !== origin.pointerId) return
    const dx = e.clientX - origin.clientX, dy = e.clientY - origin.clientY
    origin = null
    if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy) * 1.5) move(dx < 0 ? 1 : -1)
  }
}

export function createPortal(main,mast) {
  const layer = document.querySelector('#portal-layer')
  let key, phase, policy, book, cut

  function block(on) {
    main.inert = mast.inert = on
  }
  function clear(focus = true) {
    book?.observer.disconnect()
    book = null
    if (cut) {
      clearTimeout(cut.timer)
      for (const animation of cut.animations) animation.cancel()
      cut = null
    }
    layer.replaceChildren()
    delete layer.dataset.cut
    delete layer.dataset.portalFade
    block(false)
    if (focus) {
      const heading = main.querySelector('h2') || main
      heading.tabIndex = -1
      heading.focus({ preventScroll:true })
    }
  }

  // One bounded timeline owns every temporary animation, including those on
  // the live HUD. No interaction waits for animationend or for media decoding.
  function begin(kind, duration) {
    block(true)
    layer.dataset.cut = kind
    layer.firstElementChild.inert = true
    cut = { animations:[], timer:setTimeout(clear,duration) }
  }
  function animate(node, frames, duration, delay = 0, easing = 'ease-out') {
    if (node) cut.animations.push(node.animate(frames,{ duration, delay, easing, fill:'both' }))
  }
  function fade(node, duration, delay = 0, out = false) {
    animate(node,{ opacity:out ? [1,0] : [0,1] },duration,delay)
  }
  function dissolve(kind) {
    begin(kind,150)
    layer.dataset.portalFade = ''
    fade(layer,150,0,true)
  }
  function travel(canvas, a, b, reverse) {
    const moving = copy(canvas)
    moving.className = 'travelling'
    Object.assign(moving.style,{ left:b.left+'px', top:b.top+'px', width:b.width+'px', height:b.height+'px' })
    layer.append(moving)
    const path = [
      { transform:'translate('+(a.left-b.left)+'px,'+(a.top-b.top)+'px) scale('+a.width/b.width+')',
        clipPath:'inset(2% round 4px)' },
      { transform:'translate(0,0) scale(1)', clipPath:'inset(0)' }
    ]
    if (reverse) animate(moving,path.reverse(),440,100,'cubic-bezier(.42,0,.22,1)')
    else animate(moving,path,420,40,ease)
    return moving
  }

  function exit(skip = false) {
    if (!book || cut) return
    const { revisit, shell, observer, page } = book
    if (!revisit) save(key,'done',page)
    observer.disconnect()
    book = null
    shell.classList.add('leaving')
    const plate = shell.querySelector('.inset canvas')
    const a = plate?.getBoundingClientRect()
    const b = main.querySelector('.picture')?.getBoundingClientRect()
    const bounds = shell.querySelector('.leaves').getBoundingClientRect()
    if (skip || revisit || quiet() || !a?.width || !b?.width ||
        a.top < bounds.top || a.bottom > bounds.bottom || a.top < 0 || a.bottom > innerHeight)
      return dissolve('exit')

    begin('dive',640)
    cut.source = main.querySelector('.picture canvas')
    const moving = travel(plate,a,b,false)
    plate.style.visibility = 'hidden'
    for (const el of shell.querySelectorAll('.binding > *')) fade(el,90,0,true)
    shell.style.transformOrigin = a.left + a.width/2 + 'px ' + (a.top + a.height/2) + 'px'
    animate(shell,{ opacity:[1,0], transform:['scale(1)',narrow.matches ? 'scale(1.04)' : 'scale(1.08)'] },320,80,ease)
    // Reveal the real stage beneath the travelling canvas only at the landing.
    fade(main.querySelector('.picture canvas'),10,450)
    fade(moving,20,460,true)
    for (const el of main.querySelectorAll('.lines,.pin,.selected-pin')) fade(el,140,340)
    const groups = ['.scene,.turn-bar,.room-bar,.identity','.tabs,.panel','.dock']
    groups.forEach((selector,i) => {
      for (const el of main.querySelectorAll(selector))
        animate(el,{ opacity:[0,1], transform:[narrow.matches ? 'translateY(4px)' : 'translateY(6px)','none'] },120,460+i*30)
    })
  }

  function move(step) {
    if (!book || cut) return
    const { page, ctx } = book
    const count = ctx.state.opening.cast.length
    const index = page === 'intro' ? count : start(page)
    if (step > 0 && index === count || step < 0 && !index) return
    const target = step > 0 ? index + width() : start(index-1)
    show(target >= count ? 'intro' : target,step)
  }

  function show(page, turn = 0) {
    const { ctx, revisit, shell, leaves, label, back, next, observer } = book
    const { cast } = ctx.state.opening
    if (!Number.isInteger(page) || page < 0 || page >= cast.length) page = 'intro'
    book.page = page
    if (!revisit) save(key,'viewing',page)
    observer.disconnect()
    const intro = page === 'intro'
    const first = intro ? cast.length : start(page)
    const end = Math.min(first + width(),cast.length)
    const range = (first+1) + (end > first+1 ? '–'+end : '')
    label.textContent = intro ? '故事导入' : '出场人物志　' + range + ' / ' + cast.length
    back.disabled = !first
    next.textContent = intro ? (revisit ? '返回当前故事' : '踏入故事') : '翻下一页 ›'
    const folio = intro ? introPage(ctx.state,() => exit()) : castPage(cast,page)
    leaves.replaceChildren(folio)
    leaves.scrollTop = 0
    if (intro) {
      const stage = main.querySelector('.picture')
      if (stage) {
        observer.observe(stage,{childList:true,subtree:true,attributes:true,attributeFilter:['data-painted']})
        mirror(stage,folio.querySelector('.inset'),ctx)
      }
    }
    if (turn && !quiet()) folio.classList.add(turn > 0 ? 'forward' : 'backward')
    if (!shell.contains(document.activeElement)) next.focus({ preventScroll:true })
  }

  function update() {
    const s = book.ctx.state
    book.nudge.hidden = !s.commands.some(c => c === 'choose' || c === 'respond')
    if (s.cursor !== 1 && book.page === 'intro') {
      const inset = book.leaves.querySelector('.inset')
      inset.hidden = true
      inset.replaceChildren()
    }
    const signature = JSON.stringify(s.opening)
    if (book.signature !== signature) {
      book.signature = signature
      show(book.page)
    }
  }

  function open(ctx,page,revisit = false) {
    const label = h('h2',{ 'aria-live':'polite', 'aria-atomic':true })
    const leaves = div('leaves')
    const back = btn('上一页',() => move(-1))
    const next = btn('',() => book.page === 'intro' ? exit() : move(1),'primary')
    const nudge = btn('轮到你了 · 进入正文',() => exit(true),'nudge')
    const shell = applyTheme(div('portal-desk',div('spread binding',
      div('between',label,btn('跳过序幕 ⟫',() => exit(true),'link')),
      nudge, leaves, div('between',back,next))),ctx.state.book.theme)
    const observer = new MutationObserver(() => {
      const inset = leaves.querySelector('.inset')
      if (inset && shell.isConnected) mirror(main.querySelector('.picture'),inset,ctx)
    })
    book = { ctx, page, revisit, shell, label, leaves, nudge, next, back, observer }
    swipe(leaves,move)
    block(true)
    layer.replaceChildren(shell)
    update()
  }

  function pull(stage, rect) {
    const art = main.querySelector('.epilogue canvas')
    stage.inert = true
    const previous = stage.querySelector('.picture canvas')
    if (!art?.dataset.view || previous?.dataset.view !== art.dataset.view) previous?.remove()
    layer.append(stage)
    if (quiet() || !art || !rect?.width) return dissolve('pull')
    begin('pull',600)
    previous?.remove()
    const a = art.getBoundingClientRect()
    const moving = travel(art,a,rect,true)
    const paint = () => {
      if (moving.isConnected) moving.getContext('2d').drawImage(art,0,0,moving.width,moving.height)
    }
    if (art.dataset.painted) paint()
    else art.addEventListener('painted',paint,{ once:true })
    for (const el of stage.querySelectorAll('.scene,.turn-bar,.info-rail>*,.dock,.pin,.selected-pin')) fade(el,120,0,true)
    fade(stage,340,160,true)
    animate(main.querySelector('.epilogue'),{
      transform:[narrow.matches ? 'scale(1.04)' : 'scale(1.08)','none']
    },340,160,ease)
    fade(art,10,530)
    for (const el of main.querySelectorAll('.leaf > :not(canvas)')) fade(el,180,420)
  }

  function close(page, rect) {
    page.style.margin = '0'
    const old = div('closing-page',page)
    Object.assign(old.style,{ left:rect.left+'px',top:rect.top+'px',width:rect.width+'px' })
    layer.append(old)
    if (quiet()) return dissolve('close')
    begin('close',380)
    animate(page.querySelector('.sign-line'),{ opacity:[.8,1] },80)
    fade(old,220,80,true)
    const cover = main.querySelector('.cover')
    animate(cover,narrow.matches ? { clipPath:['inset(0 0 0 100%)','inset(0)'] } :
      { transformOrigin:['left center','left center'],
        transform:['translateX(50%) scaleX(.01)','translateX(0) scaleX(1)'] },220,80,ease)
    for (const el of main.querySelectorAll('.archive > :not(.cover)')) fade(el,80,300)
  }

  function render(ctx, draw) {
    const s = ctx.state
    const id = ['portal','v1',ctx.room.instanceId,s.generation,s.seat].join(':')
    const previous = key === id ? phase : null
    const changed = policy !== s.policyRev || key !== id
    const refresh = changed && previous === 'reading' && s.phase === 'reading' && book &&
      { page:book.page, revisit:book.revisit }
    const ending = s.phase === 'epilogue' && previous === 'reading'
    const closing = ctx.closeCommitted && (s.closed || s.phase === 'bound')
    if (changed || phase !== s.phase || closing) clear(false)
    key = id
    policy = s.policyRev
    phase = s.phase
    const outgoing = !changed && (ending || closing) && main.firstElementChild
    const rect = outgoing && (ending ? outgoing.querySelector('.picture') : outgoing)?.getBoundingClientRect()
    draw(ending && outgoing ? outgoing.querySelector('.picture canvas') : null)
    if (closing) delete ctx.closeCommitted
    if (outgoing && closing) return close(outgoing,rect)
    if (outgoing && ending) return pull(outgoing,rect)
    if (s.role !== 'player') return
    if (phase === 'casting') return save(key,'armed',0)
    if (phase !== 'reading') {
      if (previous === 'reading' && read(key)?.stage !== 'done') save(key,'done',0)
      return
    }
    if (cut?.source && !cut.source.isConnected) clear()
    if (cut) return
    if (refresh && s.opening) return open(ctx,refresh.page,refresh.revisit)
    if (book) return update()
    const saved = read(key)
    if (s.cursor === 1 && !s.intent && !s.hasActed && s.opening &&
        (previous === 'casting' || ['armed','viewing'].includes(saved?.stage))) {
      open(ctx,saved?.page ?? 0)
    } else if (saved?.stage !== 'done') save(key,'done',0)
  }

  function keydown(e) {
    if (!book && !cut) return false
    if (!e.altKey && !e.ctrlKey && !e.metaKey && ['ArrowLeft','ArrowRight'].includes(e.key)) {
      e.preventDefault()
      move(e.key === 'ArrowLeft' ? -1 : 1)
    }
    return true
  }

  narrow.addEventListener('change',() => { if (book) show(book.page) })
  const finish = () => { if (cut) clear() }
  window.addEventListener('resize',finish)
  document.addEventListener('visibilitychange',finish)
  reduced.addEventListener('change',finish)
  return { render, keydown, revisit:ctx => open(ctx,0,true) }
}
