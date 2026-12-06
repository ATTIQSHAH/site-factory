# Site Factory: batch generation and Cloudflare Pages deployment

## Hosting architecture

Use **one Cloudflare Pages Direct Upload project** for the whole Site Factory output. Every business has its own static folder under `sites/`, so its preview URL is:

`https://<project-name>.pages.dev/<business-slug>/`

The workflow deploys the complete `sites/` directory with Wrangler after each batch. Existing site folders remain in the repository, so each deployment includes earlier demos as well as the new 10 or 20 websites. This is one Pages project and one deployment per batch, not one project or deployment per prospect.

The workflow uses Direct Upload rather than relying on a Cloudflare Git build. Cloudflare documents Wrangler's command as `wrangler pages deploy <DIRECTORY> --project-name=<PROJECT_NAME>`. See:
- https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/
- https://developers.cloudflare.com/workers/wrangler/commands/pages/

**Important:** Create a Direct Upload Pages project, not a Git-integrated Pages project. Cloudflare states that the two project types cannot be switched after creation. If you already have a Git-integrated project, create a separate Direct Upload project for Site Factory rather than trying to convert it. See:
- https://developers.cloudflare.com/pages/configuration/git-integration/
- https://developers.cloudflare.com/pages/get-started/direct-upload/

## One-time Cloudflare setup

1. In Cloudflare, create a Pages project for Site Factory using **Direct Upload**. You can create it in the dashboard, or with Wrangler:
   ```bash
   npx wrangler pages project create site-factory --production-branch main
   ```
   Replace `site-factory` with the project name you choose.
2. Create a Cloudflare API token with **Account → Cloudflare Pages → Edit** permission. This is for Pages deployment; it is separate from any Workers AI token.
3. In GitHub, open **Settings → Secrets and variables → Actions → Secrets** and add:
   - `CLOUDFLARE_PAGES_API_TOKEN`: the Pages deployment API token.
   - `CLOUDFLARE_ACCOUNT_ID`: your Cloudflare account ID.
   - No Pexels key is required. Pexels has paused issuing new API keys; first-party photos from each business website are still used when available. Without an existing Pexels key, stock-photo fallback is simply skipped.
4. Open **Settings → Secrets and variables → Actions → Variables** and add:
   - `CLOUDFLARE_PAGES_PROJECT_NAME`: the exact Direct Upload Pages project name.
   - `BASE_URL`: the public project origin, for example `https://site-factory.pages.dev` (no trailing slash).
5. Keep the Pages project's production branch set to `main`.

You do not need Cloudflare Git integration or a Git-connected Pages build for this workflow. The workflow uses the Pages API token and Wrangler to upload static assets directly.

Cloudflare's Pages documentation lists plan-specific build/file/asset limits. The batch workflow also validates the current output against the 20,000-file and 25 MiB-per-asset limits before deployment. See:
- https://developers.cloudflare.com/pages/platform/limits/
- https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/

## Optional AI secrets

AI design is disabled by default in batch mode; handcrafted templates are the normal low-cost path. Add these only when you intend to use them:

- `GEMINI_API_KEY`: optional Gemini Free Tier design access.
- `OPENROUTER_API_KEY`: optional; the provider router allows only explicitly free model IDs.
- `CLOUDFLARE_AI_API_TOKEN`: optional Workers AI token for the approved free models. This is separate from `CLOUDFLARE_PAGES_API_TOKEN`.
- `CLOUDFLARE_ACCOUNT_ID`: shared account ID for both Cloudflare Pages and optional Workers AI.

Never commit or paste API keys into source files.

## CSV format

Commit the lead CSV to the repository, normally as `leads/input.csv`. Required column:

- `Website`: the business's public website URL.

Recommended columns:

- `Name`
- `Phone`
- `Email`
- `Instagram`
- `Facebook`

Column names are case-sensitive. Rows without a Website are ignored. Keep website URLs unique. Existing successful leads are skipped; failed leads can be retried.

## Run a batch

1. Commit your CSV to the repository.
2. Open **GitHub → Actions → Site Factory CSV batch build and deploy**.
3. Select **Run workflow**.
4. Set the CSV path and choose either **10** or **20**.
5. The workflow generates the websites, checks the HTML, reviews every site at mobile and desktop widths, and validates Pages file/asset limits.
6. It persists the generated site folders and batch results to the repository, then uses Wrangler Direct Upload to publish the complete `sites/` directory to the same Pages project.
7. The workflow polls every public preview URL and runs live content-quality checks.
8. Download the `site-factory-batch-results` artifact for the master results CSV, live links, per-business status, verified/illustrative menu counts, extracted prices, and QA evidence.

## Deploy already-approved sites without rebuilding

If the normal batch workflow generated and quality-reviewed websites successfully but the Cloudflare upload failed, do not rerun the CSV generator just to retry deployment. The run saves passed websites and their review statuses to `main`.

After correcting the Cloudflare token, use **GitHub → Actions → Site Factory deploy approved websites → Run workflow**. This separate workflow:

1. Reads `results/websites_tab.csv` and selects only rows marked `review_status=passed`.
2. Copies only those approved website folders into a clean deployment directory.
3. Deploys that directory to the existing Cloudflare Pages Direct Upload project.
4. Verifies only the approved websites' public URLs.

It does not rebuild websites, call AI providers, or publish leads that failed or have not passed review.

## Menu and content integrity

The generator attempts menu extraction from the business homepage, linked menu/order pages, JSON-LD product data, rendered Square Online storefronts, and text-based PDF menus. It retains source-derived prices when the extraction is consistent and suppresses suspicious repeated prices.

When fewer than five real menu items can be verified, the design may include clearly labelled illustrative suggestions. Those items have no invented prices. If the original menu is only available as an image or an unextractable PDF, the page links to that source instead of fabricating items or prices.

Business logos, name, contact details, brand photos, social links, addresses and opening hours are used only when supplied by the CSV or supported by the first-party website. Pexels is an optional fallback for photography, not a source of business facts; the workflow does not require a Pexels key.

## Temporary pitch-site policy

Every generated site includes `noindex,nofollow` so sales previews are not intentionally indexed. A preview is not a production replacement for the business's existing website. Verify facts with the owner before launch; implement booking, ordering, payments, privacy, analytics and legal features only after the client approves the production build.

## Cost controls

- One Pages project serves all businesses, with one deployment per batch.
- Handcrafted niche templates are the default; `AI_DESIGN` defaults to `0`.
- Per-image AI labelling and stock-video requests are disabled by default.
- Browser checks run for every generated website. AI visual critique is optional and disabled in normal batches.
- OpenRouter routing rejects paid model IDs; the workflow does not enable metered Groq or purchase AI credits.
