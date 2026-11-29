# Activity publishing

The Garmin sync runs daily at 00:00 UTC (08:00 Asia/Shanghai), or manually from
Actions → Run Data Sync. GitHub may delay scheduled runs.

The database retains all sport types. The website JSON and dashboard publish only
Run, Walk, Hike, Kayak, Ride and Track Me (Garmin exports Track Me as `other`).
Distance and time totals use the original Garmin summary, even when a displayed
route is cropped or fully hidden.

## Duplicate handling

Garmin summaries are authoritative. Exact timestamps and compatible distances
match existing imports. A legacy cropped copy also requires the same sport,
starts and ends within 15 minutes, at least 85% overlap of the shorter recording
and 75% of the longer, a distance ratio of 0.65–1.15, and at least 80% of sampled
legacy route points within 100 metres of the Garmin route. Ambiguous matches to
multiple Garmin recordings are retained. GPS-less records are not fuzzy-matched.

Older legacy-only copies use the same criteria. Only groups in which every pair
matches are merged, keeping the most detailed route. Repeated routes on different
dates and different sports are retained. Tracks shows one card per activity,
ordered by distance from longest to shortest.

## Display privacy

`IGNORE_START_END_RANGE: 250` hides at least 250 metres along each end of the route
and points within 250 metres of either original endpoint. Short tracks can become
fully hidden. If a route crosses a hidden area repeatedly, only the longest
continuous visible section is published, avoiding artificial lines through it.
Legacy street-address strings are omitted from the website JSON. The scheduled
sync applies this crop to all existing and newly downloaded recordings on every
run; originals remain intact so changing the crop does not compound it.

The profile card shows the longest single activity and the sum of known ascent
values for the current filter. Missing ascent is excluded, with the coverage
shown in a tooltip; a fully unknown ascent total displays a dash.
Personal Best is embedded in the same card, retains its all-time running scope,
and still selects the corresponding activity when clicked.

This is display cropping, not access control. This public repository still has
original GPX files, a database and Git history. They can contain complete routes.
Moving raw data to private storage and protecting the site plus data endpoints
requires a separate migration. A client-side question/password or robots.txt
does not protect downloadable activity data.
