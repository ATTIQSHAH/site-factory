# Site Factory

Generate temporary, personalized restaurant and coffee-shop pitch websites from a CSV. Site Factory uses the prospect's public website to collect its branding, logo, photographs, contact details and menu information, then builds and reviews a separate static preview page.

## Quick start

1. Complete the one-time Cloudflare Git integration and GitHub setup in [DEPLOYMENT.md](DEPLOYMENT.md).
2. Add your lead CSV to the repository, usually at `leads/input.csv`.
3. Include a `Website` column. Add `Name`, `Phone`, `Email`, `Instagram`, and `Facebook` when available.
4. Commit the CSV to `main`.
5. Open **GitHub → Actions → Site Factory CSV batch build and deploy → Run workflow**.
6. Choose your CSV path and a batch size of **10** or **20**.
7. The workflow reviews each generated site, commits only quality-approved site folders to the `pages-output/` build directory, and Cloudflare deploys them automatically from the connected `main` branch.
8. Download the `site-factory-batch-results` artifact to get each published preview URL and QA result.

Example CSV:

```csv
Name,Website,Phone,Email,Instagram,Facebook
Sample Coffee House,https://example.com,(555) 010-1234,hello@example.com,https://instagram.com/example,
Sample Bistro,https://bistro.example,(555) 010-5678,info@bistro.example,,https://facebook.com/example
```

## What each site contains

- The business name, logo and available first-party photos.
- A niche-appropriate layout from the handcrafted template catalogue.
- Menu items and prices extracted from the public website or linked menu when available.
- Clear provenance for source-derived menu items versus illustrative suggestions. Illustrative items never receive invented prices.
- Contact, location, social and customer-action sections when source information is available.
- Responsive layouts and a temporary `noindex,nofollow` tag.

These are sales previews, not production replacements. Confirm current menu and business details with the owner before using them as final customer-facing websites.

## Hosting and cost

One Cloudflare Pages **Git-integrated** project serves all quality-approved generated websites. Each prospect gets a path such as `https://<project>.pages.dev/sample-coffee-house/`. The generator keeps working files in `sites/`, then assembles `pages-output/` using only websites whose review status is `passed`. Cloudflare automatically deploys that directory when the workflow commits to `main`.

The normal batch route uses handcrafted templates with AI design disabled by default. Optional AI providers are constrained to free model routes. No Gmail outreach is sent automatically.

## Setup and operating notes

- [Deployment guide](DEPLOYMENT.md) — Git-integrated Cloudflare Pages setup, required GitHub variable, CSV format and batch instructions.
- [Production readiness policy](PRODUCTION_READINESS.md) — content integrity, quality gate and release rules.
- [AI providers and cost controls](AI_PROVIDERS.md) — optional provider setup and model restrictions.

Pages publishing no longer uses a Cloudflare Pages API token or Wrangler. The GitHub App connection between Cloudflare and the repository performs deployment automatically.
