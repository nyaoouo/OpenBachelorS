# Closure++ (cpp) for OpenBachelorS

`app/` is the built output of our fork of Closure++, served by OBS under `/cpp/`.

- fork: https://github.com/nyaoouo/cpp (branch `obs/main`)
- commit: e5e31e203649ae74f9feffd4fe0f7fcc02cd0397
- upstream base: `925973e` of https://github.com/orz-tools/cpp
- build: `corepack pnpm@12.9.0 install --frozen-lockfile` then `corepack pnpm@12.9.0 run build:obs`; copy `dist/` to `app/`

License: AGPL-3.0, see `LICENSE`; the corresponding source is the commit above.
