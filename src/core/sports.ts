import type { Activity } from './types';
import { formatPace } from './hooks/useActivities';

const names: Record<string, [string, string]> = {
  Run: ['跑步', 'Run'],
  Ride: ['骑行', 'Ride'],
  Hike: ['徒步', 'Hike'],
  Walk: ['步行', 'Walk'],
  Swim: ['游泳', 'Swim'],
  Strength: ['力量训练', 'Strength'],
  Yoga: ['瑜伽', 'Yoga'],
  Pilates: ['普拉提', 'Pilates'],
  Meditation: ['冥想', 'Meditation'],
  Kayak: ['皮划艇', 'Kayak'],
  Basketball: ['篮球', 'Basketball'],
  Other: ['其他', 'Other'],
  TrackMe: ['Track Me', 'Track Me'],
};
export const sportLabel = (type: string, locale: string) =>
  names[type]?.[locale === 'zh' ? 0 : 1] ?? type;
export const sportColor = (type: string) =>
  (
    ({
      Run: '#f97316',
      Ride: '#3b82f6',
      Hike: '#22c55e',
      Walk: '#a78bfa',
      Swim: '#06b6d4',
      Strength: '#eab308',
      Yoga: '#ec4899',
      TrackMe: '#f59e0b',
    }) as Record<string, string>
  )[type] ?? '#94a3b8';
export const usesPace = (type: string) =>
  ['Run', 'Hike', 'Walk'].includes(type);
export function speedLabel(type: string, speed: number) {
  if (!speed || speed <= 0) return '—';
  return usesPace(type)
    ? `${formatPace(speed)} /km`
    : `${(speed * 3.6).toFixed(1)} km/h`;
}
export function gpsLabel(activity: Activity, locale: string) {
  if (activity.summary_polyline) return '';
  const zh = locale === 'zh';
  if (activity.gps_status === 'hidden_by_privacy')
    return zh ? '路线已按隐私设置隐藏' : 'Route hidden by privacy settings';
  if (activity.gps_status === 'download_failed')
    return zh ? '路线暂未下载成功' : 'Route download unavailable';
  if (activity.subtype === 'treadmill_running')
    return zh ? '跑步机活动未记录 GPS' : 'Treadmill activity without GPS';
  if (activity.gps_status === 'not_recorded')
    return zh ? '此活动未记录 GPS' : 'No GPS recorded';
  return zh ? '此活动暂无 GPS 路线' : 'No GPS route available';
}
