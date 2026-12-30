# Sports Radar frontend

Next.js (App Router) + TypeScript + Tailwind dashboard. See the [root README](../README.md) for setup.

- `src/app/page.tsx`: home dashboard (renders `components/Dashboard.tsx`)
- `src/app/preferences/page.tsx`: preferences editor
- `src/lib/api.ts`: typed API client (`NEXT_PUBLIC_API_BASE`, default `http://localhost:8000`)
- `src/lib/types.ts`: mirrors `backend/app/api/schemas.py`
- `src/lib/time.ts`: UTC → user time zone formatting
