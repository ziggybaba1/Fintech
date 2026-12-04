# Sentinel Web

Next.js 16 dashboard for the Sentinel payments API. See the
[root README](../../README.md) for the full architecture.

```bash
yarn install
cp .env.example .env.local   # optional; defaults to localhost:8000
yarn dev                     # http://localhost:3000

yarn lint
yarn typecheck
yarn test:coverage
yarn build
```

The dashboard is fully client-rendered so the production build does not need
the API to be online. `NEXT_PUBLIC_API_URL` is baked in at build time.
