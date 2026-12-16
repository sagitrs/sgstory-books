const assert = require('node:assert/strict')
const { fit, click, button } = require('./test_mobile_and_a11y.cjs')
const { claim, join } = require('./test_book_lifecycle.cjs')

const progress = page => page.evaluate(() => JSON.parse(sessionStorage.getItem(
  Object.keys(sessionStorage).find(key => key.startsWith('portal:v1:')))))
const state = page => page.evaluate(async () => {
  const { api } = await import('/transport.js')
  const room = await api('tables/' + new URLSearchParams(location.search).get('room'))
  return api('instances/' + room.instanceId + '/state')
})
const visible = page => page.locator('#portal-layer .inscription')
const live = page => page.locator('main:not([inert]) .reading').waitFor()
const signed = page => page.locator('main:not([inert]) .epilogue').waitFor()
const closed = page => page.locator('main:not([inert]) .archive').waitFor()
async function revisit(page) {
  await click(page,'菜单')
  await click(page,'重温开篇人物志')
  await button(page,'跳过序幕 ⟫').waitFor()
}
async function launch(page,book) {
  await page.goto('/?book='+book)
  await page.getByLabel('你的称呼').fill('甲')
  await click(page,'新开一桌')
  await page.locator('.cast-list').waitFor()
}
async function swipe(page,x,y) {
  await page.locator('.leaves').evaluate((node,[x,y]) => {
    for (const [type,dx,dy] of [['pointerdown',0,0],['pointerup',x,y]])
      node.dispatchEvent(new PointerEvent(type,{clientX:dx,clientY:dy,isPrimary:true}))
  },[x,y])
}

// Observe short cuts without relying on a round trip to the test runner mid-frame.
async function monitor(page) {
  await page.evaluate(() => {
    const layer = document.querySelector('#portal-layer')
    window.cuts = []
    new MutationObserver(() => {
      if (!layer.dataset.cut) return
      const animations = document.getAnimations().filter(a => a.playState === "running")
      window.cuts.push({ kind:layer.dataset.cut, fade:layer.hasAttribute('data-portal-fade'),
        moving:!!layer.querySelector('.travelling'),
        duration:Math.max(...animations.map(a => a.effect.getComputedTiming().endTime)),
        inert:document.querySelector('main').inert })
    }).observe(layer,{attributes:true,attributeFilter:['data-cut']})
  })
}
async function cut(page,kind,duration,moving=false) {
  assert.deepEqual(await page.evaluate(() => window.cuts.at(-1)),
    { kind,duration,moving,fade:duration===150,inert:true })
  assert.equal(await page.locator('#portal-layer>*').count(),0)
}

async function solo(open,mobile) {
  const page = await open(mobile), keeper = await open()
  await launch(page,'freeform-book')
  if (!mobile) {
    await click(page,'设置')
    await click(page,'减少动态')
    await click(page,'关闭')
  }
  await claim(page,'墨')
  await join(keeper,page.url(),'主持',true)
  await click(keeper,'准备')
  await monitor(page)
  await click(page,'翻到第一章')
  await button(page,'跳过序幕 ⟫').waitFor()
  assert.equal(await visible(page).count(),1)
  assert.equal(await page.locator('.folio .leaf').count(),mobile ? 1 : 2)
  await page.locator('.folio').getByText(/墨（你）/).waitFor()
  await fit(page)
  await click(page,'翻下一页 ›')
  assert.equal(await page.locator('.folio').evaluate(el => el.getAnimations().length),0)
  await page.locator('.introduction').getByText('谁会写下最后一句？').waitFor()
  assert.equal(await page.locator('.inset canvas').count(),0)
  assert.deepEqual(await progress(page),{stage:'viewing',page:'intro'})
  await click(page,'踏入故事')
  await live(page)
  await cut(page,'exit',150)
  await page.close()
  await keeper.close()
}

