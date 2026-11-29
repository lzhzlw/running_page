import { memo, type ReactNode } from 'react';
import type { Activity, SportFilter } from '../types';
import { useLocale } from '../hooks/useLocale';
import { formatDistance, parseMovingTime } from '../hooks/useActivities';
import { AVATAR } from '../config';
import { sportLabel } from '../core/sports';

interface ProfileCardProps {
  activities: Activity[];
  filter?: SportFilter;
  children?: ReactNode;
}

export const ProfileCard = memo(function ProfileCard({
  activities,
  filter = 'all',
  children,
}: ProfileCardProps) {
  const { t, locale } = useLocale();

  // Filter activities by sport type for distance/count/time
  const filteredActivities =
    filter === 'all' ? activities : activities.filter((a) => a.type === filter);

  const totalDistance = filteredActivities.reduce((s, a) => s + a.distance, 0);
  const totalCount = filteredActivities.length;
  const totalSeconds = filteredActivities.reduce(
    (s, a) => s + parseMovingTime(a.moving_time),
    0
  );
  const withAscent = filteredActivities.filter(
    (activity) =>
      typeof activity.elevation_gain === 'number' &&
      Number.isFinite(activity.elevation_gain) &&
      activity.elevation_gain >= 0
  );
  const recordedAscent = withAscent.reduce(
    (sum, activity) => sum + activity.elevation_gain!,
    0
  );
  const longestActivity = filteredActivities.reduce<Activity | null>(
    (longest, activity) =>
      Number.isFinite(activity.distance) &&
      activity.distance > (longest?.distance ?? 0)
        ? activity
        : longest,
    null
  );

  const allDates = activities.map((a) =>
    new Date(a.start_date_local).getFullYear()
  );
  const yearsActive =
    allDates.length > 0 ? Math.max(...allDates) - Math.min(...allDates) + 1 : 0;

  const formatHours = (secs: number) => `${(secs / 3600).toFixed(1)}h`;

  return (
    <section
      aria-label={locale === 'zh' ? '活动概览' : 'Activity overview'}
      className="rounded-xl border border-[var(--color-border)] bg-[var(--color-card)] p-5 hover:border-[var(--color-accent)]/30 hover:bg-[var(--color-accent)]/5 hover:shadow-[var(--color-accent)]/5 hover:shadow-lg"
    >
      {/* Avatar top-left + Distance */}
      <div className="flex items-center gap-4">
        <div className="h-14 w-14 shrink-0 overflow-hidden rounded-full border-2 border-[var(--color-border)]">
          {AVATAR ? (
            <img
              src={AVATAR}
              alt="avatar"
              className="h-full w-full object-cover"
            />
          ) : (
            <div className="flex h-full w-full items-center justify-center bg-[var(--color-accent)]/20">
              <svg
                className="h-7 w-7 text-[var(--color-accent)]"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={1.5}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z"
                />
              </svg>
            </div>
          )}
        </div>
        <div className="flex-1 text-center">
          <p className="font-mono text-3xl font-bold">
            {formatDistance(totalDistance)}
            <span className="ml-1 text-base font-normal text-[var(--color-muted)]">
              km
            </span>
          </p>
        </div>
      </div>

      {/* Stats row - Strava style */}
      <div className="mt-4 grid grid-cols-3 gap-2 border-t border-[var(--color-border)] pt-4 text-center">
        <div>
          <p className="flex items-center justify-center gap-1 text-xs text-[var(--color-muted)]">
            <svg
              className="h-3 w-3"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M13 10V3L4 14h7v7l9-11h-7z"
              />
            </svg>
            {t('activities')}
          </p>
          <p className="text-lg font-bold">{totalCount.toLocaleString()}</p>
        </div>
        <div className="border-x border-[var(--color-border)]">
          <p className="flex items-center justify-center gap-1 text-xs text-[var(--color-muted)]">
            <svg
              className="h-3 w-3"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z"
              />
            </svg>
            {t('years')}
          </p>
          <p className="text-lg font-bold">{yearsActive}</p>
        </div>
        <div>
          <p className="flex items-center justify-center gap-1 text-xs text-[var(--color-muted)]">
            <svg
              className="h-3 w-3"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"
              />
            </svg>
            {locale === 'zh' ? '时间' : 'Time'}
          </p>
          <p className="text-lg font-bold">{formatHours(totalSeconds)}</p>
        </div>
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3 border-t border-[var(--color-border)] pt-4 text-center">
        <div
          title={
            locale === 'zh'
              ? `${withAscent.length}/${totalCount} 次活动有爬升记录`
              : `Ascent recorded for ${withAscent.length} of ${totalCount} activities`
          }
        >
          <p className="text-xs text-[var(--color-muted)]">
            {locale === 'zh' ? '已记录爬升' : 'Recorded ascent'}
          </p>
          <p className="mt-1 font-mono text-lg font-bold">
            {withAscent.length
              ? `${Math.round(recordedAscent).toLocaleString(locale === 'zh' ? 'zh-CN' : 'en-US')} m`
              : '—'}
          </p>
        </div>
        <div
          className="border-l border-[var(--color-border)]"
          title={
            longestActivity
              ? `${sportLabel(longestActivity.type, locale)} · ${longestActivity.name}`
              : undefined
          }
        >
          <p className="text-xs text-[var(--color-muted)]">
            {locale === 'zh' ? '最长单次' : 'Longest activity'}
          </p>
          <p className="mt-1 font-mono text-lg font-bold">
            {longestActivity
              ? `${(longestActivity.distance / 1000).toFixed(1)} km`
              : '—'}
          </p>
        </div>
      </div>
      {children}
    </section>
  );
});
