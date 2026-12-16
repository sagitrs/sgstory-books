import { api, blob } from '../transport.js'
import { synopsisOf } from '../store.js'
import { h, div, row, small, title, btn, p, field, spread, duration, download, creditButton, report } from '../components/ui.js'
import { entry } from '../components/journal.js'

export async function bound(id) {
  const path = 'editions/' + id
  const [edition, saved, shelf] = await Promise.all([api(path),api(path + '/bookmark'),api('editions')])
  const record = shelf.editions.find(v => v.id === id)
  const source = record && await synopsisOf(record.book_id).catch(() => null)
  const book = { title: edition.title, attribution: edition.credits, theme: source?.theme, allowDownload: edition.allowDownload }
  const { entries, colophon } = edition
  const frames = new Map(edition.frames.map(frame => [frame.id, frame]))
  const panel = div('pages')
  // Fetch only the current opening. Continuous mode uses an explicit reveal
  // so reading a long transcript never pulls in the whole image archive.
  let illustration
  async function show(frame, area) {
    const file = await blob(path + '/frames/' + encodeURIComponent(frame.id))
    if (!area.isConnected) return
    const src = URL.createObjectURL(file)
    const img = h('img', { src, alt: frame.caption || frame.location || '插图' })
    img.onload = img.onerror = () => URL.revokeObjectURL(src)
    area.replaceChildren(img)
  }
  function illustrated(line) {
    const frame = frames.get(line.frameId)
    const area = div('still')
    if (frame && frame !== illustration) {
      illustration = frame
      if (continuous) area.append(btn('查看插图', () => show(frame,area)))
      else show(frame,area).catch(report)
    }
    return div('', small(line.scene), area, entry(line))
  }
  const search = h('input', { type: 'search', placeholder: '搜索正文', oninput: () => { page = 0; draw() } })
  let continuous = false, page = saved.page
  function draw() {
    const q = search.value.trim().toLowerCase()
    const matches = entries.filter(e => [e.text,e.speaker,e.ending,e.card?.label,e.card?.grade].join(' ').toLowerCase().includes(q))
    page = Math.max(0, Math.min(page, matches.length - 1))
    const move = async n => {
      page += n
      draw()
      await api(path + '/bookmark', { body: { page: entries.indexOf(matches[page]) } })
    }
    const controls = div('between',
      btn(continuous ? '逐页阅读' : '连续阅读', () => { continuous = !continuous; draw() }),
      small((continuous ? '' : matches.length ? page + 1 + ' / ' : '') + matches.length + ' 段'))
    const lines = continuous ? matches : matches.slice(page,page+1)
    illustration = null
    panel.replaceChildren(controls, ...lines.map(illustrated))
    if (!matches.length) panel.append(p('没有匹配的段落。'))
    if (!continuous && matches.length) panel.append(div('between',
      btn('上一页', () => move(-1), '', { disabled: !page }),
      btn('下一页', () => move(1), '', { disabled: page === matches.length-1 })))
  }
  draw()
  const exports = ['html','pptx','json'].map(format => btn(format.toUpperCase(), async () => {
    const job = await api(path + '/exports', { body: { format } })
    download(await blob('exports/' + job.jobId + '/file'), edition.title + '.' + format)
  }))
  const content = spread(book, [small('已装订 · 个人藏本'), h('h1',null,edition.title),
    p(edition.chapters.map(c => c.title).join(' · ')), small('时长 · ' + duration(colophon.durationSeconds)),
    title('留名'), colophon.signatures.map(s => row(s.name, s.stamp && div('seal',s.stamp))),
    creditButton(book), div('foot',edition.allowDownload ? [title('下载版本'),row(exports)] : small('仅可在浏览器内阅读'))],
  [field('正文',search),panel], 'bound')
  return { book, content }
}
