"""Document helpers and data access for the final report.

The report format follows the approved proposal: US Letter, Times New Roman 12 pt, black text only,
plain single-line tables with no shading, bold "Table n." / "Figure n." captions, numbered headings,
a TOC with page numbers, and APA 7 references.

Every number in the report comes through `Data` (summary.json, the CSV tables, the config and the
evidence files). Nothing here types a result by hand.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).parent
RESULTS = ROOT / "study" / "results"
EVIDENCE = HERE / "evidence"
BLACK = RGBColor(0, 0, 0)
FONT = "Times New Roman"

# ---------------------------------------------------------------- data


class Data:
    """Read-only access to everything the report quotes."""

    def __init__(self) -> None:
        self.S: dict[str, Any] = json.loads((RESULTS / "summary.json").read_text(encoding="utf8"))
        self.cfg: dict[str, Any] = yaml.safe_load((ROOT / "study" / "config.yaml").read_text(encoding="utf8"))
        self.tuned: dict[str, Any] = json.loads((RESULTS / "tuned_params.json").read_text(encoding="utf8"))
        self.T = {p.stem.split("_")[0]: pd.read_csv(p) for p in (RESULTS / "tables").glob("T*.csv")}
        self.pilot_T1 = pd.read_csv(ROOT / "study" / "pilot_reference" / "T1_overall_stability.csv")
        self.refs = {r["key"]: r for r in json.loads((HERE / "references.json").read_text(encoding="utf8"))}
        check = json.loads((EVIDENCE / "references_check.json").read_text(encoding="utf8"))
        bad = [c["key"] for c in check if not c["ok"]]
        if bad or {c["key"] for c in check} != set(self.refs):
            raise SystemExit(f"references not verified: {bad or 'run report/verify_refs.py'}")
        self.refcheck = check
        ext = ROOT / "study" / "extension"  # the extension study, reported only once it has finished
        self.ext: dict[str, Any] | None = None
        if (ext / "summary.json").exists():
            self.ext = {
                "S": json.loads((ext / "summary.json").read_text(encoding="utf8")),
                "T": {  # tables that do not apply to the extension (e.g. MAR/KNN checks) are written empty
                    p.stem.split("_")[0]: pd.read_csv(p)
                    for p in (ext / "tables").glob("T*.csv")
                    if p.stat().st_size > 2
                },
                "cfg": yaml.safe_load((ROOT / "study" / "extension.yaml").read_text(encoding="utf8")),
                "figs": ext / "figures",
            }
        sus = EVIDENCE / "sus.json"  # written by report/sus.py only when real responses exist
        self.sus: dict[str, Any] | None = json.loads(sus.read_text(encoding="utf8")) if sus.exists() else None

    def t(self, name: str) -> pd.DataFrame:
        return self.T[name].copy()

    def ev(self, name: str) -> Any:
        return json.loads((EVIDENCE / name).read_text(encoding="utf8"))


# ---------------------------------------------------------------- formatting


def _fixed(x: float, d: int) -> str:
    out = f"{x:.{d}f}"
    return out[1:] if out.startswith("-") and float(out) == 0 else out  # never "-0.00"


def f3(x: float) -> str:
    return _fixed(x, 3)


def f2(x: float) -> str:
    return _fixed(x, 2)


def f1(x: float) -> str:
    return f"{x:.1f}"


def pct(x: float, d: int = 1) -> str:
    return f"{x:.{d}f}%"


def pval(p: float) -> str:
    """APA style: no leading zero, exact to three decimals, '< .001' below that."""
    if p < 0.001:
        return "p < .001"
    return "p = " + f"{p:.3f}".lstrip("0")


def pnum(p: float) -> str:
    """p for a table cell."""
    return "< .001" if p < 0.001 else f"{p:.3f}".lstrip("0")


def sci(p: float) -> str:
    """Very small p written out, e.g. 3 × 10⁻²⁹."""
    e = math.floor(math.log10(p))
    m = p / 10**e
    sup = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
    return f"{m:.1f} × 10{str(e).translate(sup)}"


def words(n: int) -> str:
    small = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
    return small[n] if 0 <= n < len(small) else str(n)


def join(items: Sequence[str], conj: str = "and") -> str:
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + f" {conj} " + items[-1]


def check(cond: bool, msg: str) -> None:
    """Guard a sentence whose wording depends on the data: if the data change, fail instead of lying."""
    if not cond:
        raise SystemExit(f"report wording no longer matches the data: {msg}")


# ---------------------------------------------------------------- document


def _font(run, size: float | None = None, bold: bool | None = None, italic: bool | None = None) -> None:
    run.font.name = FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    run.font.color.rgb = BLACK
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def _style(
    doc,
    name: str,
    size: float,
    bold: bool = False,
    italic: bool = False,
    before: float = 0,
    after: float = 6,
    keep_next: bool = False,
) -> None:
    s = doc.styles[name]
    s.font.name = FONT
    s.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    s.element.rPr.rFonts.set(qn("w:ascii"), FONT)
    s.element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
    s.font.size = Pt(size)
    s.font.bold = bold
    s.font.italic = italic
    s.font.color.rgb = BLACK
    pf = s.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.keep_with_next = keep_next


def add_field(paragraph, instr: str, placeholder: str = "") -> None:
    """A complex field (TOC, PAGE, SEQ …); Word fills it in when fields are updated."""

    def fld(kind: str):
        e = OxmlElement("w:fldChar")
        e.set(qn("w:fldCharType"), kind)
        return e

    r = paragraph.add_run()
    r._r.append(fld("begin"))
    r2 = paragraph.add_run()
    t = OxmlElement("w:instrText")
    t.set(qn("xml:space"), "preserve")
    t.text = f" {instr} "
    r2._r.append(t)
    r3 = paragraph.add_run()
    r3._r.append(fld("separate"))
    r4 = paragraph.add_run(placeholder)
    _font(r4)
    r5 = paragraph.add_run()
    r5._r.append(fld("end"))
    for x in (r, r2, r3, r5):
        _font(x)


def _borders(table) -> None:
    """Plain single 0.5 pt lines on every edge, as in the proposal's tables."""
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:color"), "000000")
        b.append(e)
    tblPr.append(b)


