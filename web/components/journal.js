import { h, div, p, small, row } from './ui.js'

export function dice(card) {
  if (!card) return
  return h('figure', { className: 'dice' },
    row(h('strong', null, card.label), card.result,
      card.threshold != null && ' / ' + card.threshold, h('b', null, card.grade)),
    card.summary && small(card.summary),
    card.inputs && Object.entries(card.inputs).filter(([key]) => !['skill','difficulty'].includes(key))
      .map(([key,value]) => small(key,' · ',value)),
    card.faces && small('骰面 · ' + card.faces.join('、')),
    card.alternatives && small('候选 · ' + card.alternatives.join('、')),
    card.difficulty && small('难度 · ' + card.difficulty))
}

export function entry(line) {
  if (!line) return p('等待下一行…')
  const privateLine = line.whisper || line.kind === 'reject'
  return h('article', { className: privateLine ? 'whisper' : '' },
    small(line.speaker, privateLine && ' · 仅你可见'), p(line.text),
    dice(line.card || line.dice), line.ending && p(line.ending),
    line.changes?.map(v => small(v.label, ' ', v.delta ?? (v.condition === 'add' ? '＋' : '−'),
      v.value != null && ' → ' + v.value)),
    line.kind === 'choice' && line.options?.every(o => typeof o === 'string') && small(line.options.join(' · ')))
}
export const journal = lines => div('journal', lines.map(entry))
