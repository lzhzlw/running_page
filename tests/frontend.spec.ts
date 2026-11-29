import { test, expect } from '@playwright/test';

test('dashboard preserves activities and navigates at the Pages subpath', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'warning' || message.type() === 'error')
      console.log('Browser:', message.text());
  });
  const dataResponse = page.waitForResponse((response) =>
    /activities-.*\.json/.test(response.url())
  );
  await page.goto('/running_page/');
  const response = await dataResponse;
  expect(response.ok()).toBeTruthy();
  const activities = await response.json();
  expect(activities.length).toBeGreaterThan(0);
  await expect(
    page.getByRole('button', { name: 'Tracks', exact: true })
  ).toBeVisible();
  await page.getByRole('button', { name: 'Tracks', exact: true }).click();
  await expect(page).toHaveURL(/\/running_page\/tracks$/);
  await page.getByRole('button', { name: 'Summary', exact: true }).click();
  await expect(page).toHaveURL(/\/running_page\/summary$/);
  await page.getByRole('button', { name: 'Home', exact: true }).click();
  await expect(page).toHaveURL(/\/running_page\/$/);
  await page
    .getByRole('button', { name: 'Fit routes', exact: true })
    .scrollIntoViewIfNeeded();
  await expect(
    page.getByText(/^(Basemap · CARTO|Alternative basemap · OpenFreeMap)$/)
  ).toBeVisible({ timeout: 45000 });
  await page.screenshot({ path: 'test-results/desktop.png', fullPage: true });
  expect(errors).toEqual([]);
});

test('mobile dashboard has no horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/running_page/');
  await expect(
    page.getByRole('button', { name: 'Tracks', exact: true })
  ).toBeVisible();
  const width = await page.evaluate(() => ({
    page: document.documentElement.scrollWidth,
    viewport: innerWidth,
  }));
  expect(width.page).toBeLessThanOrEqual(width.viewport);
  await page.screenshot({ path: 'test-results/mobile.png', fullPage: true });
});
