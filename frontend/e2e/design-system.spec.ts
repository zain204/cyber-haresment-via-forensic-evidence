import { expect, test } from '@playwright/test'

function relativeLuminance(hex: string) {
  const value = hex.replace('#', '')
  const rgb = value.length === 3 ? [...value].map(channel => channel.repeat(2)).join('') : value
  const channels = [0, 2, 4].map(offset => {
    const channel = parseInt(rgb.slice(offset, offset + 2), 16) / 255
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  })
  return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722
}

test('selects a theme with the keyboard and restores it after reload', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' })
  await page.goto('/')
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')

  const lightToggle = page.getByRole('button', { name: /Light mode active/ })
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Privacy' }).press('Tab')
  await expect(lightToggle).toBeFocused()
  await expect(lightToggle).toHaveCSS('outline-style', 'solid')
  await page.keyboard.press('Enter')
  await expect(page.getByRole('button', { name: /Dark mode active/ })).toBeFocused()

  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  expect(await page.evaluate(() => Object.keys(localStorage))).toEqual(['chfs-theme'])
})

test('disables entrance animation and theme transitions for reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')

  const intro = page.locator('.intro__copy')
  await expect(intro).toHaveCSS('animation-name', 'none')
  await expect(intro).toHaveCSS('opacity', '1')
  await expect(page.getByRole('button', { name: /Switch to/ })).toHaveCSS('transition-duration', '0s')
  await expect(page.locator('html')).toHaveCSS('scroll-behavior', 'auto')

  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await expect(intro).toHaveCSS('animation-name', 'enter')
  await expect(page.locator('html')).toHaveCSS('scroll-behavior', 'smooth')
})

for (const colorScheme of ['light', 'dark'] as const) {
  test(`${colorScheme} theme renders its artwork and reflows without overflow`, async ({ page }) => {
    const errors: string[] = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => {
      if (message.type() === 'error') errors.push(message.text())
    })

    await page.emulateMedia({ colorScheme })
    await page.goto('/')
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Cyber-Harassment Forensic System')

    const tokens = await page.locator('html').evaluate(element => {
      const styles = getComputedStyle(element)
      return Object.fromEntries(
        ['foreground', 'muted', 'headline-accent', 'canvas', 'surface', 'primary', 'on-primary', 'focus', 'danger', 'warning', 'success']
          .map(token => [token, styles.getPropertyValue(`--${token}`).trim()]),
      )
    })
    const contrast = (foreground: string, background: string) => {
      const foregroundLuminance = relativeLuminance(tokens[foreground])
      const backgroundLuminance = relativeLuminance(tokens[background])
      return (Math.max(foregroundLuminance, backgroundLuminance) + 0.05)
        / (Math.min(foregroundLuminance, backgroundLuminance) + 0.05)
    }
    expect(contrast('foreground', 'canvas')).toBeGreaterThanOrEqual(4.5)
    expect(contrast('muted', 'canvas')).toBeGreaterThanOrEqual(4.5)
    expect(contrast('headline-accent', 'canvas')).toBeGreaterThanOrEqual(4.5)
    expect(contrast('on-primary', 'primary')).toBeGreaterThanOrEqual(4.5)
    expect(contrast('focus', 'canvas')).toBeGreaterThanOrEqual(3)
    for (const tone of ['danger', 'warning', 'success']) expect(contrast(tone, 'surface')).toBeGreaterThanOrEqual(4.5)

    const artwork = page.locator('.intro__visual img')
    await expect.poll(() => artwork.evaluate(image => (image as HTMLImageElement).naturalWidth)).toBe(900)

    for (const width of [320, 375, 390, 768, 1024, 1280, 1440, 1920]) {
      await page.setViewportSize({ width, height: 900 })
      const overflows = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
      expect(overflows, `Horizontal overflow at ${width}px`).toBe(false)
    }

    expect(errors).toEqual([])
  })
}
