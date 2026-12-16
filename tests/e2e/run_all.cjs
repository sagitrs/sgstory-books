const assert = require('node:assert/strict')
const { spawn, execFileSync } = require('node:child_process')
const { once } = require('node:events')
const fs = require('node:fs')
const net = require('node:net')
const path = require('node:path')
const { setTimeout: delay } = require('node:timers/promises')
const { chromium } = require('playwright-core')

const root = path.resolve(__dirname, '../..')
const temp = fs.mkdtempSync(path.join(root, '.e2e-'))
process.env.TMPDIR = temp
const errors = []
let browser

async function serve(preset, test) {
  const listener = net.createServer().listen(0,'127.0.0.1')
  await once(listener,'listening')
  const port = listener.address().port
  await new Promise(resolve => listener.close(resolve))
  const baseURL = 'http://127.0.0.1:' + port
  const data = path.join(temp, preset ? 'preset' : 'open')
  const env = { ...process.env, PYTHONPATH:'src', STORYBOOKS_PORT:String(port),
    STORYBOOKS_HOST:'127.0.0.1', STORYBOOKS_DATA_DIR:data, STORYBOOKS_DB:data+'/test.sqlite',
    STORYBOOKS_BOOK_DIRS:'books:tests/fixtures', STORYBOOKS_EXTRA_BOOK_DIRS:'',
    STORYBOOKS_WEB_DIR:'web', STORYBOOKS_PRESET_ONLY:preset ? '1' : '0' }
  const args = ['-B','-m','storybooks']
  if (preset) {
    const config = path.join(temp,'presets.json')
    fs.writeFileSync(config,JSON.stringify(['T01','T02'].map(code =>
      ({ code, title:'晚读 '+code, bookId:'lockwood-manor' }))))
    execFileSync('python3',[...args,'bootstrap-presets',config],{ env,cwd:root })
  }
  const server = spawn('python3',[...args,'serve'],{ env,cwd:root,stdio:'inherit' })
  const pages = []
  async function open(mobile = false) {
    const page = await browser.newPage({ baseURL, viewport:mobile ? {width:390,height:844} : {width:1440,height:900},
      isMobile:mobile,hasTouch:mobile,reducedMotion:mobile?'reduce':'no-preference' })
    pages.push(page)
    page.setDefaultTimeout(6500)
    page.on('pageerror', e => errors.push(String(e)))
    page.on('console', e => { if(e.type() === 'error') errors.push(e.text()) })
    page.on('requestfailed', r => {
      if (!r.url().endsWith('/events') && r.failure().errorText !== 'net::ERR_ABORTED')
        errors.push(r.failure().errorText + ' ' + new URL(r.url()).pathname)
    })
    page.on('response', r => {
      if (r.status() >= 400) errors.push(r.status()+' '+new URL(r.url()).pathname)
      if (r.url().endsWith('/events') && !r.request().headers().authorization) errors.push('Missing SSE authorization')
    })
    return page
  }
  try {
    for (let n=0; n<120; n++) {
      if (server.exitCode != null) throw Error('Server exited')
      if ((await fetch(baseURL+'/api/health').catch(() => null))?.ok) break
      await delay(100)
    }
    await test(open)
    assert.deepEqual(errors,[])
  } catch(e) {
    for (const page of pages) if (!page.isClosed())
      console.error(page.url(), (await page.locator('body').innerText()).slice(-700))
    console.error(errors)
    throw e
  } finally {
    await Promise.all(pages.map(page => page.close()))
    if (server.exitCode == null) { server.kill(); await once(server,'exit') }
  }
}
async function run() {
  browser = await chromium.launch({ executablePath:process.env.CHROMIUM,headless:true,
    args:['--no-proxy-server','--no-sandbox','--disable-dev-shm-usage','--disable-gpu'] })
  const lifecycle = require('./test_book_lifecycle.cjs')
  const mobile = require('./test_mobile_and_a11y.cjs')
  await serve(false, async open => {
    const game = await lifecycle.start(open)
    await require('./test_reading_and_slots.cjs')(game)
    await lifecycle.finish(game)
    await lifecycle.freeform(open)
    await require('./test_portal_transitions.cjs')(open)
  })
  await serve(true, mobile.preset)
  console.log('PASS Chromium desktop + mobile · no console, page or HTTP errors')
}
run().catch(e => { console.error(e); process.exitCode = 1 }).finally(async () => {
  await browser?.close()
  fs.rmSync(temp,{recursive:true,force:true})
})
