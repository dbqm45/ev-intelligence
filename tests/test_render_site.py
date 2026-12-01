"""Przeglądarka wiedzy (tools/render_site.py): generuje się z repozytorium, linkuje znaczniki i nie zawiera tekstów źródeł."""
import importlib.util
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("render_site", ROOT / "tools" / "render_site.py")
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)


class TestRenderSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = rs.build_data(ROOT)

    def test_every_skill_and_file_present(self):
        skills = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(sorted(self.data["skills"]), skills)
        for s in skills:
            refs = {p.name for p in (ROOT / "skills" / s / "references").glob("*.md")}
            self.assertEqual(set(self.data["skills"][s]["files"]), refs | {"SKILL.md"}, s)

    def test_tags_become_links_to_registered_sources(self):
        f = next(x for x in self.data["files"] if x["skill"] == "ev-ocpp-expert" and x["file"] == "SKILL.md")
        self.assertGreater(f["tags"], 0)
        self.assertEqual(f["html"].count('class="tag"'), f["tags"])
        for x in self.data["files"]:
            for d in x["docs"]:
                self.assertIn(d, self.data["sources"])

    def test_linker_and_markdown(self):
        lk = rs.Linker({"OCPI230": type("S", (), {"title": "OCPI"})()}, {"ev-x": ["SKILL.md", "a.md"]})
        h = rs.md_to_html("| A | B |\n|---|---|\n| `[OCPI230 §10.3.1]` | `references/a.md` |\n\n- **x** [OCPI230 §8]\n",
                          lk, "ev-x")
        self.assertIn('href="#zrodlo--OCPI230"', h)
        self.assertIn('href="#plik--ev-x--a.md"', h)
        self.assertIn("<strong>x</strong>", h)
        self.assertEqual(h.count('class="tag"'), 2)
        self.assertNotIn("<script", rs.md_to_html("<script>alert(1)</script>", lk, "ev-x"))

    def test_page_has_no_source_texts(self):
        page = rs.render(self.data)
        self.assertNotIn(".cache/ev-kb", page)
        self.assertNotIn("ev-kb-poufne", page)
        self.assertEqual(page.count("</script>"), 3)        # dane JSON nie mogą zamknąć znacznika <script>

    def test_three_panes_and_category_notes(self):
        """Lewy panel kategorii, notatki domen i poddomen, prawy panel z linkami zwrotnymi."""
        page = rs.render(self.data)
        self.assertIn('<nav class="tree"', page)
        for dom in self.data["domains"]:
            self.assertIn(f'<section id="dom--{dom["id"]}">', page)
            for s in dom["subdomains"]:
                self.assertIn(f'<section id="sub--{s["id"]}">', page)
                self.assertIn(f'href="#sub--{s["id"]}"', page)
        f = next(x for x in self.data["files"] if x["file"] == "sesja-przerwana.md")
        self.assertTrue(f["backlinks"])
        self.assertTrue(all(isinstance(t, str) for d in self.data["domains"] for s in d["subdomains"] for t in s["topics"]))

    def test_sequence_diagram(self):
        lk = rs.Linker({"OCPI230": type("S", (), {"title": "OCPI"})()}, {"ev-x": ["SKILL.md"]})
        src = ("tytul: T\nuczestnicy:\n  - {id: a, nazwa: A}\n  - {id: b, nazwa: B}\nkroki:\n"
               "  - {od: a, do: b, tekst: X, zrodla: \"[OCPI230 §9.1.1] [NIEMA §1]\"}\n  - {notka: N, zrodla: \"[OCPI230 §10]\"}\n")
        h = rs.md_to_html("```diagram-sekwencji\n" + src + "```\n", lk, "ev-x")
        self.assertIn("<svg", h)
        self.assertEqual(h.count('href="#zrodlo--OCPI230"'), 2)
        self.assertIn("brak w rejestrze", h)                       # znacznik spoza rejestru widać od razu
        bad = rs.md_to_html("```diagram-sekwencji\nuczestnicy: [\n```\n", lk, "ev-x")
        self.assertIn("Diagram nieczytelny", bad)

    def test_context_diagram(self):
        lk = rs.Linker({"OCPI230": type("S", (), {"title": "OCPI"})()}, {"ev-x": ["SKILL.md"]})
        src = ("wezly:\n  - {id: a, nazwa: A, kol: 0, wiersz: 0}\n  - {id: b, nazwa: B, kol: 1, wiersz: 0}\n"
               "polaczenia:\n  - {od: a, do: b, tekst: X, zrodla: \"[OCPI230 §2.3]\", strzalka: true}\n")
        h = rs.md_to_html("```diagram-kontekstu\n" + src + "```\n", lk, "ev-x")
        self.assertIn("<svg", h)
        self.assertIn('href="#zrodlo--OCPI230"', h)
        self.assertIn("cx-head", h)

    def test_repo_diagrams_cite_registered_sources(self):
        page = rs.render(self.data)
        self.assertIn('<figure class="seq">', page)
        self.assertNotIn("brak w rejestrze", page)

    def test_content_is_static_html(self):
        """Treść jest w HTML, nie w JavaScript: podgląd pliku bez skryptów też ją pokazuje."""
        page = rs.render(self.data)
        body = page[page.index("<main>"):page.index("</main>")]
        self.assertIn('<section id="start">', body)
        self.assertIn('<section id="plik--ev-ocpp-expert--SKILL.md">', body)
        self.assertIn('<section id="zrodlo--OCPI230">', body)
        self.assertGreater(body.count('class="tag"'), 1000)
        self.assertLess(body.rindex('<section id="start">'), len(body))
        self.assertGreater(body.rindex('<section id="start">'), body.rindex('<section id="zrodlo--'))   # domyślny widok na końcu


if __name__ == "__main__":
    unittest.main()
