"""The release site: films embedded only when present, preview kept apart, no broken links."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from docs import make_site

DOCS = Path(make_site.__file__).resolve().parent
# Older than the preview, so the preview may show next to them.
RELEASES = [
    dict(tag="v0.0.2", title="GRIN 0.0.2", date="2026-02-01T00:00:00Z", windows=True,
         en=["One", "Two"], pt=["Um", "Dois"]),
    dict(tag="v0.0.1", title="GRIN 0.0.1", date="2026-01-01T00:00:00Z", windows=False,
         en=["Three", "Four"], pt=["Três", "Quatro"]),
]


class Page(HTMLParser):
    """Collects links, ids, videos and which section each video sits in."""

    def __init__(self, html):
        super().__init__()
        self.links, self.ids, self.videos, self.lang = [], set(), [], None
        self.sections = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "section":
            self.sections.append(a.get("id"))
        for key in ("href", "src", "poster"):
            if key in a and not (tag == "link" and a.get("rel") == "icon"):
                self.links.append((tag, key, a[key], tuple(self.sections)))
        if tag == "video":
            self.videos.append(dict(a, section=tuple(self.sections)))

    def handle_endtag(self, tag):
        if tag == "section" and self.sections:
            self.sections.pop()


def build(media=(), releases=RELEASES):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "releases.json").write_text(json.dumps(releases), "utf8")
        (root / "media").mkdir()
        for name in media:
            (root / "media" / name).write_bytes(b"")
        pages = make_site.build(root)
    return {name: Page(html) for name, html in pages.items()}, pages


def films(page, tag):
    return [v for v in page.videos if f"grin-{tag}-" in v["src"]]


class ReleaseFilmTests(unittest.TestCase):
    def test_film_with_poster(self):
        parsed, _ = build(["grin-v0.0.2-en.mp4", "grin-v0.0.2-en.jpg"])
        [video] = films(parsed["index"], "v0.0.2")
        self.assertEqual(video["src"], "media/grin-v0.0.2-en.mp4")
        self.assertEqual(video["poster"], "media/grin-v0.0.2-en.jpg")
        self.assertEqual(video["section"], ("releases",))
        self.assertEqual(films(parsed["pt"], "v0.0.2"), [])

    def test_film_without_poster(self):
        parsed, _ = build(["grin-v0.0.1-pt.mp4"])
        [video] = films(parsed["pt"], "v0.0.1")
        self.assertNotIn("poster", video)
        self.assertEqual(films(parsed["index"], "v0.0.1"), [])

    def test_poster_alone_is_not_a_film(self):
        parsed, _ = build(["grin-v0.0.2-en.jpg"])
        self.assertEqual(films(parsed["index"], "v0.0.2"), [])

    def test_films_never_play_on_their_own(self):
        names = [f"grin-{t}-{l}.{e}" for t in ("v0.0.2", "v0.0.1", make_site.PREVIEW["tag"])
                 for l in ("en", "pt") for e in ("mp4", "jpg")]
        parsed, pages = build(names)
        for name, page in parsed.items():
            self.assertEqual(len(page.videos), 4)  # hero, preview and two releases
            for video in page.videos:
                self.assertNotIn("autoplay", video)
                self.assertNotIn("loop", video)
                self.assertIn("controls", video)
                self.assertEqual(video["preload"], "none")
                self.assertTrue(video["aria-label"].strip())
            self.assertNotIn("autoplay", pages[name].lower())


class PreviewTests(unittest.TestCase):
    tag = make_site.PREVIEW["tag"]

    def test_hidden_without_its_film(self):
        parsed, pages = build(["grin-v0.0.2-en.mp4"])
        for name, page in parsed.items():
            self.assertNotIn("preview", page.ids)
            self.assertNotIn("#preview", [link[2] for link in page.links])
            self.assertNotIn(self.tag, pages[name])

    def test_separate_from_releases_and_never_a_download(self):
        parsed, pages = build([f"grin-{self.tag}-en.mp4", f"grin-{self.tag}-en.jpg",
                               f"grin-{self.tag}-pt.mp4"])
        for name, page in parsed.items():
            [video] = films(page, self.tag)
            self.assertEqual(video["section"], ("preview",))
            self.assertIn("#preview", [link[2] for link in page.links])
            html = pages[name]
            self.assertLess(html.index('id="preview"'), html.index('id="releases"'))
            for _, _, url, _ in page.links:
                if self.tag in url:
                    self.assertTrue(url.startswith("media/"), url)
            self.assertNotRegex(html, rf"(releases/(tag|download)|archive/refs/tags)/{re.escape(self.tag)}")
        self.assertNotIn("poster", films(parsed["pt"], self.tag)[0])
        self.assertIn("Not released", pages["index"])
        self.assertIn("Ainda não lançado", pages["pt"])

    def test_dropped_once_its_version_is_released(self):
        major, minor, patch = make_site.version(self.tag)
        media = [f"grin-{self.tag}-en.mp4", f"grin-{self.tag}-pt.mp4"]
        for newer in (f"v{major}.{minor}.{patch}", f"v{major}.{minor}.{patch + 1}",
                      f"v{major}.{minor + 1}.0"):
            parsed, pages = build(media, [dict(RELEASES[0], tag=newer)] + RELEASES)
            for name, page in parsed.items():
                self.assertNotIn("preview", page.ids, newer)
                self.assertNotIn("Not released", pages[name])
                self.assertNotIn("Ainda não lançado", pages[name])

    def test_version(self):
        self.assertEqual(make_site.version("v0.3.0.dev1"), (0, 3, 0))
        self.assertEqual(make_site.version("v0.2.2"), (0, 2, 2))
        self.assertIsNone(make_site.version("nightly"))


class GeneratedSiteTests(unittest.TestCase):
    """The pages committed in docs/ match the generator and have no broken links."""

    def setUp(self):
        self.pages = make_site.build(DOCS)
        self.parsed = {name: Page(html) for name, html in self.pages.items()}

    def test_pages_are_up_to_date(self):
        for name, html in self.pages.items():
            self.assertEqual((DOCS / f"{name}.html").read_text("utf8"), html,
                             f"Run python docs/make_site.py to refresh {name}.html")

    def test_languages(self):
        self.assertEqual(self.parsed["index"].lang, "en")
        self.assertEqual(self.parsed["pt"].lang, "pt-BR")

    def test_local_links_resolve(self):
        for name, page in self.parsed.items():
            for tag, key, url, _ in page.links:
                if url.startswith("#"):
                    self.assertIn(url[1:], page.ids, f"{name}.html {url}")
                elif not re.match(r"[a-z]+:", url):
                    path = url.split("#")[0] or f"{name}.html"
                    target = DOCS / ("index.html" if path in ("./", "") else path)
                    self.assertTrue(target.is_file(), f"{name}.html {tag} {key}={url}")

    def test_downloads_match_published_releases(self):
        releases = {r["tag"]: r for r in json.loads((DOCS / "releases.json").read_text("utf8"))}
        repo = re.escape(make_site.R)
        for page in self.parsed.values():
            for _, _, url, _ in page.links:
                found = re.fullmatch(rf"{repo}/releases/download/([^/]+)/GRIN-windows\.zip", url)
                if found:
                    self.assertTrue(releases[found[1]]["windows"], url)
                for pattern in (rf"{repo}/releases/tag/(.+)", rf"{repo}/archive/refs/tags/(.+)\.zip"):
                    found = re.fullmatch(pattern, url)
                    if found:
                        self.assertIn(found[1], releases, url)

    def test_v020_films_are_kept(self):
        for lang, name in (("en", "index"), ("pt", "pt")):
            for ext in ("mp4", "jpg"):
                self.assertTrue((DOCS / f"media/grin-v0.2.0-{lang}.{ext}").is_file())
            [video] = films(self.parsed[name], "v0.2.0")
            self.assertEqual(video["section"], ("releases",))
            self.assertEqual(video["poster"], f"media/grin-v0.2.0-{lang}.jpg")


if __name__ == "__main__":
    unittest.main()
