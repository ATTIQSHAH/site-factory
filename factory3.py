"""v3: lead CSV -> real extraction (photos, logo, menu incl. AI reading, address, hours) -> themed premium site -> audit -> results CSV."""
import csv, io, json, os, re, sys, time
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import media, artdir, library, provider_router
from collections import Counter
USED = Counter()
from common import get, ld, audit, ai_about, slug
from business_intel import classify_business
from render3 import build3, niche
OUT, RES = os.getenv("SITES_DIR", "sites"), os.getenv("RESULTS", "results/websites_tab.csv")
BASE, MAXN = os.getenv("BASE_URL", "").rstrip("/"), int(os.getenv("MAX_PER_RUN", "30"))
BAD = re.compile(r"^(add|make it|extra|sub|substitute|no |with |choice of|side of)\b", re.I)
DAY = r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*"

CONCEPT_MENUS = {
    "coffee": [("Coffee & Espresso", ["Espresso", "Americano", "Cappuccino", "Vanilla Latte", "Flat White", "Cold Brew"]), ("Bakery & Treats", ["Butter Croissant", "Chocolate Croissant", "Blueberry Muffin", "Cinnamon Roll"])],
    "cafe": [("Breakfast & Brunch", ["Avocado Toast", "Buttermilk Pancakes", "Breakfast Sandwich", "Seasonal Yogurt Bowl"]), ("Cafe Favorites", ["Grilled Chicken Sandwich", "Garden Salad", "Tomato Soup", "Turkey & Swiss Panini"]), ("Coffee & Sweets", ["Iced Latte", "Cold Brew", "New York Cheesecake"])],
    "bakery": [("Bakery Favorites", ["Butter Croissant", "Pain au Chocolat", "Cinnamon Roll", "Sourdough Loaf"]), ("Cakes & Cookies", ["Chocolate Layer Cake", "Vanilla Celebration Cake", "Chocolate Chip Cookie", "Brownie"]), ("Drinks", ["Drip Coffee", "Iced Latte"])],
    "fastfood": [("Burgers & Sandwiches", ["Classic Smash Burger", "Double Cheeseburger", "Crispy Chicken Sandwich", "Veggie Burger"]), ("Sides", ["Seasoned Fries", "Onion Rings", "Chicken Tenders"]), ("Drinks", ["House Lemonade", "Iced Tea", "Soft Drink"])],
    "grill": [("From the Grill", ["Grilled Chicken Plate", "Smoky BBQ Brisket", "Classic Cheeseburger", "Grilled Vegetable Plate"]), ("Starters & Sides", ["Crispy Pickles", "Loaded Fries", "House Slaw", "Mac & Cheese"]), ("Something Sweet", ["Chocolate Brownie", "Seasonal Cobbler"])],
    "restaurant": [("Starters", ["Roasted Tomato Soup", "Crispy Calamari", "Seasonal Garden Salad"]), ("Mains", ["Herb-Roasted Chicken", "Pan-Seared Salmon", "Wild Mushroom Pasta", "Grilled Vegetable Plate"]), ("Desserts & Drinks", ["Chocolate Tart", "Vanilla Cheesecake", "House Lemonade"])],
}

