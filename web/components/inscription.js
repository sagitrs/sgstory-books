import { h, div, small, p, btn } from './ui.js'

export function likeness(card) {
  return card.portrait ? h('img', { src:card.portrait, alt:card.name + '肖像', className:'likeness' }) :
    div('likeness monogram', Array.from(card.name)[0])
}

export function inscription(card, { solo, ready, roster } = {}) {
  const bio = card.summary || card.tagline || card.strengths?.slice(0,2).join(' · ')
  const summary = bio && p(bio)
  const more = btn('展开', button => {
    const open = summary.classList.toggle('full')
    button.ariaExpanded = String(open)
    button.textContent = open ? '收起' : '展开'
  }, 'link', { hidden:true, 'aria-expanded':false })
  if (roster && summary) {
    requestAnimationFrame(() => {
      if (summary.isConnected) more.hidden = summary.scrollHeight <= summary.clientHeight + 1
    })
  }
  return div('inscription', !solo && likeness(card),
    div('byline', h('h3',null,card.name,card.self && '（你）'), small(card.occupation)),
    div('imprint', div('seal','印'),small('已确认')),
    div('biography', summary, roster && summary && more,
      card.displayName && small('由 ',card.displayName,' 饰演'),
      Boolean(ready) && small('已准备 ✓')))
}
