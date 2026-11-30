# Site Factory: batch generation and Cloudflare Pages deployment

## Hosting layout

Use one Cloudflare Pages project for the whole Site Factory output. Each business is a separate static folder under `sites/`, so the public preview URL is:

`https://<project-name>.pages.dev/<business-slug>/`

This avoids creating 10–20 hosting projects for every batch. The Pages project serves the static HTML and images. It does not provide checkout, payment processing, live ordering, reservations, or customer-data storage.

## One-time Cloudflare Pages setup

1. Create or reuse one Cloudflare Pages project connected to this GitHub repository.
2. Set the production branch to `main`.
3. Set the build output directory to `sites`. The site is already generated as static HTML; no framework build command is required.
4. In GitHub, open **Settings → Secrets and variables → Actions → Variables** and add:
   - `BASE_URL`: the exact public base URL, for example `https://site-factory.pages.dev` (no trailing slash).
5. Let the Pages Git integration deploy from the repository's `main` branch. The batch workflow commits the approved site folders once, which starts one Pages deployment for the full batch.

Cloudflare's current Pages documentation lists 500 builds/month on Free, up to 20,000 files per site, and a 25 MiB maximum for an individual static asset. A single project and one deployment per batch keep this workflow well below the need for one project per prospect. See:
- https://developers.cloudflare.com/pages/platform/limits/
- https://developers.cloudflare.com/pages/

## Required photography secret and optional AI secrets

Add the required photo key, and any optional AI keys you intend to use, under **Settings → Secrets and variables → Actions → Secrets**:

- `PEXELS_API_KEY`: required free-tier key for relevant stock-photo fallback when a business site does not expose enough usable photographs. First-party business photos are preferred; stock photos fill genuine gaps.
- `GEMINI_API_KEY`: optional free-tier AI design fallback. AI design is disabled by default.
- `OPENROUTER_API_KEY`: optional; the provider router only allows explicitly free model IDs.
- `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AI_API_TOKEN`: optional Cloudflare Workers AI credentials for the approved free models.

No Pages API token is required for the configured Git-connected Pages deployment. Do not reuse an AI-only token as a Pages deployment token.

## CSV format

Upload the lead file into the repository, usually as `leads/input.csv`, and commit it to `main`. Required column:

- `Website`: business's public website URL.

Recommended columns:

- `Name`
- `Phone`
- `Email`
- `Instagram`
- `Facebook`

The column names are case-sensitive. Rows without a Website are ignored. Keep each website URL unique.

## Run a batch

1. Commit the CSV to the repository (normally `leads/input.csv`).
2. Open **GitHub → Actions → Site Factory CSV batch build and deploy**.
3. Select **Run workflow**.
4. Set the CSV path and choose either **10** or **20**.
5. The workflow generates the sites, runs the HTML and browser checks at 390px mobile and 1280px desktop, reviews the batch, saves the generated site folders, and pushes one update to `main`.
6. Cloudflare Pages publishes the batch. The workflow then polls every preview URL and runs the live content-quality check.
7. Download the `site-factory-batch-results` artifact for the live links, per-business status, menu counts/priced items, and QA evidence.

## Menu and content integrity

The generator attempts menu extraction from the business homepage, linked menu/order pages, JSON-LD product data, rendered Square Online pages, and text-based PDF menus. It keeps source-derived prices when the extraction is consistent. Suspiciously repeated prices are removed.

When fewer than five real menu items can be verified, the design may include clearly labelled illustrative suggestions to complete the visual presentation. Those items have no invented prices. If the original menu is only available as an image or an unextractable PDF, the page links to that source rather than fabricating prices.

Business logos, name, contact details, brand photos, social links, address and opening hours are used only when supplied by the CSV or supported by the first-party website. Pexels is a fallback for photography, not a source of business facts.

## Temporary pitch-site policy

Every generated site includes `noindex,nofollow` so that sales previews are not intentionally indexed. A preview is not a production replacement for the business's existing site. Verify the facts with the owner before launch and add booking, ordering, payment, privacy, analytics and legal features only after the client approves the project.

## Cost controls

- Handcrafted niche templates are the default; `AI_DESIGN` defaults to `0`.
- Per-image AI labelling and stock-video requests are disabled by default.
- Batch visual checks use Playwright and deterministic content rules; the isolated demo workflow can optionally run one AI visual critique.
- OpenRouter model routing rejects paid model IDs. Provider quotas can still change or be exhausted.