def apply_concept_menu(document, business):
    """Label menu provenance in the rendered demo without inventing business facts."""
    soup = BeautifulSoup(document or "", "html.parser")
    menu_section = soup.find(id="menu")
    if not menu_section:
        for candidate in soup.find_all(["section", "main", "div"]):
            if candidate.select_one(".menu-card, .menu-cards, .menu-layout, .menu-item, .menu-item-title"):
                menu_section = candidate
                menu_section["id"] = "menu"
                break
    if not menu_section:
        menu_section = soup.new_tag("section", id="menu")
        heading = soup.new_tag("h2")
        heading.string = "Menu"
        menu_section.append(heading)
        (soup.body or soup).append(menu_section)

    items = business.get("menu", [])
    has_illustrative = any(bool(item.get("is_illustrative")) for item in items)
    has_verified = any(not item.get("is_illustrative") for item in items)
    provenance = "mixed" if has_illustrative and has_verified else "illustrative" if has_illustrative else "verified"
    menu_section["data-menu-provenance"] = provenance

    note_class = "concept-menu-disclaimer" if has_illustrative else "menu-source-note"
    note = menu_section.select_one(".concept-menu-disclaimer, .menu-source-note")
    if note is None:
        # AI-designed layouts may already include the exact customer-facing note
        # as a section intro. Reuse it instead of adding a second disclaimer.
        for candidate in menu_section.select("p, small, aside, div"):
            candidate_text = candidate.get_text(" ", strip=True).lower()
            sounds_like_menu_note = (
                any(term in candidate_text for term in ("menu items", "menu suggestions", "sample menu", "illustrative menu"))
                and any(term in candidate_text for term in ("confirm", "business", "actual offerings"))
            )
            if sounds_like_menu_note:
                note = candidate
                break
    if note is None:
        note = soup.new_tag("div", attrs={"class": note_class, "role": "note"})
        menu_section.insert(0, note)
    else:
        classes = list(note.get("class", []))
        if note_class not in classes:
            classes.append(note_class)
        note["class"] = classes
        note["role"] = "note"
    if has_illustrative and has_verified:
        note.string = "Menu preview — some items and prices were found on the business website; additional items are illustrative suggestions. Confirm the current menu and prices with the business."
    elif has_illustrative:
        note.string = "Concept preview — these are illustrative menu ideas, not a confirmed current menu. Confirm actual offerings and prices with the business."
    else:
        note.string = "Menu items were extracted from the business's public website or linked menu. Confirm current availability and prices with the business."

    layout = menu_section.select_one(".menu-layout, .menu-groups, .menu, .menu-cards, .menu-grid, .menu-section")
    if layout is None:
        layout = soup.new_tag("div", attrs={"class": "menu-layout menu-grid"})
        menu_section.append(layout)
    existing = {
        x.get_text(" ", strip=True).casefold()
        for x in menu_section.select(".menu-item-title, .menu-item-name, .menu-card h3, .menu-card h4")
    }
    for item in items:
        name = str(item.get("name", "")).strip()
        if not name or name.casefold() in existing:
            continue
        card = soup.new_tag("article", attrs={"class": "menu-card"})
        title = soup.new_tag("span", attrs={"class": "menu-item-title"})
        title.string = name
        card.append(title)
        price = str(item.get("price", "")).strip()
        if price and not item.get("is_illustrative"):
            price_node = soup.new_tag("span", attrs={"class": "menu-item-price-tag"})
            price_node.string = price
            card.append(price_node)
        layout.append(card)
        existing.add(name.casefold())

    item_map = {str(item.get("name", "")).strip().casefold(): item for item in items}
    for card in menu_section.select(".menu-card"):
        title_node = card.select_one(".menu-item-title, .menu-item-name, h3, h4")
        title_text = title_node.get_text(" ", strip=True).casefold() if title_node else ""
        item = item_map.get(title_text)
        if item:
            card["data-menu-item-provenance"] = "illustrative" if item.get("is_illustrative") else "verified"

    if soup.title is None:
        title = soup.new_tag("title")
        title.string = business.get("name", "Business") + " — Website Preview"
        (soup.head or soup).append(title)
    if soup.find("h1") is None:
        heading = soup.new_tag("h1")
        heading.string = business.get("name", "Business")
        (soup.body or soup).insert(0, heading)
    elif business.get("name") and soup.find("h1").get_text(" ", strip=True).casefold() != business["name"].casefold():
        soup.find("h1").string = business["name"]
    description = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    if description is None:
        description = soup.new_tag("meta", attrs={"name": "description"})
        (soup.head or soup).append(description)
    if len(str(description.get("content", "")).strip()) < 60:
        description["content"] = business.get("name", "This business") + " website preview with a menu, photos and contact information. Confirm current details with the business."
    robots = soup.find("meta", attrs={"name": re.compile("^robots$", re.I)})
    if robots is None:
        robots = soup.new_tag("meta", attrs={"name": "robots", "content": "noindex,nofollow"})
        (soup.head or soup).append(robots)
    viewport = soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)})
    if viewport is None:
        viewport = soup.new_tag("meta", attrs={"name": "viewport", "content": "width=device-width, initial-scale=1"})
        (soup.head or soup).append(viewport)
    if soup.head:
        style = soup.new_tag("style")
        style.string = ".concept-menu-disclaimer,.menu-source-note{margin:1rem 0 1.5rem;padding:1rem 1.2rem;border:1px solid currentColor;border-radius:12px;font-size:.9rem;line-height:1.55;opacity:.86}#menu .menu-grid,#menu .menu-layout,#menu .menu-cards{display:grid!important;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr))!important;gap:1rem!important;align-items:stretch}@media(max-width:600px){#menu .menu-grid,#menu .menu-layout,#menu .menu-cards{grid-template-columns:minmax(0,1fr)!important}}"
        soup.head.append(style)
    return str(soup)