def _repeat_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    e = OxmlElement("w:tblHeader")
    e.set(qn("w:val"), "true")
    trPr.append(e)


def _no_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


Part = str | tuple[str, str]  # "text" or ("b"/"i"/"bi", "text")


@dataclass
class Report:
    numbers: dict[str, int] = field(default_factory=dict)  # from the first pass: key -> table/figure number
    cited: list[str] = field(default_factory=list)
    refs: dict[str, dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.doc = Document()
        self.counter = {"Table": 0, "Figure": 0}
        self.made: dict[str, int] = {}
        self._break = False  # a pending page break goes on the next paragraph, so breaks never stack
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Inches(8.5), Inches(11)
        sec.left_margin = sec.right_margin = Inches(0.9)
        sec.top_margin = sec.bottom_margin = Inches(0.8)
        sec.different_first_page_header_footer = True
        d = self.doc
        _style(d, "Normal", 12, after=6)
        d.styles["Normal"].paragraph_format.line_spacing = 1.15
        _style(d, "Heading 1", 14, bold=True, before=18, after=8, keep_next=True)
        _style(d, "Heading 2", 12, bold=True, before=12, after=6, keep_next=True)
        _style(d, "Heading 3", 12, bold=True, italic=True, before=10, after=4, keep_next=True)
        _style(d, "List Bullet", 12, after=3)
        _style(d, "List Number", 12, after=3)
        _style(d, "Caption", 10, bold=True, before=6, after=6, keep_next=True)
        footer = sec.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_field(footer, "PAGE", "1")

    def _par(self, style: str | None = None):
        par = self.doc.add_paragraph(style=style)
        if self._break:
            par.paragraph_format.page_break_before = True
            self._break = False
        return par

    # -- text
    def runs(self, par, parts: Iterable[Part], size: float | None = None) -> None:
        for part in parts:
            kind, text = ("", part) if isinstance(part, str) else part
            r = par.add_run(text)
            _font(r, size, bold="b" in kind or None, italic="i" in kind or None)

    def p(
        self,
        *parts: Part,
        align: str | None = None,
        size: float | None = None,
        style: str | None = None,
        before: float | None = None,
        after: float | None = None,
    ):
        par = self._par(style)
        self.runs(par, parts, size)
        if align:
            par.alignment = {
                "center": WD_ALIGN_PARAGRAPH.CENTER,
                "right": WD_ALIGN_PARAGRAPH.RIGHT,
                "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
            }[align]
        if before is not None:
            par.paragraph_format.space_before = Pt(before)
        if after is not None:
            par.paragraph_format.space_after = Pt(after)
        return par

    def h(self, level: int, text: str):
        par = self._par(f"Heading {level}")
        self.runs(par, [text])
        return par

    def bullets(self, items: Iterable[Part | Sequence[Part]], numbered: bool = False) -> None:
        for i, it in enumerate(items, 1):
            parts = [it] if isinstance(it, str | tuple) else list(it)
            if numbered:  # literal numbers: Word's list numbering would run on across lists
                par = self._par("Normal")
                par.paragraph_format.left_indent = Inches(0.35)
                par.paragraph_format.first_line_indent = Inches(-0.25)
                par.paragraph_format.space_after = Pt(3)
                self.runs(par, [f"{i}.\t", *parts])
            else:
                self.runs(self._par("List Bullet"), parts)

    def page_break(self) -> None:
        self._break = True

    def new_section(self) -> None:
        self.doc.add_section(WD_SECTION.NEW_PAGE)

    # -- citations
    def c(self, *keys: str, narrative: bool = False) -> str:
        """APA in-text citation; records the keys so only cited works reach the reference list."""
        for k in keys:
            if k not in self.refs:
                raise SystemExit(f"unknown reference {k}")
            if k not in self.cited:
                self.cited.append(k)
        labels = [self.refs[k]["cite"] for k in keys]
        if narrative:
            return join([re.sub(r", (\d{4}\w?)$", r" (\1)", lab) for lab in labels])
        return "(" + "; ".join(labels) + ")"

    # -- numbering and cross-references (two passes: the first records numbers, the second uses them)
    def ref(self, key: str) -> str:
        return str(self.numbers.get(key, "?"))

    def _caption(self, kind: str, key: str, text: str, center: bool):
        self.counter[kind] += 1
        n = self.counter[kind]
        self.made[key] = n
        par = self._par("Caption")
        if center:
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = par.add_run(f"{kind} ")
        _font(r, 10, bold=True)
        add_field(par, f"SEQ {kind} \\* ARABIC", str(n))
        for run in par.runs[1:]:
            _font(run, 10, bold=True)
        r = par.add_run(f". {text}")
        _font(r, 10, bold=True)
        return par

    def table(
        self,
        key: str,
        caption: str,
        header: Sequence[str],
        rows: Sequence[Sequence[Any]],
        widths: Sequence[float] | None = None,
        note: str | None = None,
        size: float = 10,
        align_right_from: int | None = 1,
    ) -> None:
        self._caption("Table", key, caption, center=False)
        t = self.doc.add_table(rows=1, cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        _borders(t)
        total = 6.7
        widths = widths or [total / len(header)] * len(header)
        for i, h in enumerate(header):
            cell = t.rows[0].cells[i]
            cell.width = Inches(widths[i])
            par = cell.paragraphs[0]
            self.runs(par, [("b", str(h))], size)
            if align_right_from is not None and i >= align_right_from:
                par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _repeat_header(t.rows[0])
        for row in rows:
            cells = t.add_row().cells
            _no_split(t.rows[-1])
            for i, v in enumerate(row):
                cells[i].width = Inches(widths[i])
                par = cells[i].paragraphs[0]
                self.runs(par, [v] if isinstance(v, tuple) else [str(v)], size)
                if align_right_from is not None and i >= align_right_from:
                    par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        keep = len(t.rows) <= 16  # a short table stays on one page with its caption
        for i, row in enumerate(t.rows):
            for cell in row.cells:
                for par in cell.paragraphs:
                    par.paragraph_format.space_after = Pt(0)
                    par.paragraph_format.line_spacing = 1.0
                    par.paragraph_format.keep_with_next = keep and i < len(t.rows) - 1
        if note:
            self.p(("i", "Note. "), note, size=10, before=3)
        else:
            self.p("", after=4)

    def figure(self, key: str, path: Path, caption: str, width: float = 6.2, note: str | None = None) -> None:
        par = self._par()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.keep_with_next = True
        par.add_run().add_picture(str(path), width=Inches(width))
        self._caption("Figure", key, caption, center=True)
        self.doc.paragraphs[-1].paragraph_format.keep_with_next = False
        if note:
            self.p(("i", "Note. "), note, size=10)

    def toc(self, title: str, instr: str, placeholder: str) -> None:
        self.p(("b", title), size=14, after=8)
        add_field(self._par(), instr, placeholder)

    def references(self) -> None:
        for k in sorted(self.cited, key=lambda k: self.refs[k]["apa"].lower()):
            r = self.refs[k]
            link = f"https://doi.org/{r['doi']}" if "doi" in r else r["url"]
            par = self.p(r["apa"] + " " + link)
            par.paragraph_format.left_indent = Inches(0.5)
            par.paragraph_format.first_line_indent = Inches(-0.5)
