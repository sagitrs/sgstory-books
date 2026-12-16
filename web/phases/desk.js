import { api } from '../transport.js'
import { bookLink, roomLink, synopsisOf } from '../store.js'
import { h, div, btn, p, small, field, title, input, form, submit, applyTheme } from '../components/ui.js'

export function mark(book) {
  return book.public.emblem ? h('img', { className: 'emblem', alt: '', src: book.public.emblem }) : div('ornament', '✧')
}
export function cover(book, action, caption = '翻开', index = '') {
  const face = btn([div('rules', small(index), mark(book), h('strong', null, book.title),
    book.public.cover && h('img', { className: 'cover-art', alt: '', src: book.public.cover }),
    small(book.public.tone || '故事书'), div('cover-caption', caption))], action, 'cover',
    { 'aria-label': caption + '《' + book.title + '》' })
  return applyTheme(face, book.theme)
}
export function invited(room, book, flip) {
  const action = room.joined ? '继续上次阅读' : '翻开'
  return div('invited', small('来自朋友的邀请'), cover(book, flip, action),
    div('plaque', room.title, '　·　', room.code), btn(action, flip, 'gold'),
    btn('改用其他桌号', () => location.assign('/'), 'link'))
}

export async function desk() {
  const { books, tables, editions, presetOnly } = await api('desk')
  const archive = await Promise.all(editions.reverse().map(async entry => {
    const book = books.find(b => b.id === entry.book_id) ||
      await synopsisOf(entry.book_id).catch(() => null)
    const label = new Date(entry.created_at * 1000).toLocaleString('zh-CN')
    const read = () => location.assign('/#edition/' + entry.id)
    return book ? cover(book, read, '翻阅本局', label) : btn(entry.book_id + ' · ' + label, read)
  }))
  const code = input('code', '输入桌号', '', 32)
  code.pattern = '[a-zA-Z0-9_\\-]{3,32}'
  const join = form(data => location.assign(roomLink(data.code.trim().toUpperCase())),
    field('加入朋友的桌', code), submit('前往'))
  join.className = 'join'
  return div('desk ' + (presetOnly ? 'quiet' : ''),
    div('between', title(presetOnly ? '桌签' : '我的书架'), join),
    !presetOnly && [
      div('shelf', books.map((book, i) => cover(book, () => location.assign(bookLink(book.id)),
        '翻开', '卷 ' + String(i + 1).padStart(2, '0'))),
      !books.length && p('此书暂未上架。')),
      div('between', title('在读 · ' + tables.length), books.length > 0 &&
        btn('新开一桌', () => location.assign(bookLink(books[0].id)), 'gold')),
      div('tables', tables.map(t => btn([t.title, small(t.code)], () => location.assign(roomLink(t.code))))),
    ],
    title('已装订 · ' + editions.length),
    archive.length ? div('shelf archive', archive) : p('合上最后一页，你的故事会留在这里。'))
}