def concept_menu(niche_kind):
    """Build a deterministic, unpriced sample menu for a visual sales concept."""
    groups = CONCEPT_MENUS.get(niche_kind, CONCEPT_MENUS["restaurant"])
    return [{"section": section, "name": name, "desc": "", "price": "", "is_illustrative": True}
            for section, names in groups for name in names]

def about_from_soup(soup):
    """Extract a source-authored business paragraph while rejecting contact details."""
    candidates = []
    for paragraph in soup.find_all("p"):
        value = " ".join(paragraph.get_text(" ", strip=True).split())
        if len(value) < 70 or len(value) > 700:
            continue
        if re.search(r"@|\b(?:tel|phone|call|address|directions)\b|\+?\d[\d(). -]{7,}", value, re.I):
            continue
        if re.search(r"\b\d{1,6}\s+\w+\s+(?:street|st|road|rd|avenue|ave|boulevard|blvd)\b", value, re.I):
            continue
        candidates.append(value)
    return max(candidates, key=len, default="")


def select_test_rows(rows, only_website="", limit=30):
    """Test/demo lead selector: exact URL matching, fail closed, always bounded."""
    candidates = [row for row in rows if row.get("Website")]
    if only_website:
        target = only_website.strip().rstrip("/").lower()
        matches = [row for row in candidates if row["Website"].strip().rstrip("/").lower() == target]
        if len(matches) != 1:
            raise ValueError(f"Target website must match exactly one row; found {len(matches)}")
        candidates = matches
    return candidates[:max(0, int(limit))]


def suppress_ambiguous_menu_prices(items):
    """Drop price claims when extraction repeats one price across most products."""
    rows = [dict(item) for item in (items or [])]
    prices = [str(row.get("price", "")).strip() for row in rows if str(row.get("price", "")).strip()]
    if len(prices) >= 3:
        counts = Counter(prices)
        value, count = counts.most_common(1)[0]
        if value and count >= 3 and count / len(prices) >= 0.6:
            for row in rows:
                if str(row.get("price", "")).strip():
                    row["price"] = ""
    return rows


def select_leads(rows, only_website="", done=None):
    """Select exact target URL; skip only leads already generated successfully."""
    completed = done if done is not None else {}
    candidates, seen = [], set()
    for row in rows:
        website = str(row.get("Website") or "").strip()
        if not website:
            continue
        normalized = website.rstrip("/").lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        candidates.append(row)
    if only_website:
        target = only_website.strip().rstrip("/").lower()
        matches = [row for row in candidates if row["Website"].strip().rstrip("/").lower() == target]
        if len(matches) != 1:
            raise ValueError(f"ONLY_WEBSITE must match exactly one lead; found {len(matches)} for {only_website}")
        completed.pop(matches[0]["Website"], None)
        return matches
    return [
        row for row in candidates
        if not (
            completed.get(row["Website"], {}).get("fetch_status") == "ok"
            and completed.get(row["Website"], {}).get("site_path")
            and completed.get(row["Website"], {}).get("review_status") != "failed"
        )
    ]

def menu_text(h):
    soup = BeautifulSoup(h, "html.parser")
    for node in soup(["script", "style", "nav", "footer", "header"]): node.decompose()
    lines = [line.strip() for line in soup.get_text("\n").split("\n") if line.strip()]
    items, section, pending, seen = [], "", None, set()

    def add(name, price):
        clean = re.sub(r"\s+", " ", name).strip(" .-–·$|")
        if 3 <= len(clean) <= 60 and len(re.findall(r"[A-Za-z]", clean)) >= 3 and not BAD.match(clean) and clean.lower() not in seen:
            seen.add(clean.lower())
            items.append({"section": section, "name": clean, "price": price, "desc": ""})

    def price_only(value):
        return bool(re.fullmatch(r"\$\s?\d+(?:\.\d{2})?(?:\s*(?:-|–|to|/)\s*\$\s?\d+(?:\.\d{2})?)*", value.strip(), re.I))

    for index, line in enumerate(lines):
        price_match = re.search(r"(\$\s?\d+(?:\.\d{2})?(?:\s*(?:-|–|to|/)\s*\$\s?\d+(?:\.\d{2})?)*)$", line, re.I)
        if price_only(line):
            if pending:
                add(pending, re.sub(r"\s+", "", line))
                pending = None
            continue
        if price_match:
            name = line[:price_match.start()].strip()
            prices = re.findall(r"\$\s?\d+(?:\.\d{2})?", price_match.group(1))
            if name:
                separator = " - " if re.search(r"\s*[-–]\s*\$", price_match.group(1)) else " / "
                add(name, separator.join(re.sub(r"\s+", "", price) for price in prices[:2]))
            elif pending:
                separator = " - " if re.search(r"\s*[-–]\s*\$", price_match.group(1)) else " / "
                add(pending, separator.join(re.sub(r"\s+", "", price) for price in prices[:2]))
                pending = None
            continue
        next_is_price = index + 1 < len(lines) and price_only(lines[index + 1])
        if next_is_price and 3 <= len(line) <= 60:
            pending = line
            continue
        if pending and len(line) > 20 and not re.search(r"[$\d@]|https?://", line):
            pending = None
        if not items and not pending and len(line) <= 30 and not re.search(r"[$\d@]|https?://", line):
            section = line.title()
        elif not pending and len(line) <= 60 and not re.search(r"[$\d@]|https?://", line):
            pending = line
    return items[:24] if len(items) >= 5 else []


