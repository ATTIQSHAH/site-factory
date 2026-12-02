# Site Factory AI providers and cost controls

Site Factory uses deterministic templates and local extraction by default. AI is optional, not required for each business website.

## Approved providers

- Gemini Free Tier, when explicitly enabled.
- OpenRouter model IDs explicitly ending in `:free`, or `openrouter/free`.
- Cloudflare Workers AI models explicitly allowlisted for the free allocation.
- Groq is disabled and must not be configured or used.

The provider router rejects unapproved or paid OpenRouter model IDs. The default batch workflow keeps `AI_DESIGN=0`, disables per-image AI labelling, disables stock video, and skips per-site AI visual critique. Browser rendering and deterministic quality checks still run for every site.

## Optional GitHub Actions secrets

Configure only credentials you intend to use under **Settings → Secrets and variables → Actions → Secrets**:

- `PEXELS_API_KEY` — optional stock-photo fallback. New Pexels API key issuance is currently paused; builds continue without this key and rely on available first-party business photos.
- `GEMINI_API_KEY` — optional Gemini Free Tier access.
- `OPENROUTER_API_KEY` — optional free-model routing.
- `CLOUDFLARE_ACCOUNT_ID` — optional Workers AI account identifier.
- `CLOUDFLARE_AI_API_TOKEN` — optional Workers AI token.

Never commit API keys or paste them into issues, pull requests, or source files.

## Usage safeguards

- Never choose paid OpenRouter model IDs, enable metered Groq, purchase credits, or upgrade a provider plan on the user's behalf.
- Use handcrafted templates as the standard route; enable `AI_DESIGN=1` only after confirming a suitable free provider is configured.
- Real menu data is extracted from website HTML, structured data, rendered storefronts and text-based PDFs without an AI menu-extraction call.
- Image-only menus are linked to their source when text cannot be extracted; do not invent menu prices.
- Keep batch size to 10 or 20 and process batches sequentially.
- Provider free-tier quotas and availability can change; a configured key does not guarantee remaining quota.
