import hashlib
import re
import unittest
from pathlib import Path
import scripts.build as build

ROOT = Path(__file__).resolve().parents[1]

ALLOWED_RM = {
    "100",
    "200",
    "250",
    "300",
    "375",
    "400",
    "450",
    "500",
    "600",
    "800",
    "1000",
    "1100",
    "1169",
    "1198",
    "1200",
    "1236",
    "1298",
    "1500",
    "1800",
    "2500",
    "4556",
    "4849",
    "5000",
    "5001",
    "6000",
    "7000",
    "10000",
    "15000",
    "30000",
    "50000",
    "50400",
    "59220",
    "200000",
    "300000",
    "2618",
    "3720",
    "4000",
    "5504",
}

BANNED = ("wellbest", "spta", "siba", "gptp", "15 may", "48 months", "i-gps")


def article(html: str, scheme_id: str) -> str:
    match = re.search(
        rf'<article class="scheme" id="{scheme_id}"[\s\S]*?</article>',
        html,
    )
    if not match:
        raise AssertionError(f"missing article #{scheme_id}")
    return match.group(0)


class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build.build()
        cls.dist = ROOT / "dist"
        cls.home = (cls.dist / "index.html").read_text(encoding="utf-8")
        cls.about = (cls.dist / "about.html").read_text(encoding="utf-8")
        cls.not_found = (cls.dist / "404.html").read_text(encoding="utf-8")
        cls.site = build.load_json(ROOT / "data" / "site.json")
        cls.schemes = build.load_json(ROOT / "data" / "schemes.json")

    def test_pages_and_assets(self):
        for name in (
            "index.html",
            "about.html",
            "404.html",
            "style.css",
            "app.js",
            "robots.txt",
            "sitemap.xml",
            "CNAME",
            "social-card.png",
        ):
            self.assertTrue((self.dist / name).is_file(), name)
        self.assertEqual((self.dist / "CNAME").read_text(encoding="utf-8").strip(), "bantuan.sarawak.news")
        self.assertEqual((ROOT / "CNAME").read_text(encoding="utf-8").strip(), "bantuan.sarawak.news")
        card = (self.dist / "social-card.png").read_bytes()
        self.assertEqual(card[12:16], b"IHDR")
        self.assertEqual(int.from_bytes(card[16:20], "big"), 1200)
        self.assertEqual(int.from_bytes(card[20:24], "big"), 630)

    def test_nav_mark_icons_published(self):
        icons = ROOT / "site" / "icons"
        for mark_name in ("nav-mark-transparent.svg", "nav-mark-transparent-dark.svg"):
            published = self.dist / "icons" / mark_name
            source = icons / mark_name
            self.assertTrue(published.is_file(), mark_name)
            self.assertEqual(published.read_bytes(), source.read_bytes())
        for page in (self.home, self.about):
            self.assertIn('src="icons/nav-mark-transparent.svg"', page)
            self.assertIn('src="icons/nav-mark-transparent-dark.svg"', page)
            self.assertIn(f'<span class="brand-text">{self.site["title"]}</span>', page)
            self.assertIn('<span class="site-beta" aria-label="Beta">BETA</span>', page)
        self.assertIn(f'<span class="brand-text">{self.site["title"]}</span>', self.not_found)
        self.assertIn('<span class="site-beta" aria-label="Beta">BETA</span>', self.not_found)
        css = (self.dist / "style.css").read_text(encoding="utf-8")
        self.assertIn("white-space: nowrap", css)
        self.assertIn(".brand-mark", css)
        self.assertIn('html[data-theme="dark"] .brand-mark-dark', css)
        self.assertIn(".site-beta", css)

    def test_geist_font_is_self_hosted(self):
        source = ROOT / "site" / "fonts" / "Geist-Variable.woff2"
        license_source = ROOT / "site" / "fonts" / "OFL.txt"
        font = self.dist / "fonts" / "Geist-Variable.woff2"
        license_file = self.dist / "fonts" / "OFL.txt"
        self.assertTrue(source.is_file())
        self.assertEqual(font.read_bytes()[:4], b"wOF2")
        self.assertEqual(font.read_bytes(), source.read_bytes())
        self.assertGreater(font.stat().st_size, 1000)
        self.assertIn("SIL OPEN FONT LICENSE", license_file.read_text(encoding="utf-8"))
        self.assertEqual(license_file.read_text(encoding="utf-8"), license_source.read_text(encoding="utf-8"))
        css = (self.dist / "style.css").read_text(encoding="utf-8")
        self.assertNotIn("shadcn.io", css)
        face = re.search(r"@font-face \{([^}]+)\}", css).group(1)
        self.assertIn('font-family: "Geist"', face)
        self.assertIn('url("fonts/Geist-Variable.woff2")', face)
        self.assertIn("font-display: swap", face)
        self.assertIn("font-weight: 100 900", face)
        body = re.search(r"body \{([^}]+)\}", css).group(1)
        self.assertIn('"Geist"', body)
        self.assertIn("ui-sans-serif", body)
        self.assertIn("system-ui", body)
        self.assertIn("-apple-system", body)
        self.assertIn("sans-serif", body)

    def test_category_scroll_hint_does_not_cover_buttons(self):
        self.assertIn('data-category-scroll', self.home)
        self.assertIn('class="category-filter-hint category-filter-hint-end"', self.home)
        self.assertIn('class="category-filter-hint category-filter-hint-start"', self.home)
        filter_row = re.search(
            r'<section class="category-filter"[\s\S]*?</section>',
            self.home,
        ).group(0)
        self.assertNotIn("<svg", filter_row)
        self.assertEqual(filter_row.count("category-filter-count"), 8)
        self.assertEqual(
            filter_row.count('aria-hidden="true"'),
            filter_row.count("category-filter-count") + 2,
        )
        css = (self.dist / "style.css").read_text(encoding="utf-8")
        hint = re.search(r"\.category-filter-hint \{([^}]+)\}", css).group(1)
        self.assertIn("pointer-events: none", hint)
        self.assertIn("width: var(--category-fade);", hint)
        end = re.search(r"\.category-filter-hint-end \{([^}]+)\}", css).group(1)
        self.assertIn("var(--page)", end)
        self.assertIn("rgb(from var(--page) r g b / 0)", end)
        self.assertNotIn("color-mix", css)
        options = re.search(r"\.category-filter-options \{([^}]+)\}", css).group(1)
        self.assertIn("padding: 4px var(--category-fade) 6px 0;", options)
        self.assertIn("--category-fade: 48px;", css)
        script = (self.dist / "app.js").read_text(encoding="utf-8")
        self.assertIn("can-scroll-end", script)
        self.assertIn("can-scroll-start", script)

    def test_seo(self):
        for page, canonical in (
            (self.home, "https://bantuan.sarawak.news/"),
            (self.about, "https://bantuan.sarawak.news/about.html"),
        ):
            self.assertIn(f'<link rel="canonical" href="{canonical}"', page)
            self.assertIn('property="og:title"', page)
            self.assertIn('property="og:description"', page)
            card_hash = hashlib.sha256((ROOT / "site" / "social-card.png").read_bytes()).hexdigest()[:12]
            og_url = "https://bantuan.sarawak.news/social-card.png?v=" + card_hash
            self.assertIn(f'property="og:image" content="{og_url}"', page)
            self.assertIn(f'name="twitter:image" content="{og_url}"', page)
            self.assertIn('name="twitter:card" content="summary_large_image"', page)
            self.assertIn("<title>", page)
            self.assertIn('name="description"', page)
        self.assertIn(f"<title>{self.site['og_title']}</title>", self.home)
        self.assertIn(f"<h1>{self.site['tagline']}</h1>", self.home)
        self.assertIn(f'property="og:title" content="{self.site["og_title"]}"', self.home)
        self.assertIn(f"<title>{self.site['about_seo_title']}</title>", self.about)
        self.assertIn(self.site["about_lead"], self.about)
        self.assertIn("🫶", self.home)
        self.assertIn("Sitemap: https://bantuan.sarawak.news/sitemap.xml", (self.dist / "robots.txt").read_text())
        sitemap = (self.dist / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("https://bantuan.sarawak.news/", sitemap)
        self.assertIn("https://bantuan.sarawak.news/about.html", sitemap)
        self.assertNotIn("404.html", sitemap)
        self.assertEqual(sitemap.count("<url>"), 2)
        self.assertIn("<lastmod>", sitemap)
        self.assertNotIn("skas.html", sitemap)

    def test_404_page(self):
        self.assertTrue((self.dist / "404.html").is_file())
        self.assertIn("<h1>Page not found</h1>", self.not_found)
        self.assertIn(
            "The page you&#x27;re looking for doesn&#x27;t exist or has moved.",
            self.not_found,
        )
        self.assertIn('<meta name="robots" content="noindex" />', self.not_found)
        self.assertIn('href="/style.css"', self.not_found)
        self.assertIn('src="/app.js"', self.not_found)
        self.assertIn('src="/icons/nav-mark-transparent.svg"', self.not_found)
        self.assertIn('src="/icons/nav-mark-transparent-dark.svg"', self.not_found)
        self.assertIn('href="/about.html"', self.not_found)
        self.assertIn('class="not-found-home"><a href="/">Back to home</a>', self.not_found)
        self.assertIn('class="site-footer"', self.not_found)
        self.assertIn('class="bar"', self.not_found)
        ga = build.render_analytics_loader()
        self.assertIn(ga, self.not_found)
        self.assertEqual(self.not_found.count("data-sn-analytics-loader"), 1)
        self.assertNotIn("event(", self.not_found)
        self.assertNotIn("gtag('event'", self.not_found)
        self.assertNotIn("brief-about", self.home)
        self.assertNotIn("About this directory", self.home)
        self.assertIn('id="about-network"', self.about)
        network = self.about.split('id="about-network"', 1)[1].split("</ul>", 1)[0]
        self.assertIn('href="https://sarawak.news/"', network)
        self.assertIn('href="https://ai.sarawak.news/"', network)
        self.assertIn('href="https://events.sarawak.news/"', network)
        self.assertNotIn("about.html", network)
        self.assertNotIn(" · <a href=", network)
        self.assertNotIn("pcds2030", self.about.lower())

    def test_ga_script_production_gate_and_internal_cookie(self):
        ga = build.render_analytics_loader()
        self.assertIn(build.GA_MEASUREMENT_ID, ga)
        self.assertEqual(build.GA_MEASUREMENT_ID, "G-PYSEQGMJLC")
        self.assertIn("bantuan.sarawak.news", ga)
        self.assertIn("www.bantuan.sarawak.news", ga)
        self.assertEqual(build.GA_INTERNAL_COOKIE, "sn_internal")
        self.assertIn(build.GA_INTERNAL_COOKIE, ga)
        self.assertIn("ga_internal", ga)  # legacy honour
        self.assertIn(build.ANALYTICS_LOADER_ATTR, ga)
        self.assertIn("data-sn-analytics-loader", ga)
        self.assertIn("traffic_type", ga)
        self.assertIn("'internal'", ga)
        self.assertIn("/^1[`.)\\]]?$/.test(q.get('internal')||'')", ga)
        self.assertIn("get('internal')==='0'", ga)
        self.assertIn("max-age=", ga)
        self.assertIn(str(build.GA_INTERNAL_COOKIE_MAX_AGE), ga)
        # Host gate before loading gtag — no unconditional async loader tag.
        self.assertNotIn('<script async src="https://www.googletagmanager.com/gtag/js', ga)
        self.assertIn("googletagmanager.com/gtag/js?id=", ga)
        self.assertIn("H.indexOf(h)<0", ga)
        for page in (self.home, self.about, self.not_found):
            self.assertIn(ga, page)
            self.assertEqual(page.count("googletagmanager.com/gtag/js"), 1)
            self.assertEqual(page.count("data-sn-analytics-loader"), 1)

    def test_internal_query_accepts_one_trailing_stray(self):
        """Mirror the loader regex: 1, or 1 + one of ` . ) ]."""
        from urllib.parse import parse_qs

        loader = build.render_analytics_loader()
        self.assertIn("/^1[`.)\\]]?$/.test(q.get('internal')||'')", loader)
        pattern = re.compile(r"^1[`.)\]]?$")
        accept = ("1", "1`", "1.", "1)", "1]")
        reject = ("10", "1x", "1``", "2", "1 ", "", "11", "1[")
        for value in accept:
            self.assertTrue(pattern.fullmatch(value), value)
        for value in reject:
            self.assertIsNone(pattern.fullmatch(value), value)
        # URLSearchParams decoding used by the loader (?internal=1%60 → 1`).
        self.assertEqual(parse_qs("internal=1%60")["internal"][0], "1`")
        self.assertTrue(pattern.fullmatch(parse_qs("internal=1%60")["internal"][0]))
        self.assertTrue(pattern.fullmatch(parse_qs("internal=1.")["internal"][0]))
        self.assertIsNone(pattern.fullmatch(parse_qs("internal=10")["internal"][0]))

    def test_analytics_beacon_in_dist_when_token_configured(self):
        token = "bfba3801f65a489185b168a7446c7a62"
        self.assertEqual(build.CLOUDFLARE_WEB_ANALYTICS_TOKEN, token)
        self.assertIs(build.ANALYTICS_SPA, False)
        loader = build.render_analytics_loader()
        self.assertIn("bantuan.sarawak.news", loader)
        self.assertIn(build.GA_INTERNAL_COOKIE, loader)
        self.assertIn("ga_internal", loader)
        self.assertIn("H.indexOf(h)<0", loader)
        self.assertIn("static.cloudflareinsights.com/beacon.min.js", loader)
        self.assertIn("data-cf-beacon", loader)
        self.assertIn(token, loader)
        self.assertIn("spa:false", loader)
        # No unconditional script tag — host/cookie gate first.
        self.assertNotIn(
            '<script defer src="https://static.cloudflareinsights.com/beacon.min.js"',
            loader,
        )
        for page in (self.home, self.about, self.not_found):
            self.assertEqual(page.count("static.cloudflareinsights.com/beacon.min.js"), 1)
            self.assertEqual(page.count("data-cf-beacon"), 1)
            self.assertEqual(page.count("data-sn-analytics-loader"), 1)
            self.assertIn(loader, page)
            self.assertIn(token, page)

    def test_analytics_beacon_once_per_page(self):
        loader = build.render_analytics_loader()
        home = build.render_home(self.site, self.schemes)
        about = build.render_about(self.site)
        not_found = build.render_404(self.site)
        for page in (home, about, not_found):
            self.assertEqual(page.count("static.cloudflareinsights.com/beacon.min.js"), 1)
            self.assertEqual(page.count("data-cf-beacon"), 1)
            self.assertEqual(page.count("data-sn-analytics-loader"), 1)
            self.assertIn(loader, page)
            self.assertIn(build.GA_INTERNAL_COOKIE, page)
            self.assertIn("ga_internal", page)

    def test_every_scheme_is_labelled_and_linked(self):
        self.assertTrue(all(scheme["links"] for scheme in self.schemes))
        self.assertTrue(all(scheme["level"] in {"STATE", "FEDERAL"} for scheme in self.schemes))
        self.assertEqual(sum(len(scheme["links"]) for scheme in self.schemes), 23)
        self.assertTrue(all(len(scheme["links"]) == 1 for scheme in self.schemes))
        for scheme in self.schemes:
            card = article(self.home, scheme["id"])
            self.assertIn(f'data-level="{scheme["level"].lower()}"', card)
            self.assertNotIn("scheme-kicker", card)
            self.assertNotIn("scheme-short", card)
            self.assertNotIn(">State</span>", card)
            self.assertNotIn(">Federal</span>", card)
            self.assertIn(scheme["title"], card)
            self.assertIn('class="scheme-rank"', card)
            self.assertIn('class="scheme-head"', card)
            self.assertIn('class="scheme-body"', card)
            self.assertNotIn("scheme-title-row", card)
            self.assertLess(card.index('class="scheme-head"'), card.index('class="scheme-body"'))
            self.assertLess(card.index('class="scheme-rank"'), card.index("<h3>"))
            self.assertLess(card.index("<h3>"), card.index('class="scheme-body"'))
            self.assertLess(card.index('class="scheme-body"'), card.index('class="sources-title"'))
            self.assertIn('class="sources-title">Source</h4>', card)
            self.assertIn('class="sources"', card)
            for link in scheme["links"]:
                self.assertIn(link["url"], card)
            if scheme["amount_basis"] == "none":
                self.assertNotIn('class="amount-list"', card)
                for amount in scheme.get("amounts") or []:
                    self.assertNotIn(amount, card)
            else:
                many = " many" if len(scheme["amounts"]) > 1 else ""
                self.assertIn(f'class="amount-list{many}"', card)
                for amount in scheme["amounts"]:
                    self.assertIn(amount, card)
        federal = {
            "id": "sample",
            "level": "FEDERAL",
            "title": "Sample federal scheme",
            "amount_basis": "none",
            "unspecified": "None.",
            "paragraphs": ["A federal payment."],
            "links": [{"label": "Example", "url": "https://www.jkm.gov.my/"}],
        }
        shown = build.render_scheme(federal, show_level=True)
        self.assertIn('data-level="federal"', shown)
        self.assertIn('class="level level-federal"', shown)
        self.assertIn(">Federal</span>", shown)
        self.assertNotIn("scheme-short", shown)

    def test_groups_and_about(self):
        for group in self.site["groups"]:
            self.assertIn(f'id="{group["id"]}"', self.home)
            self.assertIn(group["title"], self.home)
            self.assertNotIn("intro", group)
            self.assertNotIn("links", group)
        for match in re.finditer(
            r'<header class="group-head">([\s\S]*?)</header>',
            self.home,
        ):
            self.assertNotRegex(match.group(1), r'<p[\s>]')
        self.assertNotIn("group-sources-title", self.home)
        self.assertNotIn("Pages checked for this group", self.home)
        self.assertNotIn("sources group-sources", self.home)
        self.assertNotIn(">my-Yayasan</a>", self.home)
        self.assertNotIn("Yayasan IPT", self.home)
        self.assertNotIn("Sri Pertiwi guidelines", self.home)
        self.assertNotIn("JWKS —", self.home)
        self.assertNotIn("JKMS —", self.home)
        self.assertNotIn(">KPWK</a>", self.home)
        self.assertIn('class="sources-title">Source</h4>', self.home)
        self.assertNotIn("Official pages", self.home)
        # Other news_view URLs stay banned. The electricity card cites the UKAS 2027 page Nazirul named.
        self.assertEqual(self.home.count("news_view"), 1)
        self.assertIn(
            "https://ukas.sarawak.gov.my/web/subpage/news_view/50555",
            article(self.home, "electricity"),
        )
        self.assertNotIn("announcement_view", self.home)
        self.assertNotIn("isarawakcare.sarawak.gov.my", self.home)
        self.assertNotIn("Bantuan-IPT-ENG.pdf", self.home)
        self.assertNotIn("article_view/0/380", self.home)
        self.assertNotIn("faq_view", self.home)
        self.assertNotIn("webpage_view/117", self.home)
        self.assertNotIn("sla_view/319/757", self.home)
        self.assertIn("sla_view/0/821/", article(self.home, "skas"))
        ftes = article(self.home, "ftes")
        self.assertIn(
            "https://meitd.sarawak.gov.my/web/subpage/webpage_view/156",
            ftes,
        )
        self.assertIn("Ministry of Education, Innovation and Talent Development", ftes)
        self.assertNotIn(">MEITD</a>", ftes)
        self.assertNotIn("meitd.sarawak.gov.my/web/subpage/news_view", self.home)
        self.assertNotIn("sarawakenergy.com/media-info/media-releases", self.home)
        self.assertNotRegex(self.home, r'href="https://hdc\.sarawak\.gov\.my/?"')
        self.assertIn("independent", self.about.casefold())
        self.assertNotRegex(self.about, r"(?i)checked on \d{1,2} [A-Za-z]+ \d{4}")
        self.assertIn("does not run", self.about)
        footer_bottom = (
            '<div class="site-footer-bottom">\n'
            '      <p>Built by <a class="site-footer-link site-footer-credit-link" href="https://hafiy.my" '
            'target="_blank" rel="noopener noreferrer">hafiy.my</a>, an independent publication. '
            "Not affiliated with the Sarawak Government.</p>"
        )
        self.assertEqual(self.home.count('<footer class="site-footer">'), 1)
        self.assertEqual(self.about.count('<footer class="site-footer">'), 1)
        self.assertIn('site-footer-main site-footer-main--column-stacks', self.home)
        self.assertIn('site-footer-categories site-footer-grid-categories', self.home)
        self.assertIn('site-footer-grid-brand-cell', self.home)
        self.assertIn('site-footer-grid-stack-left', self.home)
        self.assertIn('site-footer-grid-stack-right', self.home)
        self.assertIn('class="site-footer-grid-explore-divider"', self.home)
        self.assertIn('<h2>Hub</h2>', self.home)
        self.assertIn('aria-label="Hub"', self.home)
        self.assertIn('class="site-footer-categories-title">Categories</h2>', self.home)
        self.assertIn('<h2>Explore</h2>', self.home)
        self.assertIn(
            '<a class="site-footer-link" href="/" aria-current="page">Home</a>',
            self.home,
        )
        self.assertIn(
            '<a class="site-footer-link" href="about.html">About</a>',
            self.home,
        )
        self.assertIn(
            '<a class="site-footer-link" href="mailto:contact@sarawak.news">Contact</a>',
            self.home,
        )
        for fleet_href in (
            "https://sarawak.news/",
            "https://ai.sarawak.news/",
            "https://events.sarawak.news/",
        ):
            self.assertIn(f'<a class="site-footer-link" href="{fleet_href}">', self.home)
        self.assertNotIn(
            '<a class="site-footer-link" href="https://bantuan.sarawak.news/">',
            self.home,
        )
        # Restrained BETA beside Events in Hub fleet; not Sarawak/AI; self omitted.
        self.assertIn(
            '<a class="site-footer-link" href="https://events.sarawak.news/">'
            "Events</a>"
            '<span class="site-beta" aria-label="Beta">BETA</span>',
            self.home,
        )
        self.assertNotIn(
            'href="https://sarawak.news/">Sarawak</a>'
            '<span class="site-beta" aria-label="Beta">BETA</span>',
            self.home,
        )
        self.assertNotIn(
            'href="https://ai.sarawak.news/">AI</a>'
            '<span class="site-beta" aria-label="Beta">BETA</span>',
            self.home,
        )
        css = (self.dist / "style.css").read_text(encoding="utf-8")
        self.assertIn(".site-footer-fleet-nav .site-beta", css)
        self.assertNotIn("nofollow", self.home)
        self.assertIn(
            '<nav aria-label="Explore" class="site-footer-nav site-footer-grid-explore">',
            self.about,
        )
        self.assertIn('<a class="site-footer-link" href="/">Home</a>', self.about)
        self.assertIn(
            '<a class="site-footer-link" href="about.html" aria-current="page">About</a>',
            self.about,
        )
        self.assertIn(
            '<a class="site-footer-link" href="mailto:contact@sarawak.news">Contact</a>',
            self.about,
        )
        self.assertIn(footer_bottom, self.home)
        self.assertIn(footer_bottom, self.about)
        self.assertIn("official", self.about.casefold())

    def test_rejected_claims_stay_out(self):
        blob = (self.home + self.about).casefold()
        for phrase in BANNED:
            self.assertNotIn(phrase, blob)
        for scheme_id in ("rental", "hdras", "spektra-lite"):
            self.assertNotIn(f'id="{scheme_id}"', self.home)
        efs = article(self.home, "efs")
        self.assertIn("within 1 year", efs)
        self.assertIn("efs@sarawak.gov.my", efs)
        self.assertNotIn("1 January 2026", efs)
        self.assertNotIn("JPN", efs)
        skas = article(self.home, "skas")
        skas_amounts = re.search(r'<ul class="amount-list many">([\s\S]*?)</ul>', skas).group(1)
        self.assertIn("RM1,100", skas_amounts)
        self.assertIn("RM600", skas_amounts)
        self.assertIn("RM375", skas_amounts)
        self.assertNotIn("RM800", skas_amounts)
        self.assertNotIn("dedicated live page", skas.casefold())
        self.assertNotIn("10 March", skas)
        self.assertNotIn("25 May", skas)
        self.assertIn("10 November 2026", skas)
        self.assertIn('<ol class="scheme-copy">', skas)
        self.assertNotIn('class="amount-note"', skas)
        self.assertIn("Paid through S Pay Global for essential food.", skas)
        self.assertIn("single person with a disability", skas)
        self.assertNotIn("PWD", skas)
        electricity = article(self.home, "electricity")
        self.assertRegex(
            electricity,
            r'<ul class="amount-list">\s*<li>25% for domestic users',
        )
        self.assertIn('<ol class="scheme-copy">', electricity)
        self.assertNotIn("Use RM600", self.home)
        self.assertNotIn("state and federal", (self.home + self.about).casefold())
        self.assertNotIn("marked State", self.about)
        self.assertNotIn("older rates", self.about.casefold())
        self.assertNotIn("HDRAS", self.about)
        self.assertIn("25%", electricity)
        self.assertNotIn("not the SKAS payment", electricity)
        self.assertIn("716,000", electricity)
        self.assertNotIn("28 February 2027", electricity)
        self.assertNotIn("Tariff D", electricity)
        self.assertIn("IGPS", self.home)
        self.assertIn("selected courses", article(self.home, "ftes").casefold())

    def test_sras_ftes_and_sri_pertiwi_match_sources(self):
        sras = article(self.home, "sras")
        self.assertIn("RM200 a month, for up to 4 years", sras)
        self.assertIn("Aged 18 and above.", sras)
        self.assertIn("A single applicant&#x27;s own income must not be above RM5,504 a month.", sras)
        self.assertIn("A married applicant&#x27;s household income must not be above RM5,504 a month.", sras)
        self.assertIn("RM5,504 a month or below", sras)
        self.assertNotIn("is RM5,504", sras)
        self.assertIn("Public tenants and PPR tenants have priority if they are aged 60 or older, or OKU.", sras)
        self.assertIn("the home must not be owned by close family.", sras)
        self.assertIn("Students, public tenants and PPR tenants need status K.", sras)
        self.assertIn("Imbuhan Tetap Perumahan", sras)
        self.assertIn("no HDC rent arrears for 3 months", sras)
        self.assertIn("Students renew every year or semester.", sras)
        self.assertIn("Kuching, Sibu and Bintulu", sras)
        for item in re.findall(r"<li>(.*?)</li>", sras, flags=re.S):
            if "Imbuhan Tetap Perumahan" in item or item.startswith("Civil servants"):
                self.assertNotIn("status K", item)

        ftes = article(self.home, "ftes")
        amounts = re.search(r'<ul class="amount-list[^"]*">([\s\S]*?)</ul>', ftes).group(1)
        self.assertIn("Tuition fees waived", amounts)
        self.assertNotIn("RM15,000", amounts)
        self.assertNotIn("RM1,500", amounts)
        self.assertIn("status K", ftes)
        self.assertIn("First bachelor&#x27;s degree, full-time only. No diploma or foundation.", ftes)
        self.assertIn(
            "Stipend of RM15,000 a year if income per person is RM1,500 or below: "
            "RM5,000 accommodation, managed by the university, and RM10,000 living expenses through S Pay Global.",
            ftes,
        )

        pertiwi = article(self.home, "sri-pertiwi")
        self.assertIn("For first-time house buyers only (existing low-cost house owners may still buy).", pertiwi)
        self.assertIn("Only one Sri Pertiwi house per household at any one time.", pertiwi)
        self.assertNotIn('class="amount-list"', pertiwi)

    def test_published_directory_is_state_only(self):
        self.assertEqual(len(self.schemes), 23)
        self.assertTrue(all(scheme["level"] == "STATE" for scheme in self.schemes))
        updated = re.search(r'<p class="updated">(.*?)</p>', self.home).group(1)
        self.assertIn(">Last updated</span>", updated)
        self.assertIn(">WEDNESDAY, 30 DEC 2026</time>", updated)
        self.assertNotIn("Checked", updated)
        self.assertNotIn("schemes", updated.casefold())
        self.assertNotIn("updated-count", self.home)
        deck = re.search(r'<p class="brief-deck">(.*?)</p>', self.home).group(1)
        self.assertEqual(deck, self.site["description"])
        self.assertNotIn('data-level="federal"', self.home)
        self.assertNotIn("level-filter", self.home)
        self.assertNotIn("data-level-filter", self.home)
        self.assertIn('<p class="category-filter-title" id="category-filter-title">Browse by category</p>', self.home)
        self.assertIn('data-category-filter', self.home)
        self.assertNotIn('data-category-filter hidden', self.home)
        self.assertNotRegex(self.home, r'<section class="category-filter"[^>]*\shidden')
        self.assertIn('data-section-filter="all"', self.home)
        self.assertIn("Showing all 23 schemes", self.home)
        self.assertNotIn("jump-links", self.home)
        self.assertNotIn("Household, senior and single adult", self.home + self.about)
        household = next(group for group in self.site["groups"] if group["id"] == "household")
        self.assertEqual(household["id"], "household")
        self.assertEqual(household["title"], "Household")
        welfare = next(group for group in self.site["groups"] if group["id"] == "welfare")
        self.assertEqual(welfare["id"], "welfare")
        self.assertEqual(welfare["title"], "Welfare")
        self.assertIn('id="group-welfare">', self.home)
        self.assertIn(">Welfare</span></h2>", self.home)
        health = next(group for group in self.site["groups"] if group["id"] == "health")
        self.assertEqual(health["id"], "health")
        self.assertEqual(health["title"], "Senior Citizen")
        self.assertIn('id="health"', self.home)
        self.assertIn('id="group-health">', self.home)
        self.assertIn(">Senior Citizen</span></h2>", self.home)
        self.assertIn(
            'data-section-filter="health" data-filter-label="Senior Citizen"',
            self.home,
        )
        self.assertNotIn("Health and seniors", self.home + self.about)
        self.assertNotIn("M3.5 11 12 3.2 20.5 11", self.home)
        self.assertNotIn("M1.2 12 7.9 4.4 12 12 16.1 4.4 22.8 12", self.home)
        self.assertEqual(self.home.count('class="group-icon"'), len(self.site["groups"]))
        self.assertEqual(self.home.count('class="group-icon-tile"'), len(self.site["groups"]))
        brief = self.home.split('<header class="brief">', 1)[1].split("</header>", 1)[0]
        net_end = brief.index("<h1>")
        net = brief[:net_end]
        self.assertIn('<svg class="brief-net"', net)
        self.assertIn('role="presentation"', net)
        self.assertIn('aria-hidden="true"', net)
        self.assertNotIn("<text", net)
        self.assertNotIn("<title", net)
        self.assertNotIn("<a ", net)
        self.assertNotIn("href=", net)
        self.assertGreaterEqual(net.count("<line "), 8)
        self.assertNotIn("brief-net", self.about)
        css_source = (self.dist / "style.css").read_text(encoding="utf-8")
        net_css = re.search(r"\.brief-net \{([^}]+)\}", css_source).group(1)
        self.assertIn("pointer-events: none;", net_css)
        self.assertIn("position: absolute;", net_css)
        self.assertNotIn("animation", net_css)
        dark_net_tile = re.search(
            r'html\[data-theme="dark"\] \.brief-net-tile \{([^}]+)\}',
            css_source,
        ).group(1)
        self.assertIn("rgba(247, 201, 72, 0.08)", dark_net_tile)
        self.assertIn("rgba(247, 201, 72, 0.26)", dark_net_tile)
        self.assertNotIn("group-icon", self.about)
        self.assertNotIn("phosphoricons.com", self.home)
        self.assertNotIn("unpkg.com", self.home)
        filter_row = re.search(
            r'<section class="category-filter"[\s\S]*?</section>',
            self.home,
        ).group(0)
        self.assertNotIn("<svg", filter_row)
        self.assertNotIn("group-icon", filter_row)
        for icon_name in (
            "basket",
            "graduation-cap",
            "house",
            "heartbeat",
            "baby",
            "storefront",
            "hand-heart",
        ):
            self.assertEqual(net.count(f'data-icon="{icon_name}"'), 1)
        icon_names = {
            "household": "basket",
            "student": "graduation-cap",
            "housing": "house",
            "health": "heartbeat",
            "baby": "baby",
            "business": "storefront",
            "welfare": "hand-heart",
        }
        icon_markers = {
            "basket": "M232,88,216.93,201.06A8,8,0,0,1,209,208H47",
            "graduation-cap": "M251.76,88.94l-120-64",
            "house": "M219.31,108.68l-80-80",
            "heartbeat": "M72,144H32a8,8,0,0,1,0-16H67.72",
            "baby": "M92,140a12,12,0,1,1,12-12A12,12,0,0,1,92,140",
            "storefront": "M231.69,93.81,217.35,43.6",
            "hand-heart": "M230.33,141.06a24.34,24.34,0,0,0-18.61-4.77",
        }
        icons = []
        for group in self.site["groups"]:
            count = sum(scheme["group"] == group["id"] for scheme in self.schemes)
            self.assertGreater(count, 0)
            self.assertIn(
                f'data-section-filter="{group["id"]}" data-filter-label="{group["title"]}"',
                self.home,
            )
            self.assertIn(
                f'{group["title"]} <span class="category-filter-count" aria-hidden="true">{count}</span>',
                self.home,
            )
            heading = re.search(
                rf'<h2 id="group-{group["id"]}">(<span class="group-icon-tile"><svg class="group-icon"[\s\S]*?</svg></span>)<span>{re.escape(group["title"])}</span></h2>',
                self.home,
            )
            self.assertIsNotNone(heading, group["id"])
            icon = heading.group(1)
            name = icon_names[group["id"]]
            self.assertIn(f'data-icon="{name}"', icon)
            self.assertIn(icon_markers[name], icon)
            self.assertEqual(icon.count('opacity="0.2"'), 1)
            self.assertEqual(icon.count('class="group-icon-fill"'), 1)
            self.assertIn('aria-hidden="true"', icon)
            self.assertIn('fill="currentColor"', icon)
            self.assertIn('viewBox="0 0 256 256"', icon)
            self.assertIn('width="24"', icon)
            self.assertIn('height="24"', icon)
            self.assertNotIn("<img", icon)
            self.assertNotIn("href=", icon)
            self.assertNotIn("http", icon)
            icons.append(icon)
        self.assertEqual(len(icons), len(set(icons)))
        removed = {
            "ppr": "PPR",
            "nextgen": "Youth Agropreneur NextGen 2026",
            "budi": "BUDI Agri-Komoditi",
            "bwe": "Bantuan Warga Emas (BWE)",
            "bkk-child": "Bantuan Kanak-Kanak (BKK)",
            "epoku": "Elaun Pekerja Orang Kurang Upaya (EPOKU)",
            "btb": "Bantuan Orang Kurang Upaya Tidak Berupaya Bekerja (BTB)",
            "bpt": "Bantuan Penjagaan (BPT)",
            "bap": "Bantuan Anak Pelihara (BAP)",
            "bencana": "Bencana / Tabung Bantuan Segera",
        }
        backlog = (ROOT / "docs" / "federal-assistance-backlog.md").read_text(encoding="utf-8")
        for scheme_id, title in removed.items():
            self.assertNotIn(f'id="{scheme_id}"', self.home)
            self.assertIn(title, backlog)
            self.assertIn(f'"id": "{scheme_id}"', backlog)
        css = (self.dist / "style.css").read_text(encoding="utf-8")
        tile = re.search(r"\.group-icon-tile \{([^}]+)\}", css).group(1)
        self.assertIn("width: 36px;", tile)
        self.assertIn("height: 36px;", tile)
        self.assertIn("border-radius: 8px;", tile)
        self.assertIn("background: var(--group-icon-tile);", tile)
        self.assertIn("border: 1px solid var(--group-icon-border);", tile)
        self.assertIn("color: var(--ink);", tile)
        fill = re.search(r"\.group-icon-fill \{([^}]+)\}", css).group(1)
        self.assertIn("fill: var(--sarawak-yellow);", fill)
        self.assertIn("opacity: 1;", fill)
        dark_tile = re.search(r'html\[data-theme="dark"\] \.group-icon-tile \{([^}]+)\}', css).group(1)
        self.assertIn("color: var(--sarawak-yellow);", dark_tile)
        dark_fill = re.search(r'html\[data-theme="dark"\] \.group-icon-fill \{([^}]+)\}', css).group(1)
        self.assertIn("opacity: 0.28;", dark_fill)
        self.assertIn("--group-icon-tile: #fff6d2;", css)
        dark = re.search(r'html\[data-theme="dark"\] \{([^}]+)\}', css).group(1)
        self.assertIn("--group-icon-tile: rgba(247, 201, 72, 0.12);", dark)
        self.assertIn("--group-icon-border: rgba(247, 201, 72, 0.55);", dark)
        dark_active = re.search(
            r'html\[data-theme="dark"\] \.category-filter-button\.is-active \{([^}]+)\}',
            css,
        ).group(1)
        self.assertIn("border-color: var(--sarawak-yellow);", dark_active)
        self.assertNotIn("level-filter", css)
        self.assertNotIn("jump-links", css)
        button = re.search(r"\.category-filter-button \{([^}]+)\}", css).group(1)
        self.assertIn("padding: 5px 6px;", button)
        self.assertIn("font-size: 9px;", button)
        self.assertIn("border-radius: 6px;", button)
        self.assertIn("line-height: 1.4;", button)
        page_amount = re.search(
            r'\.scheme\[data-amount-basis="page"\] \.amount-list li \{([^}]+)\}',
            css,
        ).group(1)
        self.assertIn("font-size: 16px;", page_amount)
        source_title = re.search(r"\.sources-title \{([^}]+)\}", css).group(1)
        self.assertIn("max-width: 100%;", source_title)
        self.assertIn("background: var(--sarawak-yellow);", source_title)
        self.assertIn("color: var(--sarawak-black);", source_title)
        self.assertIn("text-transform: uppercase;", source_title)
        self.assertIn("font-size: 12px;", source_title)
        source_link = re.search(r"\.sources a,[\s\S]*?font-size: ([0-9]+px);", css).group(1)
        self.assertEqual(source_link, "12px")
        self.assertIn("font-weight: 900;", source_title)
        self.assertIn("padding: 2px 6px;", source_title)
        title = re.findall(r"\.scheme-head > h3 \{([^}]+)\}", css)[-1]
        self.assertIn("background: transparent;", title)
        self.assertIn("color: #fff;", title)
        self.assertIn("font-size: 16px;", title)
        self.assertIn("font-weight: 700;", title)
        self.assertIn("letter-spacing: 0;", title)
        self.assertNotIn("letter-spacing: -.02em;", title)
        self.assertNotIn("text-transform", title)
        self.assertNotIn("scheme-title-row", css)
        scheme_head = re.search(r"(?:^|\n)\.scheme-head \{([^}]+)\}", css).group(1)
        self.assertIn("display: flex;", scheme_head)
        self.assertIn("gap: 0;", scheme_head)
        self.assertNotIn("gap: 0.5em;", scheme_head)
        rank_block = re.search(r"\.scheme-rank \{([^}]+)\}", css).group(1)
        self.assertNotIn("margin-right:", rank_block)
        self.assertIn("background: var(--sarawak-black);", scheme_head)
        self.assertIn(".scheme-rank {", css)
        rank = re.search(r"\.scheme-rank \{([^}]+)\}", css).group(1)
        self.assertIn("font-size: 16px;", rank)
        self.assertNotIn("width: 28px;", rank)
        self.assertNotIn(".scheme:has(.scheme-rank)", css)
        scheme_card = re.search(r"\.scheme \{([^}]+)\}", css).group(1)
        self.assertIn("padding: 0;", scheme_card)
        self.assertIn("overflow: hidden;", scheme_card)
        scheme_body = re.search(r"\.scheme-body \{([^}]+)\}", css).group(1)
        self.assertIn("padding: 16px 16px 12px;", scheme_body)
        self.assertIn('content: "•";', css)
        self.assertIn(".amount-list li::before", css)
        rank_after = re.search(r"\.scheme-rank::after \{([^}]+)\}", css).group(1)
        self.assertIn("\\00a0", rank_after)
        self.assertNotIn("·", rank_after)
        options = re.search(r"\.category-filter-options \{([^}]+)\}", css).group(1)
        self.assertIn("gap: 3px;", options)
        script = (self.dist / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("data-level-filter", script)
        self.assertNotIn("levelFilter", script)
        self.assertIn("data-category-filter", script)
        self.assertIn("Showing all ${visibleCount} schemes", script)

    def test_scheme_ranks_reset_per_category(self):
        household = article(self.home, "skas")
        electricity = article(self.home, "electricity")
        bkk = article(self.home, "bkk-ipt")
        self.assertIn('class="scheme-rank" aria-label="Item 1 in Household">1</span>', household)
        self.assertIn('class="scheme-rank" aria-label="Item 2 in Household">2</span>', electricity)
        self.assertIn('class="scheme-rank" aria-label="Item 1 in Students">1</span>', bkk)
        self.assertIn("https://myys.yayasansarawak.org.my/", bkk)
        self.assertNotIn("bantuan-pelajar-ke-ipt2", bkk)
        self.assertEqual(bkk.count("<li><a "), 1)
        laptop = article(self.home, "laptop")
        self.assertIn('<ol class="scheme-copy">', laptop)
        self.assertIn("A laptop is given in kind.", laptop)
        self.assertIn(
            "For a first-year diploma or bachelor student. Family income per person must be RM1,500 or below.",
            laptop,
        )
        self.assertNotIn("The page does not state a cash amount.", laptop)
        self.assertNotIn('class="unspecified"', laptop)
        self.assertIn("https://myys.yayasansarawak.org.my/", laptop)
        self.assertNotIn("bantuan-pelajar-ke-ipt2", laptop)
        self.assertEqual(laptop.count("<li><a "), 1)
        books = article(self.home, "book-voucher")
        self.assertIn("https://myys.yayasansarawak.org.my/", books)
        self.assertNotIn("bantuan-pelajar-ke-ipt2", books)
        self.assertEqual(books.count("<li><a "), 1)
        self.assertNotIn('id="school-uniform"', self.home)
        self.assertNotIn("School Uniform Assistance Programme", self.home)
        transport = article(self.home, "school-transport")
        self.assertIn("RM3,720", transport)
        self.assertIn('<ol class="scheme-copy">', transport)
        self.assertNotIn('class="amount-list"', transport)
        self.assertNotIn('class="unspecified"', transport)
        federal = {
            "id": "sample",
            "level": "FEDERAL",
            "title": "Sample federal scheme",
            "amount_basis": "none",
            "unspecified": "None.",
            "paragraphs": ["A federal payment."],
            "links": [{"label": "Example", "url": "https://www.jkm.gov.my/"}],
        }
        shown = build.render_scheme(federal, show_level=True)
        self.assertNotIn("scheme-rank", shown)

    def test_ringgit_figures_are_on_the_allowlist(self):
        found = {value.replace(",", "") for value in re.findall(r"RM\s*([0-9][0-9,]*)", self.home + self.about)}
        self.assertTrue(found)
        self.assertEqual(found - ALLOWED_RM, set())

    def test_one_source_full_agency_name_and_due_label(self):
        labels = {
            "skas": "Service Sarawak",
            "electricity": "Unit Komunikasi Awam Sarawak",
            "bkk-ipt": "Yayasan Sarawak",
            "laptop": "Yayasan Sarawak",
            "book-voucher": "Yayasan Sarawak",
            "igps": "Yayasan Sarawak",
            "ipt-entry": "Yayasan Sarawak",
            "ftes": "Ministry of Education, Innovation and Talent Development",
            "school-transport": "Yayasan Sarawak",
            "hdas": "Housing Development Corporation",
            "sras": "Housing Development Corporation",
            "spektra-permata": "Housing Development Corporation",
            "sri-pertiwi": "Ministry of Urban Development and Natural Resources",
            "schb": "Service Sarawak",
            "kgc": "Service Sarawak",
            "bik": "Service Sarawak",
            "bib": "Kementerian Pembangunan Wanita, Kanak-Kanak dan Kesejahteraan Komuniti",
            "efs": "Kementerian Pembangunan Wanita, Kanak-Kanak dan Kesejahteraan Komuniti",
            "kirwas": "Jabatan Wanita dan Keluarga Sarawak",
            "smcs": "Service Sarawak",
            "geran-pelancaran": "Jabatan Kebajikan Masyarakat Sarawak",
            "ba": "Jabatan Kebajikan Masyarakat Sarawak",
            "bbb": "Jabatan Kebajikan Masyarakat Sarawak",
        }
        self.assertEqual({scheme["id"] for scheme in self.schemes}, set(labels))
        for scheme in self.schemes:
            card = article(self.home, scheme["id"])
            self.assertEqual(len(scheme["links"]), 1)
            self.assertEqual(scheme["links"][0]["label"], labels[scheme["id"]])
            self.assertEqual(card.count("<li><a "), 1)
            self.assertIn(f'>{labels[scheme["id"]]}</a>', card)
        self.assertNotIn("sla_view/211/846", self.home)
        self.assertNotIn("sla_view/211/729", self.home)
        self.assertIn("https://kpwk.sarawak.gov.my/web/subpage/webpage_view/100", article(self.home, "efs"))
        self.assertIn("https://kpwk.sarawak.gov.my/web/subpage/webpage_view/100", article(self.home, "bib"))
        self.assertIn("https://jwks.sarawak.gov.my/web/subpage/webpage_view/182", article(self.home, "kirwas"))
        self.assertIn("https://myys.yayasansarawak.org.my/", article(self.home, "bkk-ipt"))
        self.assertIn("https://yayasansarawak.org.my/en/bantuan-pelajar-ke-ipt2/", article(self.home, "school-transport"))

        due_cards = {
            "skas": ["10 November 2026", "mid-December 2026"],
            "bkk-ipt": ["30 October 2026"],
            "laptop": ["30 October 2026"],
            "book-voucher": ["30 October 2026"],
            "bib": ["10–31 December 2026", "1 January 2027", "9 December 2026"],
        }
        for scheme_id, phrases in due_cards.items():
            card = article(self.home, scheme_id)
            for phrase in phrases:
                pill = f'<span class="due-date">{phrase}</span>'
                self.assertIn(pill, card)
                self.assertEqual(card.count(phrase), 1)
            self.assertIn('<ol class="scheme-copy">', card)
            self.assertLess(card.index("<li>"), card.index('class="due-date"'))
        skas = article(self.home, "skas")
        self.assertIn("The current phase is the payment on <span class=\"due-date\">10 November 2026</span>", skas)
        self.assertNotIn("10 March", skas)
        electricity = article(self.home, "electricity")
        self.assertIn("January to December 2027", electricity)
        self.assertIn("The current phase is the discount", electricity)
        self.assertNotIn('class="due-date"', electricity)
        self.assertIn(
            "https://ukas.sarawak.gov.my/web/subpage/news_view/50555",
            electricity,
        )
        self.assertNotIn("sarawakenergy.com", electricity)
        books = article(self.home, "book-voucher")
        self.assertIn("Book Voucher Programme Phase 2, 2026", books)
        self.assertIn("RM1,500", books)
        self.assertNotIn("No income cap", books)
        laptop = article(self.home, "laptop")
        self.assertIn("Free Laptop Programme Phase 2, 2026", laptop)
        self.assertNotIn('class="due-date"', article(self.home, "igps"))
        self.assertNotIn('class="due-date"', article(self.home, "ba"))

        css = (self.dist / "style.css").read_text(encoding="utf-8")
        due = re.search(r"\.due-date \{([^}]+)\}", css).group(1)
        self.assertIn("display: inline;", due)
        self.assertIn("background: #d22630;", due)
        self.assertIn("color: #fff;", due)
        self.assertIn("font-size: inherit;", due)
        self.assertIn("font-weight: inherit;", due)

        with self.assertRaises(SystemExit):
            build.check_scheme_source(
                {
                    "id": "two-links",
                    "links": [
                        {"label": "One", "url": "https://www.jkm.gov.my/"},
                        {"label": "Two", "url": "https://www.jkm.gov.my/"},
                    ],
                    "paragraphs": ["A line."],
                }
            )
        with self.assertRaises(SystemExit):
            build.check_scheme_source(
                {
                    "id": "html-due",
                    "links": [{"label": "One", "url": "https://www.jkm.gov.my/"}],
                    "paragraphs": ["Closes <b>soon</b>."],
                    "due": "<b>soon</b>",
                }
            )
        with self.assertRaises(SystemExit):
            build.check_scheme_source(
                {
                    "id": "missing-due",
                    "links": [{"label": "One", "url": "https://www.jkm.gov.my/"}],
                    "paragraphs": ["No date here."],
                    "due": "30 October 2026",
                }
            )


if __name__ == "__main__":
    unittest.main()