def product_items_from_html(document):
    soup = BeautifulSoup(document or "", "html.parser")
    found = []
    def visit(node):
        if isinstance(node, list):
            for child in node: visit(child)
        elif isinstance(node, dict):
            kind = node.get("@type", [])
            kinds = kind if isinstance(kind, list) else [kind]
            if any(str(value).lower() == "product" for value in kinds):
                name = str(node.get("name") or "").strip()
                if name:
                    offers = node.get("offers") or {}
                    if isinstance(offers, list): offers = offers[0] if offers else {}
                    price = str(offers.get("price") or "").strip() if isinstance(offers, dict) else ""
                    currency = str(offers.get("priceCurrency") or "").strip() if isinstance(offers, dict) else ""
                    if price:
                        price = (currency + " " + price).strip()
                    if name.islower(): name = name.title()
                    found.append({"section": "", "name": name, "desc": str(node.get("description") or ""), "price": price})
            if "@graph" in node: visit(node["@graph"])
    for script in soup.find_all("script", type="application/ld+json"):
        try: visit(json.loads(script.string or script.get_text() or ""))
        except Exception: continue
    return found

def browser_menu_items(url):
    """Render JavaScript storefronts (notably Square Online) when plain HTTP has no product data."""
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            try:
                context = browser.new_context(
                    viewport={"width": 1280, "height": 900},
                    ignore_https_errors=True,
                    user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
                )
                page = context.new_page()
                response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                try:
                    page.wait_for_selector("a[href*='/product/']", timeout=12000)
                except Exception:
                    page.wait_for_timeout(2000)
                document = page.content()
                items = menu_text(document) or product_items_from_html(document)
                if not items:
                    cards = page.locator("a[href*='/product/']").evaluate_all(
                        """els => els.map(a => {
                            const card = a.closest('[class*="product"]') || a.parentElement || a;
                            return (card.innerText || a.innerText || '').trim();
                        })"""
                    )
                    extracted, seen = [], set()
                    price_pattern = re.compile(r"\$\s?\d+(?:\.\d{2})?(?:\s*(?:-|–|to|/)\s*\$\s?\d+(?:\.\d{2})?)*", re.I)
                    for card_text in cards:
                        lines = [" ".join(line.split()) for line in str(card_text).splitlines() if line.strip()]
                        price = ""
                        name = ""
                        for line in lines:
                            match = price_pattern.search(line)
                            if match and not price:
                                price = match.group(0).strip()
                                candidate = line[:match.start()].strip()
                                if candidate and len(re.findall(r"[A-Za-z]", candidate)) >= 3:
                                    name = candidate
                            elif not name and len(line) >= 3 and len(re.findall(r"[A-Za-z]", line)) >= 3 and not BAD.match(line):
                                name = line
                        if name and name.lower() not in seen:
                            seen.add(name.lower())
                            extracted.append({"section": "", "name": name, "desc": "", "price": price})
                    items = extracted[:24]
                if not items:
                    items = menu_text(page.locator("body").inner_text())
                status = response.status if response else "no-response"
                product_link_count = page.locator("a[href*='/product/']").count()
                print(f"Square menu browser: status={status}, product_links={product_link_count}, extracted={len(items)}")
                return items[:24]
            finally:
                browser.close()
    except Exception as exc:
        print(f"Square menu browser extraction unavailable: {str(exc)[:240]}")
        return []



