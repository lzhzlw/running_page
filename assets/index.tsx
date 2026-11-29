import type { ComponentType, SVGProps } from 'react';

// Legacy themes have no generated activity SVGs in the public repository.
type SvgModule = () => Promise<ComponentType<SVGProps<SVGSVGElement>>>;
export const yearStats: Record<string, SvgModule> = {};
export const yearSummaryStats: Record<string, SvgModule> = {};
export const githubYearStats: Record<string, SvgModule> = {};
export const totalStat: Record<string, SvgModule> = {};
