import type { Activity } from './types';

export function activityLocation(activity: Activity) {
  if (activity.location_details?.country_code) return activity.location_details;
  const raw = activity.location_country;
  if (!raw || raw === 'None') return null;
  if (raw.trim().startsWith('{')) {
    try {
      const value = JSON.parse(raw.replace(/'/g, '"').replace(/None/g, 'null'));
      const country = value.country;
      if (!country) return null;
      const code = /中国|China|中國/i.test(country)
        ? 'CN'
        : /United States|美国|美國|美利坚|美利堅/i.test(country)
          ? 'US'
          : country;
      return {
        country,
        country_code: code,
        region: value.province || value.state || value.region || null,
      };
    } catch {
      return null;
    }
  }
  const us = /United States|\bUSA\b|美国|美國|美利坚|美利堅/i.test(raw);
  const cn = /\bChina\b|中国|中國/i.test(raw);
  if (!us && !cn) return null;
  let region: string | null = null;
  if (us) {
    const states: [RegExp, string][] = [
      [/Michigan|密歇根/i, 'Michigan'],
      [/Wisconsin|威斯康/i, 'Wisconsin'],
      [/Illinois|伊利诺/i, 'Illinois'],
    ];
    region = states.find(([pattern]) => pattern.test(raw))?.[1] ?? null;
  }
  return {
    country: us ? 'United States' : 'China',
    country_code: us ? 'US' : 'CN',
    region,
  };
}

export function locationSummary(activities: Activity[]) {
  const countries = new Set<string>();
  const regions = new Set<string>();
  let unknown = 0;
  for (const activity of activities) {
    const location = activityLocation(activity);
    if (!location) {
      unknown++;
      continue;
    }
    countries.add(location.country_code);
    if (location.region)
      regions.add(`${location.country_code}:${location.region}`);
  }
  return { countries: countries.size, regions: regions.size, unknown };
}