def get_menu(soup, base):
    """Extract real menu items and prices from first-party HTML, structured data or text PDFs."""
    candidates = []
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        label = anchor.get_text(" ", strip=True)
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        signal = (href + " " + label).lower()
        if not re.search(r"menu|order|shop|store|product|online|toast|square|chownow|doordash|ubereats", signal):
            continue
        score = (5 if "menu" in signal else 0) + (4 if re.search(r"shop|store|product", signal) else 0) + (3 if re.search(r"order|online|toast|square|chownow|doordash|ubereats", signal) else 0)
        candidates.append((score, urljoin(base, href)))
    link = max(candidates, default=(0, None), key=lambda item: item[0])[1]
    if link:
        parsed_link = urlparse(link)
        if parsed_link.netloc.lower().endswith("square.site") and parsed_link.path in ("", "/"):
            link = urljoin(link, "/s/shop")

    items = product_items_from_html(str(soup))
    pages, source = [soup], "structured_data" if items else "none"
    if link:
        try:
            response = get(link)
            if getattr(response, "status_code", 200) < 400:
                text_items = menu_text(response.text)
                schema_items = product_items_from_html(response.text)
                if schema_items:
                    items, source = schema_items, "structured_data"
                elif text_items:
                    items, source = text_items, "text"
                pages.append(BeautifulSoup(response.text, "html.parser"))
        except Exception as exc:
            print(f"Menu page extraction skipped: {str(exc)[:160]}", flush=True)
        if not items and link and urlparse(link).netloc.lower().endswith("square.site"):
            rendered_items = browser_menu_items(link)
            if rendered_items:
                items, source = rendered_items, "browser"

    if not items:
        pdfs = list(dict.fromkeys(
            urljoin(base, anchor["href"])
            for page in pages for anchor in page.find_all("a", href=True)
            if anchor["href"].lower().split("?")[0].endswith(".pdf")
            and re.search(r"menu|food|drink", anchor.get_text(" ", strip=True) + " " + anchor["href"], re.I)
        ))
        for pdf_url in pdfs[:2]:
            data, _ = media.dl(pdf_url)
            if not data:
                continue
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(data))
                pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
                pdf_items = menu_text(pdf_text)
                if pdf_items:
                    items, source, link = pdf_items, "pdf_text", link or pdf_url
                    break
            except Exception as exc:
                print(f"Text PDF extraction unavailable: {str(exc)[:160]}", flush=True)
        if not items and pdfs:
            link = link or pdfs[0]
            source = "link"

    # Image-only/PDF-only menus remain linked for a prospect to inspect; never invent their prices.
    if not items and source == "none" and link:
        source = "link"
    return suppress_ambiguous_menu_prices(items), link, source

def hours_of(biz, text):
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    short_days = {"mo": "Monday", "mon": "Monday", "tu": "Tuesday", "tue": "Tuesday", "we": "Wednesday", "wed": "Wednesday", "th": "Thursday", "thu": "Thursday", "fr": "Friday", "fri": "Friday", "sa": "Saturday", "sat": "Saturday", "su": "Sunday", "sun": "Sunday"}

    def clock(value):
        match = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*([ap])?m?\.?\s*", value, re.I)
        if not match: return value.strip()
        hour, minute, suffix = int(match.group(1)), int(match.group(2) or 0), (match.group(3) or "").lower()
        if suffix:
            period = "AM" if suffix == "a" else "PM"
            hour = hour % 12 or 12
        else:
            period = "PM" if hour >= 12 else "AM"
            hour = hour % 12 or 12
        return f"{hour}{':' + str(minute).zfill(2) if minute else ''} {period}"

    def normalize_label(label):
        raw = re.sub(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun|Mo|Tu|We|Th|Fr|Sa|Su)\b", lambda match: short_days[match.group(1).lower()], label.strip(), flags=re.I)
        raw = re.sub(r"\s*(?:-|–|through|to)\s*", " to ", raw, flags=re.I)
        return " ".join(raw.split())

    def parse_rows(source):
        parsed = []
        pattern = re.compile(rf"({DAY}(?:\s*(?:-|–|to|through)\s*{DAY})?)\s*[:\-]?\s*(\d{{1,2}}(?::\d{{2}})?\s*[ap]?\.?m?\.?\s*(?:-|–|to)\s*\d{{1,2}}(?::\d{{2}})?\s*[ap]?\.?m?\.?)", re.I)
        for match in pattern.finditer(source or ""):
            label = normalize_label(match.group(1))
            times = re.split(r"\s*(?:-|–|to)\s*", match.group(2), maxsplit=1, flags=re.I)
            if len(times) != 2: continue
            parsed.append((label, f"{clock(times[0])} to {clock(times[1])}"))
        covered, result = set(), []
        for label, value in parsed:
            days = re.findall(r"Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday", label, re.I)
            days = [day.title() for day in days]
            if len(days) >= 2 and " to " in label.lower():
                first, last = day_names.index(days[0]), day_names.index(days[-1])
                expanded = set(day_names[first:last + 1] if first <= last else day_names[first:] + day_names[:last + 1])
            else:
                expanded = set(days)
            if expanded and expanded.intersection(covered): continue
            covered.update(expanded)
            result.append((label, value))
        return result

    visible = parse_rows(text)
    if len(visible) >= 2 and (len(visible) >= 3 or any(" to " in row[0].lower() for row in visible)):
        return visible[:7]
    schema = biz.get("openingHours") or []
    schema = [schema] if isinstance(schema, str) else schema
    schema_rows = parse_rows(" ".join(str(item) for item in schema))
    if len(schema_rows) >= 3 or any(" to " in row[0].lower() for row in schema_rows):
        return schema_rows[:7]
    return visible[:7] if len(visible) >= 3 else []