async function party(open) {
  const a = await open(), b = await open(true), c = await open(), d = await open(true), keeper = await open()
  await b.emulateMedia({reducedMotion:'no-preference'})
  const players = [a,b,c,d]
  const writes = []
  for (const page of players) page.on('request',r => {
    if (r.method() === 'POST' && /\/(receipts|intents)/.test(r.url())) writes.push(r.url())
  })
  await launch(a,'lockwood-manor')
  await a.locator('.cast-card').filter({hasText:'罗兰'}).click()
  await click(a,'认领角色')
  await click(a,'确认角色')
  await a.locator('.rail').getByText('印',{exact:true}).waitFor()
  await a.locator('.rail').getByText('已确认').waitFor()
  assert.equal(await a.getByText('已准备 ✓').count(),0)
  assert.ok(!(await a.locator('.rail .biography').first().textContent()).endsWith('0'))
  assert.ok(await button(a,'准备').isEnabled())
  await click(a,'准备')
  await a.locator('.rail').getByText('已准备 ✓').waitFor()
  await click(a,'撤印重选（取消准备）')
  await button(a,'确认角色').waitFor()
  await a.locator('.rail .seal').waitFor({state:'detached'})
  await button(a,'更换角色').waitFor()
  await click(a,'确认角色')
  await click(a,'准备')
  await join(b,a.url(),'乙')
  await b.locator('.cast-card').filter({hasText:'艾琳'}).click()
  await click(b,'认领角色')
  await button(b,'确认角色').waitFor()
  await click(a,'邀请 AI 守秘人')
  await a.locator('[name=accountId]').fill('编辑中')
  await click(b,'确认角色')
  await a.locator('dialog .toast').getByText('乙已确认角色').waitFor()
  assert.deepEqual(await a.evaluate(() => [document.activeElement.name,document.activeElement.value]),
    ['accountId','编辑中'])
  await click(a,'关闭')
  await click(b,'准备')
  await join(c,a.url(),'丙')
  await claim(c,'塞西莉亚')
  await join(d,a.url(),'丁')
  await claim(d,'托马斯')
  await join(keeper,a.url(),'主持',true)
  await click(keeper,'准备')
  assert.ok(!(await a.locator('.rail').textContent()).includes('主持0'))
  for (const page of players) {
    assert.deepEqual(await progress(page),{stage:'armed',page:0})
    await monitor(page)
  }
  await click(a,'翻到第一章')
  await keeper.locator('.keeper').waitFor()
  assert.equal(await keeper.locator('#portal-layer>*').count(),0)
  for (const page of players) {
    await button(page,'跳过序幕 ⟫').waitFor()
    assert.equal(await visible(page).count(),[a,c].includes(page) ? 2 : 1)
    assert.equal(await page.locator('main').evaluate(el => el.inert),true)
    await fit(page)
  }
  const opening = (await state(a)).opening
  await click(a,'跳过序幕 ⟫')
  await live(a)
  await cut(a,'exit',150)
  assert.equal(await a.evaluate(() => document.activeElement.matches('.scene h2')),true)
  await swipe(b,-80,70)
  assert.deepEqual(await progress(b),{stage:'viewing',page:0})
  await swipe(b,-80,8)
  await b.keyboard.press('ArrowRight')
  assert.equal(await b.locator('.directions strong').innerText(),'北')
  assert.deepEqual(await progress(b),{stage:'viewing',page:2})
  await b.reload()
  await click(b,'继续上次阅读')
  await visible(b).getByText(opening.cast[2].name,{exact:false}).waitFor()
  await monitor(b)
  await b.setViewportSize({width:1440,height:900})
  await visible(b).nth(1).waitFor()
  await b.setViewportSize({width:390,height:844})
  await visible(b).nth(1).waitFor({state:'detached'})
  await visible(b).getByText(opening.cast[2].name,{exact:false}).waitFor()
  for (const page of [b,c,d]) {
    if (page===d) {
      await page.keyboard.press('ArrowRight')
      await page.keyboard.press('ArrowLeft')
      assert.equal(await page.locator('.folio').evaluate(el => el.getAnimations().length),0)
    }
    for (let n=0;n<(page===d?4:2);n++) await click(page,'翻下一页 ›')
    await page.locator('.inset canvas').waitFor()
    const plate = await page.locator('.inset canvas').boundingBox()
    assert.equal(Math.round(plate.width),page===c?480:342)
    await fit(page)
    if (page===b) await page.locator('.inset canvas').click()
    else await click(page,'踏入故事')
    await live(page)
    if (page===d) await cut(page,'exit',150)
    else await cut(page,'dive',640,true)
    assert.equal(await page.locator('.leaf,.spread,.selected-pin').count(),0)
    assert.equal(await page.getByText(opening.intro.text,{exact:true}).count(),1)
    assert.equal((await state(page)).journal.length,1)
    await fit(page)
  }
  assert.deepEqual(writes,[])
  // Simulate re-entering from a tab with no local prologue record.
  await d.evaluate(() => {
    for (const key of Object.keys(sessionStorage)) if (key.startsWith('portal:v1:')) sessionStorage.removeItem(key)
  })
  await d.reload()
  await click(d,'继续上次阅读')
  await live(d)
  assert.equal((await progress(d)).stage,'done')
  await monitor(d)
  // A live update behind the overlay leaves the current leaf connected.
  await revisit(c)
  await click(c,'翻下一页 ›')
  const leaf = await visible(c).first().elementHandle()
  const scene = await c.locator('.picture canvas').elementHandle()
  await click(a,'继续')
  await c.locator('.reading[data-rev="'+(await state(a)).rev+'"]').waitFor()
  assert.ok(await leaf.evaluate(node => node.isConnected))
  assert.ok(await scene.evaluate(node => node.isConnected))
  await click(c,'跳过序幕 ⟫')
  await live(c)
  await click(a,'继续')
  for (const page of [b,c,d]) {
    await click(page,'继续')
    await page.locator('.live').getByText('002').waitFor()
    await click(page,'继续')
  }
  for (const page of players) await button(page,'提交行动').waitFor()
  await click(c,'向右转')
  await c.getByLabel('行动细节').fill('未完成的行动')
  await click(c,'日志')
  const scroll = await c.locator('.panel-scroll').evaluate(el => { el.scrollTop=12; return el.scrollTop })
  const before = await progress(c), count = writes.length
  await revisit(c)
  await click(c,'翻下一页 ›')
  await click(c,'翻下一页 ›')
  assert.equal(await c.locator('.inset canvas').count(),0)
  await click(c,'返回当前故事')
  await live(c)
  assert.equal(await c.locator('.directions strong').innerText(),'东')
  assert.equal(await c.locator('.panel-scroll').evaluate(el => el.scrollTop),scroll)
  assert.equal(await c.getByLabel('行动细节').inputValue(),'未完成的行动')
  assert.deepEqual(await progress(c),before)
  assert.equal(writes.length,count)
  console.log('PASS wax seal, teammate form, four readers, reload, swipe, skip, dive and revisit')
  return {players,keeper,opening}
}

