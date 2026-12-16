const assert = require('node:assert/strict')
const button = (page,name) => page.getByRole('button',{name,exact:true})
const click = (page,name) => button(page,name).click()
async function fit(page) {
  await page.evaluate(() => document.fonts.ready)
  const issues = await page.evaluate(() => {
    const bad = []
    if (document.documentElement.scrollWidth > innerWidth) bad.push('horizontal overflow')
    for (const node of document.querySelectorAll('button, input, select, textarea, summary, a')) {
      const r = node.getBoundingClientRect()
      if (r.width && (r.width < 43.9 || r.height < 43.9)) bad.push([node.innerText,r.width,r.height])
    }
    return bad
  })
  assert.deepEqual(issues,[])
}

async function preset(open) {
  const page = await open(true)
  await page.goto('/')
  await page.locator('.join').waitFor()
  assert.equal(await page.locator('.cover,.tables').count(),0)
  await fit(page)
  await page.goto('/?room=T01&book=freeform-book')
  await button(page,'翻开').waitFor()
  assert.equal(await page.locator('.cover').count(),1)
  assert.doesNotMatch(await page.locator('body').innerText(), /T02|空白页|窥镜|艾琳|虚空灵液/)
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector('main>div'),'::after').animationName),'none')
  await fit(page)
  await button(page,'翻开').focus()
  await page.keyboard.press('Enter')
  await click(page,'创作署名与许可')
  await page.keyboard.press('Escape')
  assert.equal(await page.evaluate(() => document.activeElement.innerText),'创作署名与许可')
  await click(page,'设置')
  for(const label of ['高对比','大字','减少动态']) await click(page,label)
  await click(page,'关闭')
  await fit(page)
  await page.getByLabel('你的称呼').fill('新读者')
  await click(page,'入席并翻到出场角色 ›')
  await button(page,'担任守秘人').waitFor()
  await fit(page)
  page.once('dialog',d=>d.accept())
  await click(page,'担任守秘人')
  await button(page,'准备').waitFor()
  console.log('PASS preset-only invite, mobile keyboard, motion and accessibility')
}
module.exports = { fit, click, button, preset }