def address_of(biz, text, soup=None):
    value = biz.get("address") if isinstance(biz, dict) else None
    if isinstance(value, dict) and value.get("streetAddress"):
        parts = [value.get(key) for key in ("streetAddress", "addressLocality", "addressRegion", "postalCode")]
        return ", ".join(str(part) for part in parts if part), value.get("addressLocality", "")
    source = (soup.get_text(" ", strip=True) + " " if soup else "") + (text or "")
    pattern = re.compile(r"(\d{1,6}\s+(?:[A-Za-z0-9.'#-]+\s+){1,8}(?:Street|St|Avenue|Ave|Boulevard|Blvd|Road|Rd|Drive|Dr|Lane|Ln|Highway|Hwy|Pkwy|Way)\.?)\s*,?\s*([A-Za-z .]+?)\s*,?\s*([A-Z]{2})\s*(\d{5}(?:-\d{4})?)\b")
    match = pattern.search(source)
    if match:
        street, city, state, postal = match.groups()
        city = re.sub(r"\s+", " ", city).strip(" ,")
        return f"{street.strip()}, {city}, {state} {postal}", city
    return "", ""

def photos_of(soup, base, folder):
    c = []
    for m in soup.find_all("meta", attrs={"property": re.compile("og:image|twitter:image")}): c.append(m.get("content"))
    for i in soup.find_all(["img", "source"]):
        for k in ("src", "data-src", "data-lazy-src"):
            if i.get(k): c.append(i[k])
        if i.get("srcset"): c.append(i["srcset"].split(",")[-1].strip().split(" ")[0])
    c += re.findall(r"url\(['\"]?([^'\")]+)", str(soup)[:400000])
    urls = [urljoin(base, u) for u in dict.fromkeys(x for x in c if x) if not re.search(r"logo|icon|sprite|avatar|favicon|\.svg|\.gif|pixel|spacer", u, re.I) and re.search(r"\.(jpe?g|png|webp)|image", u, re.I)]
    good, hashes = [], []
    for u in urls[:20]:
        b, _ = media.dl(u); im = media.photo(b) if b else None
        if im is None: continue
        h = media.ahash(im)
        if any(sum(x != y for x, y in zip(h, o)) <= 5 for o in hashes): continue
        lb = media.label(im) if os.getenv("ENABLE_IMAGE_AI_LABELING") == "1" else ""; hashes.append(h)
        if lb not in ("graphic", "logo"): good.append((lb, im))
    pr = {"food": 0, "interior": 1, "exterior": 2, "drink": 3, "": 4, "people": 6}; good.sort(key=lambda x: (pr.get(x[0], 5), -x[1].width * x[1].height))
    ppl = [x for x in good if x[0] == "people"]; good = [x[1] for x in good if x[0] != "people"] + [x[1] for x in ppl[:1]]; out = []
    for n, im in enumerate(good[:8]): media.save(im, f"{folder}/img/p{n}.jpg"); out.append(f"img/p{n}.jpg")
    return out