async function finale({players,keeper,opening}) {
  const [a,b,c,d] = players
  const seats = await Promise.all(players.map(async page => (await state(page)).seat))
  const step = (seat,action) => ({id:'expedition',v:1,op:'step',
    args:{seat,action,passes:seats.filter(s => s!==seat).join(',')}})
  const act = async beats => {
    await a.getByLabel('行动细节').fill('前行')
    await click(a,'提交行动')
    await keeper.getByText('多段发布与效果').click()
    await keeper.getByLabel('段落 JSON',{exact:true}).fill(JSON.stringify(beats))
    await click(keeper,'发布正文')
    await a.locator('.live').getByText(beats[0].text,{exact:true}).waitFor()
  }
  for (const scene of ['2_servants_quarters','9_well','6_workshop'])
    await act([{type:'decision',text:scene,effects:{scene,extensions:[step(seats[0],'move')]}}])
  await act([{type:'decision',text:'取药',effects:{extensions:[step(seats[1],'collect')]}}])
  await revisit(c)
  const index = opening.cast.findIndex(card => card.name.includes('艾琳'))
  if (index>=2) await click(c,'翻下一页 ›')
  await visible(c).getByText(/艾琳/).waitFor()
  const src = opening.cast[index].portrait
  assert.equal(await c.locator('img[src="'+src+'"]').count(),1)
  await act([{type:'decision',text:'恍惚',effects:{extensions:[
    {id:'recognition',v:1,op:'drink',args:{seat:seats[1]}}
  ]}}])
  await c.locator('img[src="'+src+'"]').waitFor({state:'detached'})
  assert.equal((await state(c)).policyRev,1)
  assert.doesNotMatch(await c.locator('body').innerText(),/艾琳/)
  await button(c,'跳过序幕 ⟫').waitFor()
  if (index < 2) await click(c,'翻下一页 ›')
  await c.locator('.party').waitFor()
  assert.equal(await visible(c).count(),1)
  await click(c,'跳过序幕 ⟫')
  await live(c)
  assert.equal(await c.getByLabel('行动细节').inputValue(),'')
  await act([{type:'narration',text:'暮色'},{type:'decision',text:'归来。',ending:'归来。'}])
  await click(a,'继续')
  await signed(a)
  await cut(a,'pull',600,true)
  assert.equal(await a.getByText('归来。',{exact:true}).count(),1)
  assert.equal(await b.locator('main .epilogue').count(),0)
  for (const page of [b,c,d]) {
    await click(page,'继续')
    await signed(page)
    await cut(page,'pull',page===d?150:600,page!==d)
  }
  await b.reload()
  await monitor(b)
  await click(b,'继续上次阅读')
  await signed(b)
  assert.deepEqual(await b.evaluate(() => window.cuts),[])
  await b.getByLabel('留名',{exact:true}).fill('夜行者')
  await click(b,'留名盖章')
  await b.getByLabel('留名',{exact:true}).fill('')
  await b.getByLabel('印章').selectOption('briar')
  await b.getByLabel('留名',{exact:true}).fill('新署名')
  await b.locator('.sign-line').getByText('briar').waitFor()
  assert.match(await b.locator('.sign-line').innerText(),/新署名/)
  await b.getByText(/将与同桌分享/).waitFor()
  // Fail once before transport, preserving the real server and all inputs.
  await b.evaluate(() => {
    const request = window.fetch
    window.fetch = (...args) => {
      if (!String(args[0]).endsWith('/epilogue/close')) return request(...args)
      window.fetch = request
      return Promise.reject(new Error('暂时离线'))
    }
  })
  await click(b,'合上书本')
  await b.locator('#message').getByText('暂时离线').waitFor()
  assert.deepEqual(await b.evaluate(() => window.cuts),[])
  assert.equal(await b.getByLabel('留名',{exact:true}).inputValue(),'新署名')
  assert.equal(await b.getByLabel('印章').inputValue(),'briar')
  for (const page of [b,a,keeper,d,c]) {
    await click(page,'合上书本')
    await closed(page)
    if (page!==keeper) await cut(page,'close',page===d?150:380)
    if (page!==c) await page.getByText('等待装订',{exact:true}).waitFor()
    await fit(page)
  }
  await button(b,'翻阅本局').waitFor()
  a.once('dialog',dialog => dialog.accept())
  await click(a,'再开一局')
  await button(a,'翻开').waitFor()
  await click(b,'翻阅本局')
  await b.getByText('新署名').waitFor()
  await b.locator('.seal').waitFor()
  console.log('PASS live policy narrowing, lagging pull-back, signature preview and durable volume')
}

module.exports = async open => {
  await solo(open,false)
  await solo(open,true)
  await finale(await party(open))
}
