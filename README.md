# Zhenhai's Running Page

Activity dashboard: https://lzhzlw.github.io/running_page/

This repository contains the frontend and redacted display data only. Original
tracks, the database, Garmin credentials and sync programs live in the separate
private `lzhzlw/running_page-data` repository. Its daily sync publishes only the
validated `src/static/activities.json` export. Public routes hide at least 250 m
at both ends and around their original endpoints; crops never modify originals.

Only Run, Ride, Walk, Hike, Kayak and Track Me appear on the site. Raw GPX/FIT/TCX,
databases, private exclusion locations and credentials must never be added here.
CI and Pages deployment check this boundary before publishing. The site and its
redacted activity records remain public; this migration adds no visitor login.

Development: Node.js 24, the pinned pnpm version from `package.json`,
`pnpm install --frozen-lockfile`, then `pnpm dev` or `pnpm build`.
Pushes to `master` automatically rebuild GitHub Pages.

Built from [yihong0618/running_page](https://github.com/yihong0618/running_page),
with MapLibre maps and a dashboard tailored for multiple sports. See LICENSE.