def process(r, folder):
    u = r["Website"].strip(); resp = get(u); soup = BeautifulSoup(resp.text, "html.parser"); base = resp.url; text = soup.get_text("\n")
    structured = [item for item in (ld(soup) or []) if isinstance(item, dict)]
    biz = max(structured, key=lambda item: sum(bool(item.get(key)) for key in ("address", "openingHours", "telephone", "logo")), default={})
    os.makedirs(f"{folder}/img", exist_ok=True)
    name = r.get("Name") or biz.get("name") or (soup.title.get_text(" ", strip=True) if soup.title else "").split("|")[0].strip()
    meta = (soup.find("meta", attrs={"property": "og:description"}) or soup.find("meta", attrs={"name": "description"}) or {}).get("content", "").strip()
    about = meta if len(meta) >= 60 and not re.search(r"cookie|javascript", meta, re.I) else about_from_soup(soup)
    headings = [node.get_text(" ", strip=True) for node in soup.find_all(["h1", "h2", "h3"])]
    schema_types = []
    for node in structured:
        value = node.get("@type", [])
        schema_types.extend(value if isinstance(value, list) else [value])
    addr, city = address_of(biz, text, soup)
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    # Classify from public website identity, not menu extraction. This is a sales concept.
    niche_kind, q, classification = classify_business(name, title, about, headings, [], schema_types)
    items, menu_url, msrc = get_menu(soup, base)
    items = suppress_ambiguous_menu_prices(items)
    for item in items:
        item["is_illustrative"] = False
    if len(items) < 5:
        sample_items = concept_menu(niche_kind)
        existing_names = {str(item.get("name", "")).casefold() for item in items}
        for sample in sample_items:
            if len(items) >= 8:
                break
            if sample["name"].casefold() not in existing_names:
                items.append(sample)
                existing_names.add(sample["name"].casefold())
        msrc = "mixed" if any(not item.get("is_illustrative") for item in items) else "illustrative_concept"
    kind = {"cafe": "coffee", "fastfood": "grill"}.get(niche_kind, niche_kind)
    if os.getenv("DESIGN_MODE") == "library" and artdir.KEY: kind = library.classify(name, about, items, kind)
    lg = biz.get("logo"); lg = lg.get("url") if isinstance(lg, dict) else lg
    if not lg:
        lg = next((i["src"] for i in soup.find_all("img") if i.get("src") and re.search("logo", " ".join([*(i.get("class") or []), i.get("id") or "", i.get("alt") or "", i["src"]]), re.I)), None)
    logo = None
    if lg:
        b, _ = media.dl(urljoin(base, lg)); tone = media.logo(b, f"{folder}/img/logo.png") if b else None; logo = ("img/logo.png", tone) if tone else None
    ph = photos_of(soup, base, folder); own = len(ph); video = poster = None
    if media.PEX:
        for n, link in enumerate(media.pexels_photos(q, 8 - len(ph) if len(ph) < 8 else 0)):
            if len(ph) >= 6: break
            b, _ = media.dl(link); im = media.photo(b) if b else None
            if im: media.save(im, f"{folder}/img/s{n}.jpg"); ph.append(f"img/s{n}.jpg")
        video, poster = media.pexels_video(q) if os.getenv("ENABLE_PEXELS_VIDEO") == "1" else (None, None)
    seed = sum(map(ord, os.path.basename(folder))); lib = f"{OUT}/_stock/{kind}"
    if os.path.isdir(lib):
        pics = sorted(f for f in os.listdir(lib) if re.search(r"\.(jpe?g|png|webp)$", f, re.I)); vids = sorted(f for f in os.listdir(lib) if f.lower().endswith(".mp4"))
        for n in range(len(pics)):
            if len(ph) >= 6: break
            ph.append(f"/_stock/{kind}/{pics[(seed + n) % len(pics)]}")
        if vids and not video: video = f"/_stock/{kind}/{vids[seed % len(vids)]}"
    order = next((urljoin(base, a["href"]) for a in soup.find_all("a", href=True) if re.search(r"toasttab|doordash|ubereats|chownow|olo\.com|square\.site|clover\.com|order\.|/order", a["href"], re.I)), None)
    if order:
        parsed_order = urlparse(order)
        if parsed_order.netloc.lower().endswith("square.site") and parsed_order.path in ("", "/"):
            order = urljoin(order, "/s/shop")
    d = {"name": name, "slug": os.path.basename(folder), "phone": r.get("Phone") or biz.get("telephone", ""), "email": r.get("Email") or biz.get("email", ""), "address": addr, "city": city, "hours": hours_of(biz, text), "about": about, "logo": logo,
         "photos": ph, "video": video, "poster": poster, "menu": items, "menu_url": menu_url, "order_url": order, "ig": r.get("Instagram", ""), "fb": r.get("Facebook", ""), "web": u, "kind": kind, "niche": niche_kind, "classification": classification}
    if os.getenv("DESIGN_MODE") == "library" and artdir.KEY: html, info = library.make_site(d, OUT, d["slug"], kind, build3)
    elif os.getenv("AI_DESIGN") == "1" and provider_router.has_credentials("design"):
        html, info = artdir.make_site(d, OUT, d["slug"], artdir.pick(kind, USED), build3)
        if info["theme"] in artdir.DIRS: USED[info["theme"]] += 1
    else: html, info = build3(d)
    html = apply_concept_menu(html, d)
    open(f"{folder}/index.html", "w", encoding="utf-8").write(html)
    pts = (2 if own >= 4 else 1 if own >= 2 else 0) + (2 if len(items) >= 5 else 0) + (1 if addr else 0) + (1 if d["hours"] else 0) + (1 if logo else 0) + (1 if len(about) >= 60 else 0)
    d["grade"] = "A" if pts >= 6 else "B" if pts >= 4 else "C"; d["pts"] = pts
    flags = [x for x, bad in [("no own photos", own < 3), ("no menu", msrc in ("none", "link") and not items), ("no address", not addr), ("no logo", not logo)] if bad]
    return d, info, msrc, own, "ok" if not flags else "check: " + ", ".join(flags), html
