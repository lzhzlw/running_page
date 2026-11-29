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
] as Activity[];

test('missing GPS never borrows another activity route and unknown locations stay unknown', () => {
  expect(routeForActivity(fixtures[0], fixtures)).toBeNull();
  expect(locationSummary(fixtures)).toEqual({
    countries: 2,
    regions: 2,
    unknown: 1,
  });
});

test('sports filter, location counts and cycling units are distinct', async ({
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
  await expect(page.getByLabel('Activity locations')).toHaveText(
    '2 countries · 2 regions'
  );
  await filter.selectOption('Ride');
  const log = page.getByRole('region', { name: 'Activity Log' });
  await expect(log.getByText('Fixture ride', { exact: true })).toBeVisible();
  await expect(
    log.getByText('Fixture indoor run', { exact: true })
  ).toHaveCount(0);
  await expect(log.getByText('18.0 km/h', { exact: true })).toBeVisible();
  await filter.selectOption('Hike');
  await expect(log.getByText('Fixture hike', { exact: true })).toBeVisible();
  await filter.selectOption('Run');
  await expect(
    log.getByText('Treadmill activity without GPS', { exact: true })
  ).toBeVisible();
});
