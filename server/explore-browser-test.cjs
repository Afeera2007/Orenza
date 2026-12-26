/* Run against a disposable Orenza instance. Creates two test accounts. */
const assert = require('node:assert/strict')
const { chromium } = require(process.env.ORENZA_PLAYWRIGHT_MODULE || 'playwright')
const site = process.env.ORENZA_TEST_SITE || 'http://127.0.0.1:5173'
const testApi = process.env.ORENZA_TEST_API

async function setup(browser, name, width) {
  const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: 'reduce' })
  const response = await context.request.post((testApi || site) + '/api/auth/register', {
    data: { name, email: `${name}-${Date.now()}@example.invalid`, password: 'Explore-demo-test-123!' },
  })
  assert.equal(response.status(), 200, await response.text())
  if (testApi) await context.route('**/api/**', async route => {
    const response = await route.fetch({ url: testApi + new URL(route.request().url()).pathname + new URL(route.request().url()).search })
    await route.fulfill({ response })
  })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  page.setDefaultTimeout(12000)
  await page.goto(site)
  await page.getByRole('heading', { name: 'Explore Orenza AI' }).waitFor()
  const button = name => page.getByRole('button', { name, exact: true })
  const nav = async name => {
    const { hubs } = await import('../src/lib/navigation.js')
    const hub = hubs.find(([, , pages]) => pages.some(([feature]) => feature === name))
    const navigation = page.getByRole('navigation', { name: 'Main navigation' })
    if (hub[2].length > 1) await navigation.getByRole('button', { name: hub[0], exact: true }).click()
    await navigation.getByRole('button', { name: hub[2].length > 1 ? name : hub[0], exact: true }).click()
    if (name !== 'Dashboard') await page.getByRole('heading', { name, exact: true, level: 1 }).waitFor()
  }
  return { page, context, errors, button, nav }
}

async function run() {
  const options = { headless: true }
  if (process.env.ORENZA_TEST_BROWSER) options.channel = process.env.ORENZA_TEST_BROWSER
  const browser = await chromium.launch(options)
  try {
    const a = await setup(browser, 'ExploreAlex', 1366)
    const b = await setup(browser, 'ExploreSam', 390)
    assert.equal(await a.page.getByRole('button', { name: /AI Concept Visualizer/ }).count(), 0)
    await a.nav('Omni Mode')
    await a.page.getByLabel('Learning topic').fill('Binary search')
    await a.page.getByLabel('Subject').selectOption('python')
    await a.page.getByRole('button', { name: /Visualize Build and save a diagram for this topic/ }).click()
    await a.page.getByLabel('Diagram type').selectOption('Algorithm')
    await a.page.getByLabel('Algorithm', { exact: true }).selectOption('Binary search')
    await a.button('Build visualization').waitFor()
    await a.button('Build visualization').click()
    await a.page.getByText('Step 1 of', { exact: false }).waitFor()
    await a.button('Next step').click()
    await a.page.getByText('Step 2 of', { exact: false }).waitFor()
    await a.button('Save visualization to journey').click()
    await a.button('Saved to this journey').waitFor()
    console.log('Omni algorithm simulation and save passed')

    await a.nav('Quiz')
    await a.page.getByLabel('Subject', { exact: true }).selectOption('python')
    await a.button('Generate quiz').click()
    await a.page.getByRole('radio').first().check()
    await Promise.all([
      a.page.waitForResponse(response => /\/quizzes\/[^/]+\/save$/.test(response.url()) && response.ok()),
      a.button('Save progress').click(),
    ])
    assert.equal(await a.page.getByLabel('Time remaining').count(), 0)
    await a.page.reload()
    await a.page.getByRole('radio').first().waitFor()
    assert.equal(await a.page.getByRole('radio').first().isChecked(), true)
    await a.button('Submit quiz').click()
    await a.page.getByText(/of 3 correct/).waitFor()
    console.log('Quiz generation, answer recovery, and submission passed')

    for (const feature of ['Omni Mode', 'Quiz']) {
      await b.nav(feature)
      assert.ok(await b.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), feature + ' overflowed at 390px')
    }
    await a.nav('Knowledge Arena')
    await b.nav('Knowledge Arena')
    await a.page.getByLabel('Arena mode').selectOption('1v1 challenge')
    await a.page.getByLabel('Subject').selectOption('python')
    await a.page.getByLabel('Difficulty').selectOption('Easy')
    await a.page.getByLabel('Number of questions').fill('1')
    await a.page.getByLabel('Seconds per round').fill('8')
    await a.button('Create arena').click()
    const invite = await a.page.getByText('Private room code', { exact: false }).locator('strong').innerText()
    await b.page.getByLabel('Room code').fill(invite)
    await b.button('Join room').click()
    await b.button('Toggle ready').click()
    await a.page.getByText('Player 2 · Ready').waitFor()
    await a.button('Start match').click()
    const prompt = 'Which Python value is a boolean?'
    await Promise.all([a.page.getByRole('heading', { name: prompt }).waitFor(), b.page.getByRole('heading', { name: prompt }).waitFor()])
    await a.button('True').click()
    await b.button('42').click()
    await b.page.reload()
    await b.page.getByText('Answer locked in.').waitFor()
    for (const player of [a, b]) {
      await player.page.getByRole('heading', { name: 'Final scores' }).waitFor()
      await player.page.getByText(/Player 1.*100 points/).waitFor()
      await player.page.getByText(/Player 2.*0 points/).waitFor()
      assert.ok(await player.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      assert.deepEqual(player.errors, [])
    }
    console.log('Two real accounts synchronized, reconnected, and received the same saved scores')
  } finally {
    await browser.close()
  }
}

run().catch(error => { console.error(error); process.exitCode = 1 })