def main(src):
    rows = list(csv.DictReader(open(src, encoding="utf-8-sig"))); done = {}
    if os.path.exists(RES):
        with open(RES, encoding="utf-8-sig", newline="") as handle:
            done = {r["Website"]: r for r in csv.DictReader(handle) if r.get("Website")}
    for r in done.values(): r["batch"] = r.get("batch") or "1"
    USED.update(r.get("theme") for r in done.values() if r.get("theme") in artdir.DIRS)
    n_b = max([int(r["batch"]) for r in done.values()] or [0]) + 1; batch = []
    # Failed QA previews may reuse their former slug when retried.
    used = {
        r.get("site_path") for r in done.values()
        if r.get("fetch_status") == "ok" and r.get("site_path")
        and r.get("review_status") != "failed"
    }
    candidates = select_leads(rows, os.getenv("ONLY_WEBSITE", ""), done)
    if not candidates:
        raise SystemExit("No unprocessed leads with a Website URL were found in this CSV.")
    for r in candidates[:int(os.getenv("MAX_PER_RUN", "30"))]:
        res = dict(r); name = r.get("Name") or r["Website"]; s = slug(name); k = 2; b0 = s
        while f"/{s}/" in used: s = f"{b0}-{k}"; k += 1
        used.add(f"/{s}/")
        try:
            d, info, msrc, own, qa, html = process(r, f"{OUT}/{s}"); perf, seo, iss, fix = audit(r["Website"], get(r["Website"]).text)
            res.update({"fetch_status": "ok", "template": d["kind"], "theme": info["theme"], "hero_style": info["hero"], "site_path": f"/{s}/", "site_url": f"{BASE}/{s}/" if BASE else "", "audit_perf": perf, "audit_seo": seo,
                        "audit_issues": " | ".join(iss), "improvements_made": " | ".join(fix + [("Premium branded website with source menu data" if msrc not in ("illustrative_concept", "link", "none") else "Premium branded website with clearly labelled illustrative menu")]), "menu_source": msrc, "menu_is_illustrative": any(item.get("is_illustrative") for item in d["menu"]), "menu_item_count": len(d["menu"]), "verified_menu_item_count": sum(not item.get("is_illustrative") for item in d["menu"]), "priced_menu_item_count": sum(bool(str(item.get("price") or "").strip()) and not item.get("is_illustrative") for item in d["menu"]), "menu_url": d.get("menu_url") or "", "own_photos": own, "logo_found": bool(d["logo"]), "address_found": bool(d["address"]), "qa_flag": qa, "ai_score": info.get("ai_score", ""), "ai_provider": info.get("ai_provider", ""), "ai_model": info.get("ai_model", ""), "template_id": info.get("template_id", ""), "template_status": info.get("template_status", ""), "pitch_grade": d["grade"], "pitch_points": d["pts"]})
        except Exception as ex: res.update({"fetch_status": f"failed: {str(ex)[:80]}", "qa_flag": "needs manual build"})
        res.update({"review_status": "pending", "email_status": "", "batch": str(n_b), "live_status": ""}); done[r["Website"]] = res; batch.append(res); print(name, res["fetch_status"], res.get("qa_flag")); time.sleep(2)
    allr = list(done.values()); cols = list(dict.fromkeys(c for r in allr for c in r)); d = os.path.dirname(RES) or "."; os.makedirs(d, exist_ok=True)
    with open(RES, "w", newline="", encoding="utf-8") as fh: w = csv.DictWriter(fh, fieldnames=cols, restval=""); w.writeheader(); w.writerows(allr)
    for b in sorted({r["batch"] for r in allr}, key=int):
        p = f"{d}/batch_{b}.csv"
        if not os.path.exists(p) or (batch and int(b) == n_b):
            with open(p, "w", newline="", encoding="utf-8") as fh: w = csv.DictWriter(fh, fieldnames=cols, restval=""); w.writeheader(); w.writerows([r for r in allr if r["batch"] == b])
if __name__ == "__main__": main(sys.argv[1])
