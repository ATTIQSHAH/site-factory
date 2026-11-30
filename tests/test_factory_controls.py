import unittest
from factory3 import select_leads, concept_menu, apply_concept_menu


class LeadTargetingTests(unittest.TestCase):
    def test_concept_menu_is_deterministic_unpriced_and_niche_appropriate(self):
        coffee = concept_menu("coffee")
        self.assertGreaterEqual(len(coffee), 5)
        self.assertTrue(all(item["is_illustrative"] and item["price"] == "" for item in coffee))
        self.assertTrue(any("Latte" in item["name"] or "Espresso" in item["name"] for item in coffee))
        self.assertEqual(coffee, concept_menu("coffee"))

    def test_existing_ai_menu_is_reused_instead_of_duplicated(self):
        names = ["Butter Croissant", "Pain au Chocolat", "Cinnamon Roll", "Sourdough Loaf", "Chocolate Layer Cake"]
        cards = "".join(f'<article class="menu-card"><h3>{name}</h3></article>' for name in names)
        html = f'<html><head></head><body><section class="menu"><div class="menu-cards">{cards}</div></section></body></html>'
        business = {"name": "Fluff Bake Bar", "menu": [{"name": name, "is_illustrative": True} for name in names]}
        result = apply_concept_menu(html, business)
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(result, "html.parser")
        self.assertEqual(len(soup.select("#menu")), 1)
        self.assertEqual(len(soup.select(".menu-card")), len(names))
        self.assertEqual(len(soup.select(".concept-menu-disclaimer")), 1)
        self.assertFalse(soup.select_one("#menu h2") and soup.select_one("#menu h2").get_text(strip=True) == "Sample menu")


    def test_verified_menu_keeps_source_prices_and_discloses_provenance(self):
        from bs4 import BeautifulSoup
        menu = [
            {"name": f"Verified item {i}", "price": f"$ {i + 3}.00", "is_illustrative": False}
            for i in range(5)
        ]
        html = "<html><head></head><body><h1>Test Cafe</h1><section id='menu'></section></body></html>"
        result = apply_concept_menu(html, {"name": "Test Cafe", "menu": menu})
        soup = BeautifulSoup(result, "html.parser")
        self.assertEqual(soup.select_one("#menu")["data-menu-provenance"], "verified")
        self.assertEqual(len(soup.select(".menu-card")), 5)
        self.assertEqual(len(soup.select(".menu-item-price-tag")), 5)
        self.assertEqual(len(soup.select(".menu-source-note")), 1)
        self.assertEqual(len(soup.select(".concept-menu-disclaimer")), 0)

    def test_missing_menu_wrapper_gets_responsive_grid_container(self):
        from bs4 import BeautifulSoup
        html = "<html><head></head><body><h1>Test Cafe</h1><main></main></body></html>"
        menu = [
            {"name": f"Verified item {i}", "price": f"$ {i + 3}.00", "is_illustrative": False}
            for i in range(6)
        ]
        result = apply_concept_menu(html, {"name": "Test Cafe", "menu": menu})
        soup = BeautifulSoup(result, "html.parser")
        grid = soup.select_one("#menu .menu-layout.menu-grid")
        self.assertIsNotNone(grid)
        self.assertEqual(len(grid.select(".menu-card")), 6)
        styles = " ".join(style.get_text(" ", strip=True) for style in soup.find_all("style"))
        self.assertIn("grid-template-columns:repeat(auto-fit", styles)
        self.assertIn("@media(max-width:600px)", styles)

    def test_existing_menu_provenance_note_is_reused_not_duplicated(self):
        from bs4 import BeautifulSoup
        html = (
            '<html><head></head><body><section id="menu">'
            '<p class="section-intro">Menu items and listed prices were found on the business public menu. '
            'Please confirm current availability with the business.</p>'
            '<div class="menu-groups"><div class="menu-layout"></div></div>'
            '</section></body></html>'
        )
        menu = [
            {"name": f"Verified item {i}", "price": f"$ {i + 3}.00", "is_illustrative": False}
            for i in range(5)
        ]
        result = apply_concept_menu(html, {"name": "Test Cafe", "menu": menu})
        soup = BeautifulSoup(result, "html.parser")
        notes = soup.select("#menu .menu-source-note, #menu .concept-menu-disclaimer")
        self.assertEqual(len(notes), 1)
        self.assertIn("section-intro", notes[0].get("class", []))
        self.assertIn("menu-source-note", notes[0].get("class", []))
        self.assertEqual(len(soup.select("#menu .menu-card")), 5)
        self.assertIn("Confirm current availability", notes[0].get_text(" ", strip=True))

    def test_existing_menu_grid_is_reused_without_duplicate_source_items(self):
        from bs4 import BeautifulSoup
        html = (
            '<html><head></head><body><section id="menu" class="menu-section">'
            '<div class="container"><div class="menu-grid">'
            '<div class="menu-card"><div class="menu-item-name">Cappuccino</div><div class="menu-item-price">$4.50</div></div>'
            '<div class="menu-card"><div class="menu-item-name">Flat White</div><div class="menu-item-price">$4.75</div></div>'
            '</div></div></section></body></html>'
        )
        menu = [
            {"name": "Cappuccino", "price": "$4.50", "is_illustrative": False},
            {"name": "Flat White", "price": "$4.75", "is_illustrative": False},
        ]
        result = apply_concept_menu(html, {"name": "Test Cafe", "menu": menu})
        soup = BeautifulSoup(result, "html.parser")
        self.assertEqual(len(soup.select("#menu .menu-card")), 2)
        self.assertEqual(len(soup.select("#menu .menu-grid")), 1)
        self.assertEqual(len(soup.select("#menu .menu-layout")), 0)
        self.assertEqual(len(soup.select(".menu-item-price-tag")), 0)
        self.assertEqual(
            [card.get("data-menu-item-provenance") for card in soup.select("#menu .menu-card")],
            ["verified", "verified"],
        )

    def test_mixed_menu_marks_sample_items_and_does_not_add_fake_prices(self):
        from bs4 import BeautifulSoup
        menu = [
            {"name": "Verified Cappuccino", "price": "$4.50", "is_illustrative": False},
            {"name": "Illustrative Latte", "price": "", "is_illustrative": True},
        ]
        html = "<html><head></head><body><h1>Test Cafe</h1><section id='menu'></section></body></html>"
        result = apply_concept_menu(html, {"name": "Test Cafe", "menu": menu})
        soup = BeautifulSoup(result, "html.parser")
        self.assertEqual(soup.select_one("#menu")["data-menu-provenance"], "mixed")
        self.assertEqual(len(soup.select(".menu-card")), 2)
        self.assertEqual(len(soup.select(".menu-item-price-tag")), 1)
        self.assertIn("illustrative", soup.select_one(".concept-menu-disclaimer").get_text(" ", strip=True).lower())

    def setUp(self):
        self.rows = [
            {"Name": "Copper Creek Restaurant", "Website": "https://coppercreek.example/"},
            {"Name": "Fluff Bake Bar", "Website": "https://fluffbakebar.com/"},
        ]

    def test_exact_target_is_selected_even_if_previously_processed(self):
        done = {"https://fluffbakebar.com/": {"fetch_status": "ok", "site_path": "/fluff-bake-bar/"}}
        selected = select_leads(self.rows, "https://fluffbakebar.com", done)
        self.assertEqual([row["Name"] for row in selected], ["Fluff Bake Bar"])
        self.assertNotIn("https://fluffbakebar.com/", done)

    def test_target_must_match_exactly_one_lead(self):
        with self.assertRaises(ValueError):
            select_leads(self.rows, "https://missing.example/")

    def test_normal_batch_skips_completed_leads(self):
        done = {"https://coppercreek.example/": {"fetch_status": "ok", "site_path": "/copper-creek/"}}
        selected = select_leads(self.rows, done=done)
        self.assertEqual([row["Name"] for row in selected], ["Fluff Bake Bar"])


if __name__ == "__main__":
    unittest.main()
