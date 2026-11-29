# Data publishing boundary

`lzhzlw/running_page-data` is the private source of truth: it owns original tracks,
the activity database, Garmin sync, duplicate detection and privacy settings.
It runs daily at 00:00 UTC (08:00 Beijing time) or on manual dispatch.

The private workflow regenerates displayed routes from the originals, hiding
250 m at each end and points/segments near either original endpoint. It validates
every displayed route against the private database and an allowlist of fields.
Detailed addresses and Garmin source IDs are omitted. Only Run, Ride, Walk,
Hike, Kayak and Track Me are published. Empty or invalid exports fail closed.

The private repository has a write deploy key scoped to this public repository.
It can update Git files here but cannot read other repositories or manage the
account. Only `src/static/activities.json` is staged by the publishing step.
This public repository has no private-repository or Garmin credential.

The public CI and Pages workflow reject tracked raw files, unapproved export
fields, detailed addresses, duplicate IDs and unrequested sport types. GitHub
Pages remains at the existing URL and the displayed data remains public.

Historical copies require history cleanup as well as deletion from the current
tree. GitHub may retain pull-request refs, cached commits and copies in the fork
network after branches are rewritten. A repository owner must request sensitive
data removal through GitHub Support for those server-side references. History
rewriting cannot retract copies already downloaded by someone else.
