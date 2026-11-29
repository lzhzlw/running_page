import { test, expect } from '@playwright/test';
import { routeForActivity } from '../src/core/routeFallback';
import { locationSummary } from '../src/core/location';
import type { Activity } from '../src/core/types';

const base = {
  distance: 5000,
  moving_time: '0:30:00',
  average_speed: 5,
  average_heartrate: 120,
  start_date: '2026-01-01 08:00:00',
  start_date_local: '2026-01-01 08:00:00',
  location_country: '',
  streak: 1,
};
const fixtures = [
  {
    ...base,
    run_id: 1,
    name: 'Fixture indoor run',
    type: 'Run',
    subtype: 'treadmill_running',
    summary_polyline: null,
    gps_status: 'not_recorded',
  },
  {
    ...base,
    run_id: 2,
    name: 'Fixture ride',
    type: 'Ride',
    elevation_gain: 100,
    summary_polyline: '_p~iF~ps|U_ulLnnqC_mqNvxq`@',
    location_details: {
      country: 'United States',
      country_code: 'US',
      region: 'Michigan',
    },
  },
  {
    ...base,
    run_id: 3,
    name: 'Fixture hike',
    type: 'Hike',
    summary_polyline: '_p~iF~ps|U_ulLnnqC_mqNvxq`@',
    location_details: {
      country: 'China',
      country_code: 'CN',
      region: '北京市',
    },
  },
  {
    ...base,
    run_id: 4,
    name: 'Excluded strength',
    type: 'Strength',
    summary_polyline: null,
  },
  {
    ...base,
    run_id: 5,
    name: 'Fixture Track Me',
    type: 'TrackMe',
    subtype: 'other',
    distance: 12000,
    elevation_gain: 45,
    summary_polyline: '_p~iF~ps|U_ulLnnqC_mqNvxq`@',
  },
] as Activity[];

test('missing GPS never borrows another activity route and unknown locations stay unknown', () => {
  expect(routeForActivity(fixtures[0], fixtures)).toBeNull();
  expect(locationSummary(fixtures)).toEqual({
    countries: 2,
    regions: 2,
    unknown: 3,
  });
});

test('only requested sports are visible and cycling units remain distinct', async ({
  page,
}) => {
  await page.route('**/activities-*.json', (route) =>
    route.fulfill({ json: fixtures })
  );
  await page.goto('/running_page/');
  const filter = page.getByRole('combobox', {
    name: 'Activity type',
    exact: true,
  });
  await expect(filter).toBeVisible();
  await expect(page.getByRole('region', { name: 'Footprint map' })).toHaveCount(
    0
  );
  await expect(page.getByLabel('Activity locations')).toHaveCount(0);
  await expect(page.getByText('Latest Activity', { exact: true })).toHaveCount(
    0
  );
  await expect(filter.locator('option[value="Strength"]')).toHaveCount(0);
  await expect(
    page.getByText('Excluded strength', { exact: true })
  ).toHaveCount(0);
  await filter.selectOption('Ride');
  const log = page.getByRole('region', { name: 'Activity Log' });
  await expect(log.getByText('Fixture ride', { exact: true })).toBeVisible();
  await expect(
    log.getByText('Fixture indoor run', { exact: true })
  ).toHaveCount(0);
  await expect(log.getByText('18.0 km/h', { exact: true })).toBeVisible();
  const profile = page.getByRole('region', {
    name: 'Activity overview',
    exact: true,
  });
  await expect(
    profile.getByText('Recorded ascent', { exact: true })
  ).toBeVisible();
  await expect(profile.getByText('100 m', { exact: true })).toBeVisible();
  await expect(
    profile.getByText('Longest activity', { exact: true })
  ).toBeVisible();
  await filter.selectOption('Hike');
  await expect(log.getByText('Fixture hike', { exact: true })).toBeVisible();
  await expect(profile.getByText('—', { exact: true })).toBeVisible();
  await filter.selectOption('TrackMe');
  await expect(
    log.getByText('Fixture Track Me', { exact: true })
  ).toBeVisible();
  await expect(profile.getByText('45 m', { exact: true })).toBeVisible();
  await expect(profile.getByText('12.0 km', { exact: true })).toBeVisible();
  await filter.selectOption('Run');
  await expect(
    log.getByText('Treadmill activity without GPS', { exact: true })
  ).toBeVisible();
});

test('Tracks preserves separate activities on the same route without multipliers', async ({
  page,
}) => {
  const ride = fixtures[1];
  await page.route('**/activities-*.json', (route) =>
    route.fulfill({
      json: [
        ride,
        {
          ...ride,
          run_id: 5,
          name: 'Second ride',
          distance: 10000,
          start_date_local: '2026-01-02 08:00:00',
        },
      ],
    })
  );
  await page.goto('/running_page/');
  await page.getByRole('button', { name: 'Tracks', exact: true }).click();
  await expect(page.locator('button.track-thumb')).toHaveCount(2);
  await expect(page.getByText(/^×\d+$/)).toHaveCount(0);
  await expect(page.locator('button.track-thumb').first()).toHaveAttribute(
    'aria-label',
    /Second ride/
  );
  await expect(
    page.getByRole('button', { name: 'Date', exact: true })
  ).toHaveCount(0);
  await expect(
    page.getByLabel('Sorted by distance, longest first', { exact: true })
  ).toHaveText('Dist');
});

test('profile contains clickable all-time running personal bests', async ({
  page,
}) => {
  const outdoorRun = {
    ...fixtures[0],
    run_id: 6,
    name: 'Outdoor best run',
    moving_time: '0:24:00',
    summary_polyline: fixtures[1].summary_polyline,
    gps_status: 'available',
    subtype: 'running',
  };
  await page.route('**/activities-*.json', (route) =>
    route.fulfill({ json: [outdoorRun, fixtures[4]] })
  );
  await page.goto('/running_page/');
  const profile = page.getByRole('region', {
    name: 'Activity overview',
    exact: true,
  });
  await expect(
    profile.getByText('Running · All time', { exact: true })
  ).toBeVisible();
  await expect(
    profile.getByRole('button', { name: '5K 24:00', exact: true })
  ).toBeVisible();
  await expect(
    page.getByRole('heading', { name: /Personal Best/ })
  ).toHaveCount(1);
  await page
    .getByRole('combobox', { name: 'Activity type', exact: true })
    .selectOption('TrackMe');
  await profile.getByRole('button', { name: '5K 24:00', exact: true }).click();
  await expect(
    page.getByRole('combobox', { name: 'Activity type', exact: true })
  ).toHaveValue('Run');
  await expect(
    page.getByText('Outdoor best run', { exact: true }).first()
  ).toBeVisible();
});
