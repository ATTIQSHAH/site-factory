# Site Factory: batch generation and Cloudflare Pages deployment

## Hosting architecture

Use **one Cloudflare Pages Git-integrated project** for the Site Factory output. The project connects to this GitHub repository and deploys the `pages-output/` directory from the `main` branch.

Each approved business has its own folder under `pages-output/`, so its preview URL is:

`https://<project-name>.pages.dev/<business-slug>/`

The generator still keeps its working files under `sites/`. After the mobile/desktop quality review, `prepare_pages_output.py` rebuilds `pages-output/` from only rows marked `review_status=passed` in `results/websites_tab.csv`. Failed, pending, and unreviewed prospects are excluded. The workflow commits `pages-output/` to `main`; Cloudflare's Git integration automatically deploys that commit. No Pages API token, Wrangler deployment, or per-business Pages project is needed.

Cloudflare documents that Git integration automatically deploys on pushes to the connected production branch, and that a build command can be left blank when there is no build step. See:
- https://developers.cloudflare.com/pages/configuration/git-integration/
- https://developers.cloudflare.com/pages/get-started/git-integration/
- https://developers.cloudflare.com/pages/configuration/build-configuration/

**Important:** The existing `attiq-site-factory-2026` project was created as Direct Upload. Cloudflare does not let a Direct Upload project be converted to Git integration. Create a **new** Pages project connected to GitHub; keep the old project until the new project is confirmed working. See:
- https://developers.cloudflare.com/pages/get-started/direct-upload/
- https://developers.cloudflare.com/pages/configuration/git-integration/

## One-time Cloudflare setup

1. In Cloudflare, open **Workers & Pages → Create application → Pages → Connect to Git**.
2. Connect GitHub and authorize Cloudflare's **Workers and Pages** GitHub App to access the `ATTIQSHAH/site-factory` repository. Grant repository access to this repository only.
3. Select `ATTIQSHAH/site-factory` and begin setup. Use a new project name such as `attiq-site-factory-git` (the old Direct Upload project name is not reused).
4. Configure the build:
   - **Production branch:** `main`
   - **Framework preset:** None / no framework
   - **Build command:** leave blank
   - **Build output directory:** `pages-output`
   - **Root directory:** leave blank (repository root)
5. Save and deploy. The repository contains a prebuilt `pages-output/` directory with the current approved previews, so the first Git-integrated deployment has content to publish.
6. Copy the exact new `*.pages.dev` origin Cloudflare assigns. In GitHub, open **Settings → Secrets and variables → Actions → Variables** and update:
   - `BASE_URL`: the new Git-integrated Pages origin, e.g. `https://attiq-site-factory-git.pages.dev` (no trailing slash).

No Cloudflare Pages API token, Pages project-name variable, or Pexels key is needed for publishing. The separate `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_AI_API_TOKEN` are only used if you choose to use optional Cloudflare Workers AI for AI design/review; they are not part of Pages deployment.

Cloudflare Pages limits are validated before the publish directory is committed. See:
- https://developers.cloudflare.com/pages/platform/limits/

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
6. It creates `pages-output/` from only the quality-approved website folders, then commits the output and results to `main`.
7. Cloudflare detects the new commit and automatically builds/deploys `pages-output/`.
8. The workflow polls approved preview URLs on the new `BASE_URL` and performs live content-quality checks.
9. Download the `site-factory-batch-results` artifact for the master results CSV, live links, per-business status, verified/illustrative menu counts, extracted prices, and QA evidence.

The first Git-integrated deployment may take a few minutes. Subsequent batch pushes trigger new deployments automatically.

## Menu and content integrity

The generator attempts menu extraction from the business homepage, linked menu/order pages, JSON-LD product data, rendered Square Online storefronts, and text-based PDF menus. It retains source-derived prices when the extraction is consistent and suppresses suspicious repeated prices.

When fewer than five real menu items can be verified, the design may include clearly labelled illustrative suggestions. Those items have no invented prices. If the original menu is only available as an image or an unextractable PDF, the page links to that source instead of fabricating items or prices.

Business logos, name, contact details, brand photos, social links, addresses and opening hours are used only when supplied by the CSV or supported by the first-party website. Pexels is an optional fallback for photography, not a source of business facts; the workflow does not require a Pexels key.

## Temporary pitch-site policy

Every generated site includes `noindex,nofollow` so sales previews are not intentionally indexed. A preview is not a production replacement for the business's existing website. Verify facts with the owner before launch; implement booking, ordering, payments, privacy, analytics and legal features only after the client approves the production build.

## Cost controls

- One Git-integrated Pages project serves all approved businesses.
- Handcrafted niche templates are the default; `AI_DESIGN` defaults to `0`.
- Per-image AI labelling and stock-video requests are disabled by default.
- Browser checks run for every generated website. AI visual critique is optional and disabled in normal batches.
- OpenRouter routing rejects paid model IDs; the workflow does not enable metered Groq or purchase AI credits.
- Git-integrated Pages deployment removes the separate Wrangler Pages API-token requirement.
