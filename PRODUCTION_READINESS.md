# Site Factory demo readiness and release policy

## Product purpose

Site Factory generates branded, temporary client-pitch websites for restaurants, cafes, coffee shops, bakeries and fast-food businesses. Each is a sales preview, not a live operational replacement. The output should feel like a coherent, well-designed website for the actual business, not a generic placeholder.

## Business identity and content

- Use the business name, niche, logo, first-party photographs, brand cues, contact information, social links, address and opening hours when supplied by the CSV or verified on the public website.
- Use a niche-appropriate handcrafted template from the catalogue of 50 templates.
- Extract real menu items and prices from first-party HTML, linked menu/order pages, JSON-LD product data, rendered Square Online storefronts and text-based PDF menus.
- Preserve a direct link to the original menu when it is available.
- Do not invent menu prices, product claims, opening hours, street addresses, awards, dietary claims or operational features.
- If fewer than five menu items can be verified, add a small number of clearly labelled illustrative suggestions to complete the visual menu layout. Do not give illustrative suggestions prices.
- If menu content cannot be read from an image-only menu or protected website, link to the original menu and clearly disclose the limitation.

## Conversion and visual quality

A demo should provide a clear reason to contact or visit the business. Where source facts allow, include a prominent menu/order action, click-to-call, directions, contact or social action. Do not render empty or broken CTA links.

A demo passes only when:
- The page title and H1 match the target business.
- Meta description, readable business-specific content and mobile viewport are present.
- At least five menu cards are visible, with provenance disclosed as verified, mixed or illustrative.
- No duplicated menu items, suspicious repeated prices, unresolved placeholders, internal AI prompt instructions, or broken internal anchors appear.
- Relevant image assets exist, load correctly and are not repeated.
- Mobile and desktop browser checks pass for overflow, broken images, JavaScript errors, empty hero copy, fixed-bar overlap and desktop menu layout.
- The layout has a clear customer action when a suitable contact/menu/visit path is available.
- Deployment is separately verified before reporting a site as live.

## Cost and operations

- Default to the 50 handcrafted templates; AI design is optional and off by default.
- Avoid per-image AI labelling, stock video, repeated AI visual critiques and unnecessary paid model calls.
- OpenRouter routing must use only approved `:free` models or `openrouter/free`; Cloudflare Workers AI is limited to approved free models.
- Process 10 or 20 sites sequentially in a batch and deploy the full static site collection to one Cloudflare Pages Direct Upload project.
- Retry failed lead rows; do not count a failed generation as completed.
- Do not deploy a batch when generated sites fail the quality gate.
- Temporary pitch sites carry `noindex,nofollow` and are not production-ready for checkout, payments, booking, customer data, legal terms or analytics without client approval and implementation.

## Release workflow

1. Run CI (compile, unit tests and template inventory).
2. Run the isolated Fluff Bake Bar demo.
3. Generate a requested CSV batch of 10 or 20 leads.
4. Review every generated site in mobile and desktop browser viewports.
5. Persist generated static folders/results, then deploy the whole `sites/` directory through Wrangler to the shared Direct Upload Pages project.
6. Poll public URLs and run the live quality check before labelling them live.
