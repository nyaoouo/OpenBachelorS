# Closure++ (cpp) for OpenBachelorS

`app/` is the built output of our fork of Closure++, served by OBS under `/cpp/`.

- fork: https://github.com/nyaoouo/cpp (branch `obs/main`)
- commit: 7b8281c34f1a2c3e5104c9a5375af77cfe736b57
- upstream base: `925973e` of https://github.com/orz-tools/cpp
- build: `corepack pnpm@12.9.0 install --frozen-lockfile` then `corepack pnpm@12.9.0 run build:obs`; copy `dist/` to `app/`

License: AGPL-3.0, see `LICENSE`; the corresponding source is the commit above.
