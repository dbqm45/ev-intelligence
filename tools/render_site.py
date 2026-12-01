#!/usr/bin/env python3
"""Przeglądarka wiedzy EV Intelligence: jeden plik HTML do czytania offline (docs/UZYCIE.md, sekcja 7).

Tylko podgląd. Niczego nie zmienia w repozytorium i nie da się w niej edytować: treść zmienia się wyłącznie przez
pliki w `skills/`, `sources/` i `taxonomy/` oraz bramkę `tools/skill_check.py`.

Widoki: mapa pokrycia (taksonomia → skill → pliki, liczba cytatów, luki), skill, plik, źródło (metadane z rejestru
i wszystkie miejsca, które je cytują), normy niedostępne, wyszukiwanie. Znaczniki `[ID §…]` i odwołania do plików
stają się linkami. Teksty dokumentów źródłowych (`.cache/`) NIE trafiają do pliku — licencje (CC BY-ND, eMIP poufny).

  python3 tools/render_site.py                  # → site/ev-intelligence.html
  python3 tools/render_site.py --out plik.html
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import ev_kb  # noqa: E402

DEFAULT_OUT = ROOT / "site" / "ev-intelligence.html"


# ───────────────────────────── Markdown → HTML (podzbiór używany w skillach) ─────────────────────────────

def _frontmatter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    return ((yaml.safe_load(m.group(1)) or {}), m.group(2)) if m else ({}, text)


class Linker:
    """Zamienia znaczniki źródeł, odwołania do plików i nazwy skilli na linki wewnętrzne."""

    def __init__(self, sources: dict, skills: dict[str, list[str]]):
        self.sources = sources
        self.skills = skills

    def tag_link(self, tag: str) -> str | None:
        head, _ = ev_kb.split_tag(tag)
        if head in self.sources:
            return f'<a class="tag" href="#zrodlo--{html.escape(head)}" title="{html.escape(self.sources[head].title)}">[{html.escape(tag)}]</a>'
        return None

    def code(self, content: str, skill: str) -> str:
        raw = html.unescape(content)
        if raw.startswith("[") and raw.endswith("]"):
            link = self.tag_link(raw[1:-1])
            if link:
                return link
        m = re.fullmatch(r"(?:skills/(ev-[\w-]+)/)?references/([\w.-]+\.md)", raw)
        if m:
            sk = m.group(1) or skill
            if m.group(2) in self.skills.get(sk, []):
                return f'<a class="file" href="#plik--{sk}--{m.group(2)}"><code>{content}</code></a>'
        m = re.fullmatch(r"([\w.-]+\.md)", raw)
        if m and m.group(1) != "SKILL.md":
            own = [s for s, fs in self.skills.items() if m.group(1) in fs]
            sk = skill if skill in own else (own[0] if len(own) == 1 else None)
            if sk:
                return f'<a class="file" href="#plik--{sk}--{m.group(1)}"><code>{content}</code></a>'
        m = re.fullmatch(r"(ev-[\w-]+)(?:\s*\(`?([\w.-]+\.md)`?\))?", raw)
        if m and m.group(1) in self.skills:
            return f'<a class="skill" href="#skill--{m.group(1)}"><code>{content}</code></a>'
        m = re.fullmatch(r"sources/([\w.-]+\.yaml)", raw)
        if m:
            return f'<a href="#zrodla"><code>{content}</code></a>'
        return f"<code>{content}</code>"

    def inline(self, text: str, skill: str) -> str:
        out, pos = [], 0
        for m in re.finditer(r"`([^`]+)`", text):
            out.append(self._plain(text[pos:m.start()], skill))
            out.append(self.code(html.escape(m.group(1)), skill))
            pos = m.end()
        out.append(self._plain(text[pos:], skill))
        return "".join(out)

    def _plain(self, text: str, skill: str) -> str:
        t = html.escape(text)
        t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: self._md_link(m, skill), t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)

        def bare(m: re.Match) -> str:
            return self.tag_link(html.unescape(m.group(1))) or m.group(0)
        return re.sub(r"\[([A-Z0-9][\w.-]*(?: [^\]]+)?)\](?!\()", bare, t)

    def _md_link(self, m: re.Match, skill: str) -> str:
        label, url = m.group(1), html.unescape(m.group(2))
        if re.match(r"https?://", url):
            return f'<a href="{html.escape(url)}" rel="noopener noreferrer" target="_blank">{label}</a>'
        name = url.split("#")[0].rsplit("/", 1)[-1]
        if name in self.skills.get(skill, []):
            return f'<a class="file" href="#plik--{skill}--{name}">{label}</a>'
        return label


# ───────────────────────────── diagram sekwencji (blok ```diagram-sekwencji w Markdown) ─────────────────────────────
# Diagram jest tekstem w pliku z treścią, więc `ev_kb check` sprawdza jego znaczniki jak resztę. Tu rysujemy go jako SVG.

SQ_COL, SQ_PAD, SQ_HEAD = 290, 24, 46
_TAG_RE = re.compile(r"\[([A-Z0-9][\w.-]*)((?: [^\]]+)?)\]")


def _wrap(text: str, width_px: float, char_px: float = 7.1) -> list[str]:
    n = max(12, int(width_px / char_px))
    out, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > n:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return out + ([cur] if cur else [])


def _chips(src: str, x: float, y: float, linker: Linker, max_w: float) -> tuple[str, float]:
    """Chipy znaczników źródeł; zwraca SVG i wysokość."""
    parts, cx, cy = [], x, y
    for m in _TAG_RE.finditer(src or ""):
        tag = (m.group(1) + m.group(2)).strip()
        w = len(tag) * 6.7 + 14
        if cx + w > x + max_w and cx > x:
            cx, cy = x, cy + 22
        label = html.escape(tag)
        if m.group(1) in linker.sources:
            parts.append(f'<a href="#zrodlo--{html.escape(m.group(1))}"><title>{html.escape(linker.sources[m.group(1)].title)}</title>'
                         f'<rect class="sq-chip" x="{cx:.1f}" y="{cy:.1f}" width="{w:.1f}" height="18" rx="5"/>'
                         f'<text class="sq-chipt" x="{cx + 7:.1f}" y="{cy + 13:.1f}">{label}</text></a>')
        else:
            parts.append(f'<text class="sq-bad" x="{cx:.1f}" y="{cy + 13:.1f}">{label} (brak w rejestrze)</text>')
        cx += w + 6
    return "".join(parts), (cy - y + 18) if parts else 0


def render_sequence(src: str, linker: Linker) -> str:
    try:
        spec = yaml.safe_load(src) or {}
        people = [(str(u["id"]), str(u["nazwa"])) for u in spec["uczestnicy"]]
        steps = spec["kroki"]
    except Exception as exc:                       # zły blok: pokaż tekst i błąd, nie przerywaj strony
        return f'<p class="gap">Diagram nieczytelny: {html.escape(str(exc))}</p><pre><code>{html.escape(src)}</code></pre>'
    xs = {pid: SQ_PAD + SQ_COL * i + SQ_COL / 2 for i, (pid, _) in enumerate(people)}
    width = SQ_PAD * 2 + SQ_COL * len(people)
    body, y, n = [], SQ_HEAD + 34, 0
    for st in steps:
        if "notka" in st:
            lines = _wrap(str(st["notka"]), width - 2 * SQ_PAD - 28)
            chips, ch = _chips(str(st.get("zrodla", "")), SQ_PAD + 14, y + 12 + 18 * len(lines), linker, width - 2 * SQ_PAD - 28)
            h = 16 + 18 * len(lines) + (ch + 8 if ch else 0)
            body.append(f'<rect class="sq-note" x="{SQ_PAD}" y="{y}" width="{width - 2 * SQ_PAD}" height="{h}" rx="8"/>')
            body += [f'<text class="sq-notet" x="{SQ_PAD + 14}" y="{y + 20 + 18 * k}">{html.escape(l)}</text>' for k, l in enumerate(lines)]
            body.append(chips)
            y += h + 18
            continue
        n += 1
        x1, x2 = xs[str(st["od"])], xs[str(st["do"])]
        left, span = min(x1, x2), abs(x2 - x1)
        lines = _wrap(str(st["tekst"]), span - 40)
        ty = y
        body.append(f'<circle class="sq-num" cx="{left + 14}" cy="{ty + 2}" r="10"/><text class="sq-numt" x="{left + 14}" y="{ty + 6}">{n}</text>')
        body += [f'<text class="sq-txt" x="{left + 30}" y="{ty + 7 + 18 * k}">{html.escape(l)}</text>' for k, l in enumerate(lines)]
        ay = ty + 18 * len(lines) + 4
        d = 1 if x2 > x1 else -1
        body.append(f'<line class="sq-arrow" x1="{x1 + 6 * d}" y1="{ay}" x2="{x2 - 9 * d}" y2="{ay}"/>'
                    f'<path class="sq-head" d="M{x2 - 2 * d} {ay} L{x2 - 12 * d} {ay - 5} L{x2 - 12 * d} {ay + 5} Z"/>')
        chips, ch = _chips(str(st.get("zrodla", "")), left + 30, ay + 8, linker, span - 40)
        body.append(chips)
        y = ay + 8 + ch + 22
    bottom = y + 6                                  # nazwy uczestników także na dole (długie diagramy)
    height = bottom + SQ_HEAD + 6
    heads = []
    for pid, name in people:
        x = xs[pid]
        heads.append(f'<line class="sq-life" x1="{x}" y1="{SQ_HEAD + 8}" x2="{x}" y2="{bottom}"/>')
        for by in (4, bottom):
            heads.append(f'<rect class="sq-box" x="{x - SQ_COL / 2 + 18}" y="{by}" width="{SQ_COL - 36}" height="{SQ_HEAD}" rx="10"/>'
                         f'<text class="sq-boxt" x="{x}" y="{by + SQ_HEAD / 2 + 5}">{html.escape(name)}</text>')
    title = html.escape(str(spec.get("tytul", "Diagram sekwencji")))
    return (f'<figure class="seq"><figcaption>{title}</figcaption><div class="seqwrap"><svg viewBox="0 0 {width:.0f} {height:.0f}" '
            f'width="{width:.0f}" role="img" aria-label="{title}" xmlns="http://www.w3.org/2000/svg">' + "".join(heads) + "".join(body)
            + "</svg></div></figure>")


CX_COL, CX_ROW, CX_W, CX_H = 340, 230, 200, 56


def render_context(src: str, linker: Linker) -> str:
    """Diagram kontekstu: węzły na siatce (kol, wiersz) i podpisane połączenia ze znacznikami źródeł."""
    try:
        spec = yaml.safe_load(src) or {}
        nodes = {str(n["id"]): n for n in spec["wezly"]}
        edges = spec.get("polaczenia", [])
    except Exception as exc:
        return f'<p class="gap">Diagram nieczytelny: {html.escape(str(exc))}</p><pre><code>{html.escape(src)}</code></pre>'
    pos = {k: (40 + CX_COL * float(n["kol"]) + CX_W / 2, 30 + CX_ROW * float(n["wiersz"]) + CX_H / 2) for k, n in nodes.items()}
    width = 80 + CX_COL * (max(float(n["kol"]) for n in nodes.values())) + CX_W
    height = 60 + CX_ROW * (max(float(n["wiersz"]) for n in nodes.values())) + CX_H

    def border(x1, y1, x2, y2):                  # punkt na krawędzi prostokąta węzła (x1, y1) w stronę (x2, y2)
        dx, dy = x2 - x1, y2 - y1
        if dx == 0 and dy == 0:
            return x1, y1
        s = min((CX_W / 2 + 6) / abs(dx) if dx else 1e9, (CX_H / 2 + 6) / abs(dy) if dy else 1e9)
        return x1 + dx * s, y1 + dy * s

    lines, labels = [], []
    for e in edges:
        (x1, y1), (x2, y2) = pos[str(e["od"])], pos[str(e["do"])]
        ax, ay = border(x1, y1, x2, y2)
        bx, by = border(x2, y2, x1, y1)
        cls = "cx-edge dashed" if e.get("przerywana") else "cx-edge"
        lines.append(f'<line class="{cls}" x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}"/>')
        if e.get("strzalka"):
            import math
            ang = math.atan2(by - ay, bx - ax)
            pts = [(bx, by), (bx - 11 * math.cos(ang - .45), by - 11 * math.sin(ang - .45)), (bx - 11 * math.cos(ang + .45), by - 11 * math.sin(ang + .45))]
            lines.append('<path class="cx-head" d="M' + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + ' Z"/>')
        mx, my = (ax + bx) / 2 + float(e.get("dx", 0)), (ay + by) / 2 + float(e.get("dy", 0))
        tl = _wrap(str(e["tekst"]), 190, 6.6)
        chips, ch = _chips(str(e.get("zrodla", "")), mx - 95, my + 6 + 15 * len(tl) - 8, linker, 190)
        bh = 10 + 15 * len(tl) + (ch + 6 if ch else 0)
        labels.append(f'<rect class="cx-lbl" x="{mx - 101:.1f}" y="{my - 14:.1f}" width="202" height="{bh:.1f}" rx="7"/>'
                      + "".join(f'<text class="cx-lblt" x="{mx:.1f}" y="{my + 15 * k:.1f}">{html.escape(l)}</text>' for k, l in enumerate(tl))
                      + chips)
    boxes = []
    for k, n in nodes.items():
        x, y = pos[k]
        cls = "cx-node muted-node" if n.get("wyszarz") else "cx-node"
        boxes.append(f'<rect class="{cls}" x="{x - CX_W / 2:.1f}" y="{y - CX_H / 2:.1f}" width="{CX_W}" height="{CX_H}" rx="12"/>')
        nl = _wrap(str(n["nazwa"]), CX_W - 20, 7.4)
        y0 = y + 5 - 8 * (len(nl) - 1)
        boxes += [f'<text class="cx-nodet" x="{x:.1f}" y="{y0 + 16 * i:.1f}">{html.escape(l)}</text>' for i, l in enumerate(nl)]
    title = html.escape(str(spec.get("tytul", "Diagram kontekstu")))
    return (f'<figure class="seq"><figcaption>{title}</figcaption><div class="seqwrap"><svg viewBox="0 0 {width:.0f} {height:.0f}" '
            f'width="{width:.0f}" role="img" aria-label="{title}" xmlns="http://www.w3.org/2000/svg">' + "".join(lines) + "".join(boxes)
            + "".join(labels) + "</svg></div></figure>")


def md_to_html(text: str, linker: Linker, skill: str) -> str:
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    para: list[str] = []

    def flush() -> None:
        if para:
            out.append("<p>" + linker.inline(" ".join(para), skill) + "</p>")
            para.clear()

    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            flush()
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            if ln.strip() == "```diagram-sekwencji":
                out.append(render_sequence("\n".join(lines[i + 1:j]), linker))
            elif ln.strip() == "```diagram-kontekstu":
                out.append(render_context("\n".join(lines[i + 1:j]), linker))
            else:
                out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j])) + "</code></pre>")
            i = j + 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            flush()
            lvl = min(len(m.group(1)) + 1, 6)
            out.append(f"<h{lvl}>{linker.inline(m.group(2), skill)}</h{lvl}>")
            i += 1
            continue
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|\s*$", lines[i + 1]):
            flush()
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]  # noqa: E731
            head = cells(ln)
            rows = []
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            t = ["<div class='tbl'><table><thead><tr>" + "".join(f"<th>{linker.inline(c, skill)}</th>" for c in head) + "</tr></thead><tbody>"]
            t += ["<tr>" + "".join(f"<td>{linker.inline(c, skill)}</td>" for c in r) + "</tr>" for r in rows]
            out.append("".join(t) + "</tbody></table></div>")
            continue
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", ln)
        if m:
            flush()
            ordered = m.group(2)[0].isdigit()
            items: list[str] = []
            while i < len(lines):
                mm = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", lines[i])
                if mm:
                    depth = len(mm.group(1)) // 2
                    items.append(("  " * depth) + mm.group(3))
                    i += 1
                elif lines[i].startswith("  ") and lines[i].strip() and items:
                    items[-1] += " " + lines[i].strip()
                    i += 1
                else:
                    break
            tag = "ol" if ordered else "ul"
            body = "".join(f"<li class='d{(len(x) - len(x.lstrip(' '))) // 2}'>{linker.inline(x.strip(), skill)}</li>" for x in items)
            out.append(f"<{tag}>{body}</{tag}>")
            continue
        if ln.startswith(">"):
            flush()
            out.append("<blockquote>" + linker.inline(ln.lstrip("> "), skill) + "</blockquote>")
            i += 1
            continue
        if not ln.strip() or ln.strip().startswith("<!--"):
            flush()
            i += 1
            continue
        para.append(ln.strip())
        i += 1
    flush()
    return "\n".join(out)


# ───────────────────────────── dane ─────────────────────────────

def _plain_text(s: str) -> str:
    """Fragment do podglądu bez znaczników Markdown (**, `, tabele, nagłówki)."""
    s = re.sub(r"\*\*|__|`", "", s)
    s = re.sub(r"\s*\|\s*", " · ", s)
    s = re.sub(r"(^|\s)#{1,6}\s", r"\1", s)
    s = re.sub(r"(\s*·)+", " ·", re.sub(r"\s+", " ", s))
    return s.strip(" ·")


def build_data(root: Path = ROOT) -> dict:
    sources = ev_kb.load_sources(root)
    tax = yaml.safe_load((root / "taxonomy" / "taxonomy.yaml").read_text(encoding="utf-8"))
    skill_files: dict[str, list[str]] = {}
    for p in sorted((root / "skills").glob("*/SKILL.md")):
        refs = sorted(f.name for f in (p.parent / "references").glob("*.md")) if (p.parent / "references").is_dir() else []
        skill_files[p.parent.name] = ["SKILL.md"] + refs
    linker = Linker(sources, skill_files)

    files, cites = [], defaultdict(list)
    skills = {}
    for name, names in skill_files.items():
        sk_tags = 0
        for fname in names:
            path = root / "skills" / name / (fname if fname == "SKILL.md" else f"references/{fname}")
            text = path.read_text(encoding="utf-8")
            fm, body = _frontmatter(text) if fname == "SKILL.md" else ({}, text)
            if fname == "SKILL.md":
                meta = fm.get("metadata") or {}
                skills[name] = {"description": fm.get("description", ""), "katalog": meta.get("katalog", ""),
                                "przeglad": str(meta.get("przeglad", "")), "files": names}
            tags = ev_kb.extract_tags(text, sources)
            sk_tags += len(tags)
            docs = sorted({ev_kb.split_tag(t)[0] for _, t in tags if ev_kb.split_tag(t)[0] in sources})
            for line, t in tags:
                head = ev_kb.split_tag(t)[0]
                if head in sources:
                    cites[head].append({"skill": name, "file": fname, "line": line, "tag": t})
            title = next((ln.lstrip("# ").strip() for ln in body.splitlines() if ln.startswith("# ")), fname)
            files.append({"skill": name, "file": fname, "title": title, "tags": len(tags), "docs": docs,
                          "html": md_to_html(body, linker, name), "text": re.sub(r"\s+", " ", body)})
        skills[name]["tags"] = sk_tags
        skills[name]["docs"] = sorted({d for f in files if f["skill"] == name for d in f["docs"]})

    domains = []
    for d in tax.get("domains", []):
        subs = []
        for s in d.get("subdomains", []) or []:
            owners = s["skills"] if "skills" in s else d.get("skills", [])
            topics = [t if isinstance(t, str) else "; ".join(f"{k}: {v}" for k, v in t.items()) for t in s.get("topics", [])]
            subs.append({"id": s["id"], "name": s["name"], "priority": s.get("priority", ""),
                         "topics": topics, "skills": owners, "explicit": "skills" in s})
        domains.append({"id": d["id"], "name": d["name"], "priority": d.get("priority", ""),
                        "description": d.get("description", ""), "skills": d.get("skills", []), "subdomains": subs})

    src = {}
    for sid, s in sources.items():
        src[sid] = {"title": s.title, "url": s.url, "date": s.date, "licence": s.licence, "registry": s.registry,
                    "package": s.package, "sha256": s.sha256, "note": s.note, "cites": cites.get(sid, [])}
    unavailable = []
    data = yaml.safe_load((root / "sources" / "niedostepne.yaml").read_text(encoding="utf-8")) or {}
    for section in ("normy_platne", "niezarejestrowane"):
        for e in data.get(section, []) or []:
            unavailable.append({"name": str(e.get("norma") or e.get("dokument") or ""), "access": e.get("dostep", ""),
                                "topic": e.get("temat", ""), "cited_by": e.get("przywolana_przez", []) or [],
                                "skills": e.get("przywolana_w", []) or [], "note": e.get("uwaga", "")})
    skill_doc: dict[tuple[str, str], int] = defaultdict(int)
    for sid, cs in cites.items():
        for c in cs:
            skill_doc[(c["skill"], sid)] += 1
    skill_skill: dict[tuple[str, str], int] = defaultdict(int)
    for f in files:
        for other in skill_files:
            if other != f["skill"]:
                n = len(re.findall(r"(?<![\w-])" + re.escape(other) + r"(?![\w-])", f["text"]))
                if n:
                    skill_skill[(f["skill"], other)] += n
    graph = {"skill_doc": [[s, d, n] for (s, d), n in sorted(skill_doc.items())],
             "skill_skill": [[a, b, n] for (a, b), n in sorted(skill_skill.items())]}
    for f in files:                                   # linki zwrotne: które pliki wspominają ten plik (albo skill)
        needle = f["skill"] if f["file"] == "SKILL.md" else f["file"]
        back = []
        for g in files:
            if g is f or (f["file"] == "SKILL.md" and g["skill"] == f["skill"]):
                continue
            i = g["text"].find(needle)
            if i >= 0:
                back.append({"skill": g["skill"], "file": g["file"], "snippet": _plain_text(g["text"][max(0, i - 80):i + 80])})
        f["backlinks"] = back
    version = (root / "VERSION").read_text(encoding="utf-8").strip() if (root / "VERSION").exists() else ""
    return {"version": version, "taxonomy_version": str((tax.get("taxonomy") or {}).get("version", "")),
            "domains": domains, "skills": skills, "files": files, "sources": src, "unavailable": unavailable,
            "graph": graph}


# ───────────────────────────── strona: trzy panele (drzewo kategorii · notatka · kontekst) ─────────────────────────────
# Statyczny HTML: każdy widok to <section>, przełączany przez CSS :target, więc treść działa bez JavaScript (podgląd
# pliku). JavaScript tylko dla wyszukiwania, grafu i podświetlenia bieżącej pozycji w drzewie.

def _e(s) -> str:
    return html.escape(str(s if s is not None else ""))


def _a(href: str, label: str, cls: str = "", title: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    tt = f' title="{_e(title)}"' if title else ""
    return f'<a{c} href="#{_e(href)}"{tt}>{_e(label)}</a>'


def _stem(f: str) -> str:
    return f[:-3] if f.endswith(".md") else f


def _a_skill(s: str) -> str:
    return _a(f"skill--{s}", s, "wl")


def _a_file(s: str, f: str, label: str | None = None) -> str:
    return _a(f"plik--{s}--{f}", label or (s if f == "SKILL.md" else _stem(f)), "wl")


def _a_src(i: str) -> str:
    return _a(f"zrodlo--{i}", i, "wl")


def _a_dom(dom: dict) -> str:
    return _a(f"dom--{dom['id']}", dom["name"], "wl", dom["id"])


def _a_sub(s: dict) -> str:
    return _a(f"sub--{s['id']}", s["name"], "wl", s["id"])


def _tags(*tags: str) -> str:
    return '<div class="tags">' + "".join(f"<span>#{_e(t)}</span>" for t in tags if t) + "</div>"


def _props(*parts: str) -> str:
    return '<div class="props">' + " · ".join(p for p in parts if p) + "</div>"


def _panel(title: str, body: str) -> str:
    return f'<div class="pane"><h4>{_e(title)}</h4>{body or "<p class=muted>—</p>"}</div>'


def _note(crumb: str, article: str, aside: str = "") -> str:
    return (f'<div class="crumb">{crumb}</div><div class="cols"><article>{article}</article>'
            + (f'<aside>{aside}</aside>' if aside else "") + "</div>")


def _gaps(dom: dict) -> int:
    return sum(1 for s in dom["subdomains"] if not s["skills"])


def _skill_domains(d: dict, n: str) -> list[dict]:
    return [dom for dom in d["domains"] if n in dom["skills"]]


def _doc_list(d: dict, ids, counts: dict | None = None) -> str:
    rows = []
    for i in ids:
        s = d["sources"].get(i)
        if not s:
            continue
        n = (counts or {}).get(i, len(s["cites"]))
        title = f' · {_e(s["title"][:70])}' if s["title"] else ""
        rows.append(f'<div class="li">{_a_src(i)} <span class="muted">· {n} cyt.{title}</span></div>')
    return "".join(rows)


def tree(d: dict) -> str:
    h = ['<nav class="tree" aria-label="Kategorie">', _a("start", "Start", "top"), _a("mapa", "Mapa pokrycia", "top"),
         _a("graf", "Graf zależności", "top js-on"), '<details open><summary>Kategorie (taksonomia)</summary>']
    for dom in d["domains"]:
        g = _gaps(dom)
        badge = f' <span class="gap">{g}</span>' if g else ""
        h.append(f'<details><summary>{_a(f"dom--{dom["id"]}", dom["name"], title=dom["id"])}{badge}</summary>')
        for s in dom["subdomains"]:
            gap = ' <span class="gap">luka</span>' if not s["skills"] else ""
            h.append(f'<div class="leaf">{_a(f"sub--{s["id"]}", s["name"], title=s["id"])}{gap}</div>')
        h.append("</details>")
    h.append('</details><details><summary>Skille</summary>')
    for n, s in d["skills"].items():
        h.append(f'<details><summary>{_a(f"skill--{n}", n)}</summary>')
        for f in s["files"]:
            h.append(f'<div class="leaf">{_a(f"plik--{n}--{f}", _stem(f))}</div>')
        h.append("</details>")
    h.append(f'</details>{_a("zrodla", f"Źródła ({len(d["sources"])})", "top")}'
             f'{_a("niedostepne", f"Niedostępne ({len(d["unavailable"])})", "top")}</nav>')
    return "".join(h)


def view_start(d: dict) -> str:
    n_sub = sum(len(x["subdomains"]) for x in d["domains"])
    gaps = sum(_gaps(x) for x in d["domains"])
    n_tags = sum(s["tags"] for s in d["skills"].values())
    rows = "".join(f'<tr><td>{_a_dom(dom)}</td><td>{", ".join(_a_skill(x) for x in dom["skills"])}</td>'
                   f'<td>{len(dom["subdomains"])}</td><td>{f"<span class=gap>{_gaps(dom)}</span>" if _gaps(dom) else "0"}</td></tr>'
                   for dom in d["domains"])
    cards = "".join(f'<div class="card">{_a_skill(n)}<p>{_e(s["description"])}</p><p class="muted">{len(s["files"])} plików · '
                    f'{s["tags"]} znaczników</p></div>' for n, s in d["skills"].items())
    art = (f'<h1>Wiedza o ładowaniu pojazdów elektrycznych</h1>'
           + _props(f"{len(d['skills'])} skilli", f"{len(d['files'])} plików", f"{n_tags} znaczników źródeł",
                    f"{len(d['sources'])} dokumentów", f"{len(d['unavailable'])} norm niedostępnych")
           + '<p>Lewy panel to kategorie z taksonomii: domena → poddomena → pliki z treścią. Każdy fakt ma znacznik źródła, '
             'np. <span class="wl">OCPI230 §10.3.1</span>; kliknięcie otwiera dokument z rejestru. <b>Wniosek</b> oznacza '
             'rekomendację wyprowadzoną z faktów, nie cytat. Strona tylko pokazuje treść — zmiany idą przez repozytorium.</p>'
           + f'<h2>Kategorie</h2><div class="tbl"><table><tr><th>Domena</th><th>Skille</th><th>Poddomeny</th><th>Luki</th></tr>'
           + rows + f'</table></div><p class="muted">{n_sub} poddomen, {gaps} bez skilla.</p><h2>Skille</h2><div class="grid">'
           + cards + "</div>")
    top = sorted(d["sources"].items(), key=lambda kv: -len(kv[1]["cites"]))[:10]
    aside = (_panel("Najczęściej cytowane dokumenty", _doc_list(d, [i for i, _ in top]))
             + _panel("Luki (poddomeny bez skilla)", "".join(f'<div class="li">{_a_sub(s)}</div>' for dom in d["domains"]
                                                             for s in dom["subdomains"] if not s["skills"])))
    return _note("Start", art, aside)


def view_dom(d: dict, dom: dict) -> str:
    files = [f for f in d["files"] if f["skill"] in dom["skills"]]
    rows = "".join(f'<tr><td>{_a_sub(s)}</td><td>{", ".join(_a_skill(k) for k in s["skills"]) or "<span class=gap>luka</span>"}'
                   f'</td><td>{"; ".join(_e(t) for t in s["topics"])}</td></tr>' for s in dom["subdomains"])
    art = (f'<h1>{_e(dom["name"])} <span class="id" title="identyfikator w taksonomii">{_e(dom["id"])}</span></h1>'
           + _props(f"priorytet: {_e(dom['priority'])}", "skille: " + (", ".join(_a_skill(k) for k in dom["skills"]) or "—"))
           + _tags("domena", dom["id"], dom["priority"]) + f'<p>{_e(dom["description"])}</p>'
           + f'<h2>Poddomeny</h2><div class="tbl"><table><tr><th>Poddomena</th><th>Skill</th><th>Tematy</th></tr>{rows}</table></div>'
           + "<h2>Pliki z treścią</h2><ul>" + "".join(f'<li>{_a_file(f["skill"], f["file"], f["skill"] + " / " + _stem(f["file"]))}'
                                                     f' <span class="muted">— {_e(f["title"])} ({f["tags"]} znaczników)</span></li>'
                                                     for f in files) + "</ul>")
    counts: dict[str, int] = defaultdict(int)
    for f in files:
        for c in d["sources"].values():
            pass
    for i, s in d["sources"].items():
        n = sum(1 for c in s["cites"] if c["skill"] in dom["skills"])
        if n:
            counts[i] = n
    ids = sorted(counts, key=lambda i: -counts[i])
    gaps = [s for s in dom["subdomains"] if not s["skills"]]
    aside = (_panel("Dokumenty, na których opiera się domena", _doc_list(d, ids, counts))
             + (_panel("Luki", "".join(f'<div class="li">{_a_sub(s)}</div>' for s in gaps)) if gaps else ""))
    return _note(f'Kategorie / {_e(dom["name"])}', art, aside)


def view_sub(d: dict, dom: dict, s: dict) -> str:
    owner = (", ".join(_a_skill(k) for k in s["skills"]) if s["skills"]
             else '<span class="gap">luka: żaden skill nie obejmuje tej poddomeny</span>')
    files = [f for f in d["files"] if f["skill"] in s["skills"]]
    art = (f'<h1>{_e(s["name"])} <span class="id" title="identyfikator w taksonomii">{_e(s["id"])}</span></h1>' + _props("domena: " + _a_dom(dom), f"priorytet: {_e(s['priority'])}",
                                                               "skill: " + owner)
           + _tags("poddomena", dom["id"], s["id"], "luka" if not s["skills"] else "")
           + "<h2>Tematy</h2><ul>" + "".join(f"<li>{_e(t)}</li>" for t in s["topics"]) + "</ul>"
           + ("<h2>Pliki skilli tej poddomeny</h2><ul>" + "".join(
               f'<li>{_a_file(f["skill"], f["file"], f["skill"] + " / " + _stem(f["file"]))} <span class="muted">— '
               f'{_e(f["title"])}</span></li>' for f in files) + "</ul>" if files else "")
           + '<p class="muted">Skill odpowiada za poddomenę według taksonomii; nie każdy temat musi być już opisany.</p>')
    sib = "".join(f'<div class="li{" cur" if x is s else ""}">{_a_sub(x)}</div>' for x in dom["subdomains"])
    return _note(f'Kategorie / {_a(f"dom--{dom["id"]}", dom["name"])} / {_e(s["name"])}', art, _panel("Inne poddomeny", sib))


def view_skill(d: dict, n: str) -> str:
    s = d["skills"][n]
    files = {(f["skill"], f["file"]): f for f in d["files"]}
    art = (f'<h1>{_e(n)}</h1>' + _props(f"{s['tags']} znaczników", f"przegląd {_e(s['przeglad'])}")
           + f'<p>{_e(s["description"])}</p><p class="muted">{_e(s["katalog"])}</p><h2>Pliki</h2><ul>'
           + "".join(f'<li>{_a_file(n, f)} <span class="muted">— {_e(files[(n, f)]["title"])} · {files[(n, f)]["tags"]} '
                     f'znaczników</span></li>' for f in s["files"]) + "</ul>")
    subs = [x for dom in d["domains"] for x in dom["subdomains"] if n in x["skills"]]
    aside = (_panel("Kategorie", "".join(f'<div class="li">{_a_dom(x)}</div>' for x in _skill_domains(d, n))
                    + "".join(f'<div class="li sub">{_a_sub(x)}</div>' for x in subs))
             + _panel("Dokumenty źródłowe", _doc_list(d, s["docs"], {i: sum(1 for c in d["sources"][i]["cites"]
                                                                            if c["skill"] == n) for i in s["docs"]})))
    return _note(f'Skille / {_e(n)}', art, aside)


def view_file(d: dict, f: dict) -> str:
    doms = _skill_domains(d, f["skill"])
    art = (_props("skill: " + _a_skill(f["skill"]), "kategorie: " + ", ".join(_a_dom(x) for x in doms),
                  f"{f['tags']} znaczników") + _tags(*[x["id"] for x in doms]) + f["html"])
    counts = defaultdict(int)
    for i, s in d["sources"].items():
        counts[i] = sum(1 for c in s["cites"] if c["skill"] == f["skill"] and c["file"] == f["file"])
    back = "".join(f'<div class="li">{_a_file(b["skill"], b["file"], b["skill"] + " / " + _stem(b["file"]))}'
                   f'<div class="snip">…{_e(b["snippet"])}…</div></div>' for b in f["backlinks"])
    aside = (_panel(f"Linki zwrotne ({len(f['backlinks'])})", back)
             + _panel("Linki wychodzące — źródła", _doc_list(d, f["docs"], counts)))
    return _note(f'Skille / {_a(f"skill--{f["skill"]}", f["skill"])} / {_e(_stem(f["file"]))}', art, aside)


def view_zrodla(d: dict) -> str:
    by = defaultdict(list)
    for i, s in d["sources"].items():
        by[s["registry"]].append((i, s))
    h = ['<h1>Dokumenty źródłowe</h1><p class="muted">Rejestr <code>sources/*.yaml</code>: adres, data pobrania, SHA-256, '
         'licencja. Teksty dokumentów nie są częścią przeglądarki.</p>']
    for r, items in by.items():
        h.append(f'<h2>{_e(r)}</h2><div class="tbl"><table><tr><th>ID</th><th>Dokument</th><th>Cytowań</th></tr>')
        h += [f'<tr><td>{_a_src(i)}</td><td>{_e(s["title"])}</td><td>{len(s["cites"]) or "<span class=warn>0</span>"}</td></tr>'
              for i, s in items]
        h.append("</table></div>")
    return _note("Źródła", "".join(h))


def view_zrodlo(d: dict, i: str, s: dict) -> str:
    url = f'<a href="{_e(s["url"])}" target="_blank" rel="noopener noreferrer">{_e(s["url"])}</a>' if s["url"] else "—"
    by = defaultdict(list)
    for c in s["cites"]:
        by[(c["skill"], c["file"])].append(c)
    art = (f'<h1>{_e(i)}</h1><p><b>{_e(s["title"])}</b></p>'
           + _props(f"pobrano {_e(s['date'])}", f"rejestr <code>sources/{_e(s['registry'])}</code>",
                    f"pakiet {_e(s['package'])}" if s["package"] else "")
           + f'<p>URL: {url}</p><p>Licencja: {_e(s["licence"]) or "—"}</p><p class="muted">SHA-256: <code>{_e(s["sha256"]) or "—"}</code></p>'
           + (f'<p class="muted">{_e(s["note"])}</p>' if s["note"] else "")
           + f'<h2>Cytowany w ({len(s["cites"])})</h2>'
           + "".join(f'<details class="card"><summary>{_a_file(sk, f, sk + " / " + _stem(f))} <span class="muted">· {len(cs)}</span>'
                     "</summary><ul>" + "".join(f'<li><code>[{_e(c["tag"])}]</code> <span class="muted">linia {c["line"]}</span></li>'
                                                for c in cs) + "</ul></details>" for (sk, f), cs in by.items()))
    per_skill = defaultdict(int)
    for c in s["cites"]:
        per_skill[c["skill"]] += 1
    aside = _panel("Skille, które go cytują", "".join(f'<div class="li">{_a_skill(k)} <span class="muted">· {n}</span></div>'
                                                      for k, n in sorted(per_skill.items(), key=lambda kv: -kv[1])))
    return _note(f'Źródła / {_e(i)}', art, aside)


def view_niedostepne(d: dict) -> str:
    rows = "".join(f'<tr><td>{_e(u["name"])}{f"<br><span class=muted>{_e(u["note"])}</span>" if u["note"] else ""}</td>'
                   f'<td>{_e(u["access"])}</td><td>{_e(u["topic"])}</td><td>{"<br>".join(_e(x) for x in u["cited_by"])}</td>'
                   f'<td>{"<br>".join(_a_skill(x) if x in d["skills"] else _e(x) for x in u["skills"])}</td></tr>'
                   for u in d["unavailable"])
    return _note("Niedostępne", '<h1>Normy i dokumenty niedostępne</h1><p class="muted">Wpisy z <code>sources/niedostepne.yaml</code>. '
                 'To nie są źródła: baza nie opisuje ich treści i mówi o tym w pierwszym zdaniu odpowiedzi.</p><div class="tbl"><table>'
                 '<tr><th>Dokument</th><th>Dostęp</th><th>Temat</th><th>Przywołany przez</th><th>W skillach</th></tr>' + rows + "</table></div>")


def view_mapa(d: dict) -> str:
    h = ['<h1>Mapa pokrycia</h1><p class="muted">Wszystkie poddomeny z właścicielem z taksonomii; luka = poddomena bez skilla.</p>']
    for dom in d["domains"]:
        h.append(f'<h2>{_a_dom(dom)}{f" <span class=gap>· {_gaps(dom)} luk</span>" if _gaps(dom) else ""}</h2>'
                 '<div class="tbl"><table><tr><th>Poddomena</th><th>Skill</th><th>Tematy</th></tr>')
        h += [f'<tr><td>{_a_sub(s)}</td><td>{", ".join(_a_skill(k) for k in s["skills"]) or "<span class=gap>luka</span>"}</td>'
              f'<td class="muted">{"; ".join(_e(t) for t in s["topics"])}</td></tr>' for s in dom["subdomains"]]
        h.append("</table></div>")
    return _note("Mapa pokrycia", "".join(h))


VIEW_GRAF = """<h1>Graf zależności</h1><p class="muted">Skille (duże koła na okręgu) i dokumenty źródłowe (kolor = rejestr,
wielkość = liczba cytowań). Najedź na węzeł, żeby zobaczyć jego połączenia; kliknij, aby otworzyć; przeciągaj węzły i tło,
kółkiem myszy przybliżaj.</p><p class="js-off gap">Graf wymaga JavaScript — otwórz plik w zwykłej przeglądarce.</p>
<p><label><input type="checkbox" id="gss"> krawędzie skill–skill</label> · <label>min. cytowań <input type="number"
id="gmin" value="1" min="1" style="width:4em"></label> · <span id="ginfo" class="muted"></span></p>
<canvas id="gc" style="width:100%;height:72vh;border:1px solid var(--line);border-radius:8px;background:var(--card);
touch-action:none"></canvas><div id="glegend" class="muted" style="margin-top:6px"></div>"""

VIEW_SZUKAJ = """<h1>Wyszukiwanie</h1><p class="js-off gap">Wyszukiwanie wymaga JavaScript — otwórz plik w zwykłej
przeglądarce.</p><div id="wyniki"></div>"""

CSS = """
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--fg);font:14.5px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}a.tag,.wl{color:var(--link)}
header{position:sticky;top:0;z-index:3;display:flex;gap:12px;align-items:center;padding:8px 14px;background:var(--side);border-bottom:1px solid var(--line)}
header b{font-size:15px}header .muted{font-size:12.5px}header input{margin-left:auto;width:min(360px,45vw);padding:5px 10px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg)}
button{background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:5px 10px;cursor:pointer}
.app{display:grid;grid-template-columns:300px minmax(0,1fr);min-height:calc(100vh - 46px)}
.treewrap{background:var(--side);border-right:1px solid var(--line);position:sticky;top:46px;height:calc(100vh - 46px);overflow:auto;padding:8px 6px 40px}
.treewrap>summary{display:none}.tree{font-size:13px}.tree a{color:var(--fg);display:block;padding:2px 8px;border-radius:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tree a:hover{background:var(--act);text-decoration:none}.tree a.top{font-weight:600;margin:2px 0}.tree a.cur{background:var(--act);color:var(--accent)}
.tree details>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:4px;padding:1px 0 1px 6px;color:var(--muted)}
.tree details>summary::before{content:"▸";font-size:10px;width:10px}.tree details[open]>summary::before{content:"▾"}
.tree details>summary a{display:inline;padding:1px 4px;color:var(--fg)}.tree details details{margin-left:12px}.tree .leaf{margin-left:26px}
main{min-width:0}main>section{display:none}main>section:target{display:block}main>#start{display:block}main>section:target~#start{display:none}
.crumb{padding:8px 22px;border-bottom:1px solid var(--line);color:var(--muted);font-size:13px}
.cols{display:grid;grid-template-columns:minmax(0,1fr) 300px}.cols>article{padding:14px 30px 60px;max-width:900px;min-width:0}
.cols>aside{border-left:1px solid var(--line);background:var(--side);padding:10px 14px;font-size:13px;min-width:0}
.cols:not(:has(aside)){grid-template-columns:minmax(0,1fr)}
.pane h4{margin:10px 0 6px;font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}.pane .li{padding:5px 0;border-bottom:1px solid var(--line)}
.pane .li.sub{padding-left:12px}.pane .li.cur a{font-weight:700}.snip{color:var(--muted);font-size:12px;margin-top:2px}
.props{color:var(--muted);font-size:13px;border-bottom:1px solid var(--line);padding-bottom:8px;margin-bottom:6px}
.tags{margin:6px 0 10px}.tags span{display:inline-block;background:var(--tagbg);color:var(--accent);border-radius:10px;padding:0 8px;margin:0 6px 4px 0;font-size:12px}
code{font:.88em ui-monospace,Menlo,Consolas,monospace;background:var(--card);border:1px solid var(--line);border-radius:4px;padding:0 3px}
pre{background:var(--card);border:1px solid var(--line);padding:10px;overflow:auto}.tbl{overflow-x:auto}table{border-collapse:collapse;margin:8px 0;width:100%;font-size:13.5px}
th,td{border:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}th{background:var(--card)}
.muted{color:var(--muted)}h1 .id{font-size:.45em;font-weight:500;color:var(--muted);vertical-align:middle;margin-left:6px;user-select:all}.gap{color:var(--gap);font-weight:600;font-size:.9em}.warn{color:var(--warn)}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:8px 0}.card p{margin:4px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:10px}li.d1{margin-left:1.2em}li.d2{margin-left:2.4em}
mark{background:#ffe58f;color:#000}.hit{margin:6px 0;padding:6px 0;border-bottom:1px solid var(--line)}
html.js .js-off{display:none}html:not(.js) .js-on{display:none}
@media (max-width:1150px){.cols{grid-template-columns:minmax(0,1fr)}.cols>aside{border-left:0;border-top:1px solid var(--line)}}
@media (max-width:760px){.app{grid-template-columns:minmax(0,1fr)}.treewrap{position:static;height:auto;max-height:none;border-right:0;border-bottom:1px solid var(--line)}
.treewrap>summary{display:block;font-weight:600;padding:4px 8px;cursor:pointer}.treewrap:not([open]){padding-bottom:6px}.treewrap>summary::before{content:"☰ "}.cols>article{padding:12px 16px 40px}
header{flex-wrap:wrap;gap:6px 10px}header .muted{display:none}header input{flex:1;min-width:0;width:auto;margin-left:0}.crumb{padding:8px 16px}}

/* Ciemny motyw (jedyny); kolory w zmiennych na :root */
:root{
  --bg:#0c0e11; --side:#0f1215; --card:#151920; --raise:#1b2028;
  --fg:#e6e9ee; --fg2:#a6aeb9; --muted:#77808c; --line:rgba(255,255,255,.07); --line2:rgba(255,255,255,.11);
  --accent:#5ee0c6; --accent-dim:rgba(94,224,198,.12); --link:#8fb8ff; --link-dim:rgba(143,184,255,.10);
  --tagbg:rgba(94,224,198,.10); --gap:#ff8f87; --gap-bg:rgba(255,120,110,.12); --warn:#f2c46b; --act:rgba(94,224,198,.09);
  color-scheme:dark;
}
html, body{background:var(--bg)}
body{font:15px/1.65 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Inter,Roboto,sans-serif;-webkit-font-smoothing:antialiased;letter-spacing:.005em}
a{color:var(--link)}
a:hover{text-decoration:none;color:#b5cfff}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:6px}

/* nagłówek: półprzezroczysty, rozmyty */
header{background:rgba(12,14,17,.72);backdrop-filter:saturate(140%) blur(14px);-webkit-backdrop-filter:saturate(140%) blur(14px);border-bottom:1px solid var(--line);padding:10px 18px;gap:14px}
header b{font-size:14.5px;font-weight:650;letter-spacing:-.01em;display:flex;align-items:center;gap:8px}
header b::before{content:"";width:9px;height:9px;border-radius:3px;background:var(--accent);box-shadow:0 0 12px rgba(94,224,198,.55)}
header .muted{color:var(--muted);font-size:12px}
header input{background:var(--card);border:1px solid var(--line2);border-radius:10px;padding:7px 12px 7px 34px;color:var(--fg);
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%2377808c' stroke-width='2' stroke-linecap='round'%3E%3Ccircle cx='7' cy='7' r='5'/%3E%3Cpath d='m11 11 3.5 3.5'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:11px 50%}
header input::placeholder{color:var(--muted)}
header input:focus{outline:none;border-color:rgba(94,224,198,.5);box-shadow:0 0 0 3px var(--accent-dim)}
button{background:transparent;border:1px solid var(--line2);border-radius:10px;color:var(--fg2);padding:6px 12px}
button:hover{background:var(--card);color:var(--fg)}

/* lewy panel */
.treewrap{background:var(--side);border-right:1px solid var(--line);padding:12px 10px 48px}
.tree{font-size:13.5px}
.tree a{color:var(--fg2);padding:4px 10px;border-radius:7px;position:relative}
.tree a:hover{background:rgba(255,255,255,.04);color:var(--fg)}
.tree a.top{color:var(--fg);font-weight:550;margin:1px 0}
.tree a.cur{background:var(--act);color:var(--accent);font-weight:550}
.tree a.cur::before{content:"";position:absolute;left:0;top:6px;bottom:6px;width:2px;border-radius:2px;background:var(--accent)}
.tree>details>summary{color:var(--muted);font-size:11px;font-weight:650;text-transform:uppercase;letter-spacing:.08em;margin:16px 0 4px;padding-left:10px}
.tree>details>summary::before{display:none}
.tree details details>summary{padding:0 0 0 4px}
.tree details details>summary::before{color:var(--muted);font-size:9px}
.tree details details>summary a{color:var(--fg2)}
.tree details details[open]>summary a{color:var(--fg)}
.tree .leaf{margin-left:22px;border-left:1px solid var(--line);padding-left:4px}
.tree .gap{font-size:10.5px;font-weight:650;background:var(--gap-bg);color:var(--gap);border-radius:999px;padding:0 6px;margin-left:4px}

/* środek */
.crumb{border-bottom:1px solid var(--line);color:var(--muted);font-size:12.5px;padding:10px 32px}
.crumb a{color:var(--fg2)}
.cols>article{padding:26px 40px 80px;max-width:880px}
article h1{font-size:28px;line-height:1.2;font-weight:680;letter-spacing:-.02em;color:#f3f5f8;margin:.2em 0 .5em}
article h2{font-size:19px;font-weight:650;letter-spacing:-.01em;color:#eef1f5;margin:2em 0 .6em;padding-top:.2em}
article h3{font-size:16px;font-weight:620;color:#e9ecf0;margin:1.6em 0 .5em}
article p, article li{color:#d4d9e0}
article p{max-width:72ch}
article strong{color:#f3f5f8;font-weight:640}
h1 .id{font:500 12px ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--muted);background:var(--card);border:1px solid var(--line2);border-radius:6px;padding:2px 7px;vertical-align:5px}
.props{border:0;padding:0;margin:0 0 6px;color:var(--muted);font-size:13px}
.tags{margin:8px 0 22px}
.tags span{background:var(--tagbg);color:var(--accent);border:1px solid rgba(94,224,198,.18);border-radius:999px;padding:1px 9px;font-size:11.5px;font-weight:550}

/* kod i znaczniki źródeł */
code{font:12.5px/1.4 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:rgba(255,255,255,.055);border:0;border-radius:5px;padding:1px 5px;color:#e8d8ff}
a code{color:inherit;background:var(--link-dim)}
a.tag{display:inline-block;font:500 11.5px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;color:#9fd4ff;background:var(--link-dim);border:1px solid rgba(143,184,255,.18);border-radius:6px;padding:0 6px;margin:0 1px;white-space:nowrap;vertical-align:1px}
a.tag:hover{background:rgba(143,184,255,.18);color:#cfe6ff}
pre{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}

/* tabele: tylko linie poziome */
.tbl{border:1px solid var(--line);border-radius:12px;overflow:auto;margin:14px 0;background:var(--card)}
table{margin:0;font-size:13.5px;line-height:1.55}
th,td{border:0;border-bottom:1px solid var(--line);padding:10px 14px}
tr:last-child td{border-bottom:0}
th{background:var(--raise);color:var(--fg2);font-size:11.5px;font-weight:650;text-transform:uppercase;letter-spacing:.05em;position:sticky;top:0}
tbody tr:hover td, tr:hover td{background:rgba(255,255,255,.025)}
td{color:#d4d9e0}

/* prawy panel */
.cols>aside{background:transparent;border-left:1px solid var(--line);padding:22px 18px}
.pane{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:6px 14px 10px;margin-bottom:14px}
.pane h4{color:var(--muted);font-size:10.5px;letter-spacing:.09em;margin:10px 0 4px}
.pane .li{border-bottom:1px solid var(--line);padding:8px 0;font-size:13px;color:var(--fg2)}
.pane .li:last-child{border-bottom:0}
.snip{color:var(--muted);font-size:12px;line-height:1.5;margin-top:4px}

/* karty i reszta */
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;transition:border-color .15s,background .15s}
.card:hover{border-color:var(--line2);background:var(--raise)}
.gap{color:var(--gap)}
mark{background:rgba(94,224,198,.25);color:#fff;border-radius:3px}
::selection{background:rgba(94,224,198,.28)}
::-webkit-scrollbar{width:10px;height:10px}
::-webkit-scrollbar-thumb{background:rgba(255,255,255,.09);border-radius:10px;border:2px solid var(--bg)}

/* diagram sekwencji */
.seq{margin:18px 0 26px}.seq figcaption{font-size:12px;font-weight:650;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin-bottom:8px}
.seqwrap{overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:var(--card);padding:14px 10px}.seqwrap svg{display:block;min-width:720px;max-width:100%;height:auto}
.sq-box{fill:var(--raise);stroke:rgba(94,224,198,.35);stroke-width:1}.sq-boxt{fill:var(--fg);font:600 13.5px ui-sans-serif,system-ui,sans-serif;text-anchor:middle}
.sq-life{stroke:rgba(255,255,255,.12);stroke-width:1;stroke-dasharray:4 5}.sq-arrow{stroke:var(--accent);stroke-width:1.6}.sq-head{fill:var(--accent)}
.sq-txt{fill:#dfe4ea;font:500 13px ui-sans-serif,system-ui,sans-serif}.sq-num{fill:var(--accent-dim);stroke:rgba(94,224,198,.5)}.sq-numt{fill:var(--accent);font:700 11px ui-sans-serif,system-ui,sans-serif;text-anchor:middle}
.sq-chip{fill:rgba(143,184,255,.10);stroke:rgba(143,184,255,.25)}.sq-chipt{fill:#9fd4ff;font:500 11px ui-monospace,SFMono-Regular,Menlo,monospace}
a:hover .sq-chip{fill:rgba(143,184,255,.2)}.sq-note{fill:rgba(242,196,107,.07);stroke:rgba(242,196,107,.28)}.sq-notet{fill:#e9d6a8;font:500 12.5px ui-sans-serif,system-ui,sans-serif}
.sq-bad{fill:var(--gap);font:500 11px ui-monospace,monospace}
.cx-node{fill:var(--raise);stroke:rgba(94,224,198,.4)}.cx-node.muted-node{stroke:rgba(255,255,255,.18);stroke-dasharray:4 4}.cx-nodet{fill:var(--fg);font:600 13.5px ui-sans-serif,system-ui,sans-serif;text-anchor:middle}
.cx-edge{stroke:rgba(94,224,198,.55);stroke-width:1.6}.cx-edge.dashed{stroke:rgba(255,255,255,.28);stroke-dasharray:5 5}.cx-head{fill:rgba(94,224,198,.8)}
.cx-lbl{fill:#12161c;stroke:var(--line2)}.cx-lblt{fill:#d7dde4;font:500 12px ui-sans-serif,system-ui,sans-serif;text-anchor:middle}
article code,article a,.pane a,.props a{overflow-wrap:anywhere}.cols>article,.cols>aside{overflow-wrap:break-word}
@media (max-width:760px){a.tag{white-space:normal}}
"""


def render(data: dict) -> str:
    d = data
    sections = [("graf", _note("Graf", VIEW_GRAF)), ("szukaj", _note("Wyszukiwanie", VIEW_SZUKAJ)),
                ("mapa", view_mapa(d)), ("zrodla", view_zrodla(d)), ("niedostepne", view_niedostepne(d))]
    for dom in d["domains"]:
        sections.append((f"dom--{dom['id']}", view_dom(d, dom)))
        sections += [(f"sub--{s['id']}", view_sub(d, dom, s)) for s in dom["subdomains"]]
    sections += [(f"skill--{n}", view_skill(d, n)) for n in d["skills"]]
    sections += [(f'plik--{f["skill"]}--{f["file"]}', view_file(d, f)) for f in d["files"]]
    sections += [(f"zrodlo--{i}", view_zrodlo(d, i, s)) for i, s in d["sources"].items()]
    sections.append(("start", view_start(d)))   # ostatnia: widoczna domyślnie, ukrywana przez „:target ~ #start”
    body = "\n".join(f'<section id="{_e(i)}">{h}</section>' for i, h in sections)
    js_data = {"version": d["version"], "skills": {n: {"tags": s["tags"]} for n, s in d["skills"].items()},
               "sources": {i: {"title": s["title"], "registry": s["registry"], "cites": len(s["cites"])}
                           for i, s in d["sources"].items()},
               "files": [{"skill": f["skill"], "file": f["file"], "title": f["title"], "text": f["text"]} for f in d["files"]],
               "graph": d["graph"]}
    blob = json.dumps(js_data, ensure_ascii=False).replace("</", "<\\/")
    return (PAGE.replace("__CSS__", CSS).replace("__TREE__", tree(d)).replace("__BODY__", body).replace("__DATA__", blob)
            .replace("__VER__", _e(f'wiedza {d["version"]} · taksonomia {d["taxonomy_version"]} · tylko podgląd'))
            .replace("__GRAPH__", GRAPH_JS))


GRAPH_JS = r"""function initGraf(){
  const cv=document.getElementById('gc'),ctx=cv.getContext('2d'),css=getComputedStyle(document.documentElement),col=v=>css.getPropertyValue(v).trim();
  const PAL=['#1f77b4','#d62728','#2ca02c','#9467bd','#ff7f0e','#17becf','#8c564b','#e377c2','#bcbd22','#7f7f7f','#393b79','#637939'];
  const regs=[...new Set(Object.values(D.sources).map(s=>s.registry))].sort(),rc=r=>PAL[regs.indexOf(r)%PAL.length];
  $('#glegend').innerHTML=regs.map(r=>`<span class="pill"><span style="color:${rc(r)}">●</span> ${esc(r)}</span>`).join(' ')+' <span class="pill"><span style="color:'+col('--accent')+'">●</span> skill</span>';
  let nodes,links,byId;
  function build(){
    const min=Math.max(1,+$('#gmin').value||1),ss=$('#gss').checked,keep=new Set();
    links=D.graph.skill_doc.filter(l=>l[2]>=min).map(([a,b,n])=>({a:'s:'+a,b:'d:'+b,n,t:'sd'}));
    if(ss)links=links.concat(D.graph.skill_skill.map(([a,b,n])=>({a:'s:'+a,b:'s:'+b,n,t:'ss'})));
    links.forEach(l=>{keep.add(l.a);keep.add(l.b)});Object.keys(D.skills).forEach(s=>keep.add('s:'+s));
    const old=byId||{};byId={};nodes=[];
    for(const id of keep){const sk=id.startsWith('s:'),key=id.slice(2),o=old[id];
      const w=sk?D.skills[key].tags:D.sources[key].cites.length;
      const n={id,key,sk,label:key,r:sk?9+Math.sqrt(w)/2.2:3+Math.sqrt(w)/1.6,color:sk?col('--accent'):rc(D.sources[key].registry),
        x:o?o.x:(Math.random()-.5)*600,y:o?o.y:(Math.random()-.5)*600,vx:0,vy:0};nodes.push(n);byId[id]=n}
    links.forEach(l=>{l.s=byId[l.a];l.d=byId[l.b]});
    const sks=nodes.filter(n=>n.sk).sort((a,b)=>a.key.localeCompare(b.key)),R=320;
    sks.forEach((n,i)=>{const a=2*Math.PI*i/sks.length-Math.PI/2;n.fx=R*Math.cos(a);n.fy=R*Math.sin(a);if(!old[n.id]){n.x=n.fx;n.y=n.fy}});
    $('#ginfo').textContent=`${nodes.filter(n=>n.sk).length} skilli · ${nodes.filter(n=>!n.sk).length} dokumentów · ${links.length} krawędzi`;
    alpha=1}
  let alpha=1,view={x:0,y:0,k:1},hover=null,drag=null,moved=false,raf;
  function tick(){
    const N=nodes.length;
    for(let i=0;i<N;i++)for(let j=i+1;j<N;j++){const a=nodes[i],b=nodes[j];let dx=b.x-a.x,dy=b.y-a.y,d2=dx*dx+dy*dy+.01;
      const f=(a.sk&&b.sk?9000:a.sk||b.sk?1800:500)/d2,d=Math.sqrt(d2);dx/=d;dy/=d;a.vx-=f*dx;a.vy-=f*dy;b.vx+=f*dx;b.vy+=f*dy}
    for(const l of links){const a=l.s,b=l.d;let dx=b.x-a.x,dy=b.y-a.y,d=Math.sqrt(dx*dx+dy*dy)+.01;
      const want=l.t==='ss'?260:120,k=(l.t==='ss'?.004:.012)*Math.min(3,1+Math.log(l.n));const f=(d-want)*k;a.vx+=f*dx/d;a.vy+=f*dy/d;b.vx-=f*dx/d;b.vy-=f*dy/d}
    for(const n of nodes){if(n===drag)continue;if(n.sk){n.x+=(n.fx-n.x)*.2;n.y+=(n.fy-n.y)*.2;n.vx=n.vy=0;continue}
      n.vx-=n.x*.002;n.vy-=n.y*.002;n.x+=n.vx*alpha;n.y+=n.vy*alpha;n.vx*=.6;n.vy*=.6}
    alpha=Math.max(.02,alpha*.985)}
  function draw(){
    const dpr=devicePixelRatio||1,w=cv.clientWidth,h=cv.clientHeight;if(cv.width!==w*dpr){cv.width=w*dpr;cv.height=h*dpr}
    ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);ctx.translate(w/2+view.x,h/2+view.y);ctx.scale(view.k,view.k);
    const nb=new Set();if(hover){nb.add(hover);links.forEach(l=>{if(l.s===hover)nb.add(l.d);if(l.d===hover)nb.add(l.s)})}
    for(const l of links){const on=!hover||l.s===hover||l.d===hover;ctx.globalAlpha=on?(hover?.8:.35):.06;ctx.strokeStyle=l.t==='ss'?col('--muted'):l.d.color;
      ctx.lineWidth=(l.t==='ss'?1:Math.min(5,.6+Math.log(1+l.n)))/view.k;ctx.setLineDash(l.t==='ss'?[6/view.k,4/view.k]:[]);ctx.beginPath();ctx.moveTo(l.s.x,l.s.y);ctx.lineTo(l.d.x,l.d.y);ctx.stroke()}
    ctx.setLineDash([]);
    for(const n of nodes){ctx.globalAlpha=!hover||nb.has(n)?1:.15;ctx.fillStyle=n.color;ctx.beginPath();ctx.arc(n.x,n.y,n.r,0,7);ctx.fill();
      if(n.sk||nb.has(n)&&hover||view.k>1.6){ctx.font=`${n.sk?'600 ':''}${(n.sk?13:11)/view.k}px system-ui`;const tw=ctx.measureText(n.label).width,left=n.sk&&n.x<0;
        const tx=left?n.x-n.r-4/view.k-tw:n.x+n.r+4/view.k,ty=n.y+4/view.k;ctx.lineWidth=3/view.k;ctx.strokeStyle=col('--card');ctx.strokeText(n.label,tx,ty);ctx.fillStyle=col('--fg');ctx.fillText(n.label,tx,ty)}}
    ctx.globalAlpha=1;
    if(hover){const t=hover.sk?`${hover.key}: ${D.skills[hover.key].tags} znaczników`:`${hover.key}: ${D.sources[hover.key].title} · ${D.sources[hover.key].cites.length} cytowań`;
      ctx.setTransform(dpr,0,0,dpr,0,0);ctx.font='12px system-ui';const tw=ctx.measureText(t).width;ctx.fillStyle=col('--bg');ctx.fillRect(8,8,Math.min(tw+12,w-16),22);ctx.fillStyle=col('--fg');ctx.fillText(t,14,23)}}
  function loop(){tick();draw();raf=requestAnimationFrame(loop)}
  const pt=e=>{const r=cv.getBoundingClientRect();return{x:(e.clientX-r.left-cv.clientWidth/2-view.x)/view.k,y:(e.clientY-r.top-cv.clientHeight/2-view.y)/view.k}};
  const at=p=>{let best=null,bd=1e9;for(const n of nodes){const d=Math.hypot(n.x-p.x,n.y-p.y);if(d<n.r+4/view.k&&d<bd){best=n;bd=d}}return best};
  let pan=null;
  cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);moved=false;const n=at(pt(e));if(n){drag=n}else pan={x:e.clientX-view.x,y:e.clientY-view.y}};
  cv.onpointermove=e=>{const p=pt(e);if(drag){drag.x=p.x;drag.y=p.y;moved=true;alpha=Math.max(alpha,.3)}else if(pan){view.x=e.clientX-pan.x;view.y=e.clientY-pan.y;moved=true}else{hover=at(p);cv.style.cursor=hover?'pointer':'grab'}};
  cv.onpointerup=e=>{if(drag&&drag.sk&&moved){drag.fx=drag.x;drag.fy=drag.y}if(drag&&!moved)location.hash=drag.sk?'#skill--'+drag.key:'#zrodlo--'+drag.key;drag=null;pan=null};
  cv.onwheel=e=>{e.preventDefault();const k=Math.min(6,Math.max(.2,view.k*(e.deltaY<0?1.12:1/1.12)));view.k=k};
  view.k=Math.min(1,cv.clientHeight/(2*320+200),cv.clientWidth/(2*320+520));
  $('#gss').onchange=build;$('#gmin').onchange=build;build();loop();G.stop=()=>{cancelAnimationFrame(raf);G.stop=null}}
"""

PAGE = r"""<!doctype html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>EV Intelligence</title><style>__CSS__</style>
<script>document.documentElement.classList.add('js')</script></head><body>
<header><b>EV Intelligence</b><span class="muted">__VER__</span>
<input class="js-on" type="search" id="q" placeholder="Szukaj w treści…" aria-label="Szukaj">
</header>
<div class="app"><details class="treewrap" open><summary>Kategorie i skille</summary>__TREE__</details>
<main>
__BODY__
</main></div>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);
const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
D.sources=Object.fromEntries(Object.entries(D.sources).map(([k,v])=>[k,Object.assign({},v,{cites:{length:v.cites}})]));
function szukaj(q){
  q=q.trim();const out=$('#wyniki');if(q.length<2){out.innerHTML='<p class="muted">Wpisz co najmniej 2 znaki.</p>';return}
  const words=q.toLowerCase().split(/\s+/).filter(Boolean),hits=[];
  for(const f of D.files){const low=f.text.toLowerCase();if(words.every(w=>low.includes(w))){const i=low.indexOf(words[0]);hits.push([f,f.text.slice(Math.max(0,i-90),i+200)])}}
  const re=new RegExp('('+words.map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|')+')','gi');
  out.innerHTML=`<p class="muted">${esc(q)}: ${hits.length} plików</p>`+hits.map(([f,snip])=>`<div class="hit"><a href="#plik--${esc(f.skill)}--${esc(f.file)}">${esc(f.skill)} / ${esc(f.file.replace(/\.md$/,''))}</a> <span class="muted">— ${esc(f.title)}</span><br><span class="muted">…${esc(snip).replace(re,'<mark>$1</mark>')}…</span></div>`).join('')}
let tm;$('#q').addEventListener('input',e=>{clearTimeout(tm);tm=setTimeout(()=>{szukaj(e.target.value);if(location.hash!=='#szukaj')location.hash='#szukaj'},250)});
const G={};
__GRAPH__
function markTree(){
  document.querySelectorAll('.tree a.cur').forEach(a=>a.classList.remove('cur'));
  const h=location.hash||'#start',a=[...document.querySelectorAll('.tree a')].find(x=>x.getAttribute('href')===decodeURIComponent(h));
  if(a){a.classList.add('cur');let p=a.parentElement;while(p&&!p.classList.contains('tree')){if(p.tagName==='DETAILS')p.open=true;p=p.parentElement}
    const r=a.getBoundingClientRect(),w=document.querySelector('.treewrap');if(w&&(r.top<60||r.bottom>innerHeight))a.scrollIntoView({block:'center'})}}
function onHash(){if(location.hash==='#graf'){if(!G.stop)initGraf()}else if(G.stop)G.stop();markTree();window.scrollTo(0,0)}
if(matchMedia('(max-width:760px)').matches)document.querySelector('.treewrap').open=false;
addEventListener('hashchange',onHash);onHash();
</script></body></html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="plik wynikowy HTML")
    a = ap.parse_args(argv)
    data = build_data(ROOT)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(data), encoding="utf-8")
    n_tags = sum(s["tags"] for s in data["skills"].values())
    print(f"✓ {out} — {len(data['skills'])} skilli, {len(data['files'])} plików, {n_tags} znaczników, "
          f"{len(data['sources'])} dokumentów, {len(data['unavailable'])} wpisów niedostępnych")
    return 0


if __name__ == "__main__":
    sys.exit(main())
