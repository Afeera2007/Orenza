/* Run against a disposable Orenza instance. A fictional learner is registered through the UI. */
const assert = require('node:assert/strict')
const { mkdirSync } = require('node:fs')
const { join } = require('node:path')
const { chromium } = require(process.env.ORENZA_PLAYWRIGHT_MODULE || 'playwright')

const site = process.env.ORENZA_TEST_SITE || 'http://127.0.0.1:5173'
const testApi = process.env.ORENZA_TEST_API
const shots = process.env.ORENZA_SCREENSHOTS

async function run() {
  const { hubs } = await import('../src/lib/navigation.js')
  const browser = await chromium.launch({ channel: process.env.ORENZA_TEST_BROWSER || undefined })
  if (shots) mkdirSync(shots, { recursive: true })
  try {
    for (const width of [1366, 390, 320]) {
      const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: 'reduce' })
      if (testApi) await context.route('**/api/**', async route => {
        const { pathname, search } = new URL(route.request().url())
        const response = await route.fetch({ url: testApi + pathname + search })
        await route.fulfill({ response })
      })
      const page = await context.newPage()
      page.setDefaultTimeout(12000)
      const errors = []
      page.on('pageerror', error => errors.push(error.message))
      const button = name => page.getByRole('button', { name, exact: true })
      const heading = name => page.getByRole('heading', { name, level: 1, exact: true })
      const welcomeHeading = heading(/Learn Smarter\.\s*Stay Consistent\.\s*Achieve More\./)
      const studyIntro = page.getByRole('heading', { name: /Open a subject\.\s*Try a question\./ })
      const checkStudyIntro = async (panel, visible, hasRobot = false) => {
        const robot = page.locator('.entry-study-intro img')
        assert.equal(await studyIntro.isVisible(), visible)
        assert.equal(await robot.count(), hasRobot ? 1 : 0)
        assert.equal(await robot.isVisible(), visible && hasRobot)
        if (!visible) return
        if (hasRobot) await robot.evaluate(image => image.decode())
        const [introBox, panelBox] = await Promise.all([studyIntro.boundingBox(), panel.boundingBox()])
        assert.ok(introBox && panelBox && introBox.x + introBox.width <= panelBox.x)
      }
      const check = async label =>
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), label + ' overflows at ' + width)
      const checkAuthFit = async label => {
        await page.setViewportSize({ width, height: width >= 960 ? 634 : 568 })
        await page.evaluate(async () => {
          await document.fonts.ready
          await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
        })
        assert.ok(await page.locator('.auth').evaluate(node => {
          const card = node.getBoundingClientRect()
          return document.documentElement.scrollHeight <= innerHeight && card.top >= 0 && card.bottom <= innerHeight &&
            Math.abs(card.left + card.width / 2 - innerWidth / 2) <= 1
        }), label + ' card must fit and be centered at ' + width)
        await page.setViewportSize({ width, height: 900 })
      }
      const screenshot = async name => {
        if (shots && width !== 320) {
          await page.evaluate(() => document.fonts.ready)
          await page.screenshot({ path: join(shots, name + '-' + width + '.jpg'), quality: 85, animations: 'disabled' })
        }
      }
      const nav = async name => {
        const hub = hubs.find(([, , items]) => items.some(([label]) => label === name))
        const links = page.getByRole('navigation', { name: 'Main navigation' })
        await links.getByRole('button', { name: hub[0], exact: true }).click()
        if (hub[2].length > 1) await links.getByRole('button', { name, exact: true }).click()
        if (name !== 'Dashboard') await heading(name).waitFor()
        await check(name)
      }

      await page.goto(site)
      await welcomeHeading.waitFor()
      await check('Welcome')
      await checkStudyIntro(page.locator('.welcome-content'), width === 1366, true)
      assert.equal(await page.getByRole('combobox', { name: 'Subject', exact: true }).count(), 0)
      if (width < 500) assert.equal(await page.evaluate(() => document.documentElement.scrollHeight), 900)
      await screenshot('welcome')
      const features = page.getByRole('list', { name: 'Orenza features' })
      assert.deepEqual(await features.getByRole('heading').allTextContents(), ['AI Tutor', 'My Learning', 'Track Progress', 'Group Studies'])
      const welcomeLayout = () => page.locator('.welcome-content .wordmark').evaluate(async logo => {
        await Promise.all([logo.decode(), document.fonts.ready])
        return {
          logoIntrinsicSize: [logo.naturalWidth, logo.naturalHeight],
          logoHeight: logo.getBoundingClientRect().height,
          actionsBottom: document.querySelector('.welcome-actions').getBoundingClientRect().bottom,
          pageHeight: document.documentElement.scrollHeight,
        }
      })
      const initialWelcomeLayout = await welcomeLayout()
      await button('I already have an account').click()
      await heading('Welcome back!').waitFor()
      await page.locator('.entry-brand img').evaluateAll(images => Promise.all(images.map(image => image.decode())))
      await button(/Back to welcome page/).click()
      await welcomeHeading.waitFor()
      assert.deepEqual(await welcomeLayout(), initialWelcomeLayout, 'Welcome layout changed after returning from sign in')
      await button('Get Started').click()
      await heading('Create your account').waitFor()
      await check('Create account')
      assert.equal(await studyIntro.count(), 0)
      await screenshot('signup')
      await checkAuthFit('Create account')
      await page.getByLabel('Full name').fill('Orenza Demo Learner')
      const email = 'workspace-' + width + '-' + Date.now() + '@example.invalid'
      await page.getByLabel('Email address').fill(email)
      await page.getByLabel('Password', { exact: true }).fill('Demo-Learner-456!')
      await button(/Create account/).click()
      await heading('Your study workspace.').waitFor()
      await check('Dashboard')
      await screenshot('dashboard')

      const navBar = page.getByRole('navigation', { name: 'Main navigation' })
      const search = page.getByLabel('Search courses and pages')
      for (const name of ['AI Exam Simulator', 'AI Magic Notes', 'Resources', 'Presentations', 'Learning Quest', 'Achievements']) {
        assert.equal(await navBar.locator('button').filter({ hasText: name }).count(), 0)
        await search.fill(name)
        await page.getByText('No matching courses or pages.').waitFor()
      }
      await search.fill('')
      const learn = navBar.getByRole('button', { name:'Learn', exact:true })
      await learn.click()
      await page.keyboard.press('Escape')
      assert.equal(await learn.getAttribute('aria-expanded'), 'false')
      await page.keyboard.press('Control+k')
      assert.equal(await search.evaluate(node => node === document.activeElement), true)
      await search.fill('AI Tutor')
      await page.keyboard.press('Enter')
      await heading('AI Tutor').waitFor()
      await screenshot('tutor')
      await page.getByLabel('Explanation style').selectOption('simple')
      await page.getByLabel('Your study question').fill('Show how binary search halves its range.')
      await button(/Ask Tutor/).click()
      await page.getByText(/Groq configuration required/).waitFor()
      await button('Saved replies').click()
      await page.getByText(/Saved replies appear here/).waitFor()

      if (width === 1366) {
        await nav('My Learning')
        await page.getByRole('heading', { name: 'Courses', exact: true }).waitFor()
        const learning = page.locator('.learning-page')
        assert.equal(await learning.getByRole('heading', { name: 'Course Quiz Results', exact: true }).count(), 0)
        assert.equal(await learning.getByRole('heading', { name: 'Quiz', exact: true }).count(), 0)
        const pythonCard = learning.getByRole('article').filter({ hasText: 'Python Programming' })
        await pythonCard.getByRole('button', { name: 'Enroll', exact: true }).click()
        await pythonCard.getByRole('button', { name: 'Enrolled', exact: true }).waitFor()
        await button('Open Python Programming course').click()
        const courseDialog = page.getByRole('dialog')
        await courseDialog.getByRole('heading', { name: 'Python Programming', exact: true }).waitFor()
        await courseDialog.getByText('Phase 1').first().waitFor()
        await courseDialog.getByText('Days 26–30 · Practical').waitFor()
        await courseDialog.getByText('0 of 47 topics complete').waitFor()
        await button('Start learning').click()
        await courseDialog.getByRole('heading', { name: 'What is Python?' }).waitFor()
        await courseDialog.getByText('Topic 1 of 47').waitFor()
        await courseDialog.getByRole('heading', { name: 'Worked example' }).waitFor()
        await courseDialog.getByText('Show solution').click()
        await courseDialog.getByText(/followed by 5/).waitFor()
        await button('Bookmark topic').click()
        await button('Bookmarked').waitFor()
        await button('Complete & next topic →').click()
        await courseDialog.getByRole('heading', { name: 'History and features of Python' }).waitFor()
        await courseDialog.getByText('Topic 2 of 47').waitFor()
        await button('← Syllabus').click()
        await courseDialog.getByText('1 of 47 topics complete').waitFor()
        await button('Continue: History and features of Python').waitFor()
        await courseDialog.getByRole('button', { name: 'What is Python? Completed' }).click()
        await courseDialog.locator('button:enabled').filter({ hasText: '← Syllabus' }).waitFor()
        await page.keyboard.press('Escape')
        await page.getByRole('heading', { name: 'Bookmarked topics' }).waitFor()
        await page.getByRole('button', { name: /What is Python\?.*Python Programming/ }).click()
        await courseDialog.getByRole('heading', { name: 'What is Python?' }).waitFor()
        await button('Bookmarked').waitFor()
        await page.keyboard.press('Escape')
        await nav('Dashboard')
        await button('Continue learning').click()
        await courseDialog.getByRole('heading', { name: 'What is Python?' }).waitFor()
        await button('Practise this topic').click()
        await heading('Quiz').waitFor()
        assert.equal(await page.getByLabel('Chapter or selected topics').inputValue(), 'What is Python?')
        assert.equal(await page.getByLabel('Question source').inputValue(), 'ai')
        // The course question bank still serves the earlier lesson library.
        await page.getByLabel('Question source').selectOption('catalog')
        await page.getByLabel('Chapter or selected topics').fill('Values and variables')
        await page.getByLabel('Questions').fill('1')
        await button('Generate quiz').click()
        await page.getByText(/What is the result of 5 - 2/).waitFor()
        await page.getByRole('radio', { name: '3', exact: true }).check()
        await button('Submit quiz').click()
        await page.getByText('1 of 1 correct.', { exact: true }).waitFor()
        await nav('Progress & Analytics')
        const accuracy = page.getByRole('progressbar', { name: 'Python Programming quiz accuracy' })
        await accuracy.waitFor()
        assert.equal(await accuracy.getAttribute('aria-valuenow'), '100')
        const modulesCompleted = page.getByRole('heading', { name: 'Topics completed' }).locator('..').locator('strong')
        assert.equal(await modulesCompleted.innerText(), '1')

        await nav('Study Planner')
        await button('+ Add Task').click()
        await page.getByLabel('Task name').fill('Python revision')
        await page.getByLabel('Priority').selectOption('High')
        await button('Save task').click()
        await page.getByText('Python revision', { exact:true }).waitFor()
        await button('Edit Python revision').click()
        await page.getByLabel('Task name').fill('Python exercises')
        await button('Save task').click()
        await page.getByText('Python exercises', { exact:true }).waitFor()
        await page.getByLabel('Mark Python exercises complete').click()
        await page.getByLabel('Mark Python exercises incomplete').waitFor()

        await nav('Group Studies')
        await page.getByRole('button', { name: /Create New Group/ }).click()
        await page.getByLabel('Group name').fill('Fictional Study Group')
        await page.getByLabel('Subject', { exact:true }).fill('Python')
        await button('Create Group').click()
        await page.getByRole('button', { name: /Fictional Study Group/ }).click()
        await page.getByLabel('Link title').fill('Example handout')
        await page.getByLabel('HTTPS link').fill('https://example.invalid/handout')
        await button('Share link').click()
        await page.getByRole('link', { name: 'Example handout' }).waitFor()
        await button('Close dialog').click()

      }

      for (const [hub, , items] of hubs) {
        if (hub === 'Home') continue
        for (const [pageName] of items) await nav(pageName)
      }
      if (width < 500) {
        await nav('My Learning')
        await button('Open Web Programming course').click()
        const courseDialog = page.getByRole('dialog')
        await courseDialog.getByRole('heading', { name: 'Web Programming', exact: true }).waitFor()
        await button('HTML and page structure').click()
        await courseDialog.getByRole('heading', { name: 'Worked example' }).waitFor()
        await check('Course module')
        await page.keyboard.press('Escape')
      }
      await nav('Omni Mode')
      await page.getByLabel('Learning topic').fill('Binary search')
      await screenshot('omni')
      await button('Generate study brief').click()
      await page.getByRole('alert').filter({ hasText: 'Groq configuration required' }).waitFor()

      await page.getByRole('button', { name: 'Open account settings' }).click()
      await heading('Settings').waitFor()
      await page.getByRole('button', { name: /log out/i }).click()
      await welcomeHeading.waitFor()
      await button('I already have an account').click()
      await heading('Welcome back!').waitFor()
      await check('Sign in')
      await checkStudyIntro(page.locator('.auth'), false)
      await screenshot('login')
      await checkAuthFit('Sign in')
      await button('Forgot password?').click()
      await heading('Forgot password?').waitFor()
      await check('Forgot password')
      await checkStudyIntro(page.locator('.auth'), false)
      await screenshot('forgot')
      await page.getByLabel('Email address').waitFor()
      assert.equal(await page.getByLabel('Password', { exact: true }).count(), 0)
      await button('Send reset link').waitFor()
      await button('Back to sign in').click()
      await heading('Welcome back!').waitFor()
      await page.getByLabel('Email address').fill(email)
      await page.getByLabel('Password', { exact:true }).fill('Demo-Learner-456!')
      await page.locator('.auth form').getByRole('button', { name:/Sign in/ }).click()
      await heading('Your study workspace.').waitFor()
      assert.deepEqual(errors, [])
      await context.close()
      console.log('Workspace checks passed at ' + width + ' px')
    }
  } finally {
    await browser.close()
  }
}

run().catch(error => { console.error(error); process.exitCode = 1 })
