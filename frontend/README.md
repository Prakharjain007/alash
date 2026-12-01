# Studio Slate frontend

The Next.js app serves the studio workspace, public galleries, guest face search, quotation links and the marketing site.

## Local development

Install dependencies with `npm ci` from this directory and run `npm run dev`. Open http://localhost:3000. Run the FastAPI backend on port 8000 for workflows that use the API. The [development guide](../docs/DEVELOPMENT_GUIDE.md) covers environment setup and PostgreSQL.

| Task | Command |
| --- | --- |
| Unit tests | `npm test` |
| Browser tests | `npm run test:e2e` |
| Lint | `npm run lint` |
| Type check | `npm run typecheck` |
| Build | `npm run build` |

See the [page architecture](../docs/design/PAGE_ARCHITECTURE.md) for route and navigation details, the [feature map](../docs/FEATURE_MAP.md) for implementation references, and the [deployment guide](../docs/DEPLOYMENT.md) for release steps.
