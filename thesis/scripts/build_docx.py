"""Build a Word (.docx) version of the thesis from the LaTeX source.

Requires: a completed LaTeX build (main.aux supplies figure, table and
equation numbers), pandoc, python-docx, and PNG renders of the diagrams
and charts in <work>/png (see render_images()). Run from thesis/:

    python3 scripts/build_docx.py
"""
import copy
import re
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

T = Path(__file__).resolve().parent.parent
WORK = Path(sys.argv[1]) if len(sys.argv) > 1 else T / "docx"
PNG = WORK / "png"
OUT = T / "thesis.docx"
FONT = "Times New Roman"


# ----------------------------------------------------------------- inputs
def macros():
    d = {}
    for m in re.finditer(r"\\newcommand\{\\(\w+)\}\{(.*)\}", (T / "details.tex").read_text()):
        d[m.group(1)] = m.group(2)
    # resolve nested macros such as \AuthorName
    for k, v in d.items():
        d[k] = re.sub(r"\\(\w+)(\{\})?", lambda mm: d.get(mm.group(1), mm.group(0)), v)
    d["Session"] = d["Session"].replace("--", "\u2013")
    return d


def labels():
    lab = {}
    for m in re.finditer(r"\\newlabel\{([^}]+)\}\{\{([^}]*)\}", (T / "main.aux").read_text()):
        lab[m.group(1)] = m.group(2)
    return lab


# ------------------------------------------------------------ preprocessor
def preprocess(lab):
    files = ["ch1_introduction", "ch2_literature", "ch3_methodology", "ch4_results",
             "ch5_conclusion"]
    src = "\n".join((T / "chapters" / f"{f}.tex").read_text() for f in files)
    src += "\n\\chapter*{REFERENCES}\n\nREFSHERE\n\n"
    app = (T / "chapters" / "appendices.tex").read_text()
    app = app.replace("\\renewcommand{\\chaptertitlename}{Appendix}", "")
    src += "\nAPPENDIXSTART\n" + app

    src = re.sub(r"(?m)^\s*%.*$", "", src)              # comment lines
    src = re.sub(r"(?<!\\)%.*$", "", src, flags=re.M)   # trailing comments

    # headings with explicit numbers
    chap = 0
    appx = False
    sec = sub = 0
    out = []
    for line in src.split("\n"):
        if line.strip() == "APPENDIXSTART":
            appx, chap = True, 0
            continue
        m = re.match(r"\\chapter\{(.+)\}", line)
        if m:
            chap += 1
            sec = sub = 0
            num = chr(64 + chap) if appx else str(chap)
            kind = "APPENDIX" if appx else "CHAPTER"
            out.append(f"\\chapter*{{{kind} {num}\\\\ {m.group(1).upper()}}}")
            continue
        m = re.match(r"\\section\{(.+)\}", line)
        if m:
            sec += 1
            sub = 0
            num = chr(64 + chap) if appx else str(chap)
            out.append(f"\\section*{{{num}.{sec}\u2003{m.group(1)}}}")
            continue
        m = re.match(r"\\subsection\{(.+)\}", line)
        if m:
            sub += 1
            num = chr(64 + chap) if appx else str(chap)
            out.append(f"\\subsection*{{{num}.{sec}.{sub}\u2003{m.group(1)}}}")
            continue
        out.append(line)
    src = "\n".join(out)

    # equations: keep the chapter-based number beside the formula
    def eq(m):
        body = m.group(1)
        k = re.search(r"\\label\{([^}]+)\}", body)
        body = re.sub(r"\\label\{[^}]+\}", "", body).strip()
        num = lab.get(k.group(1), "?") if k else ""
        return f"\\[ {body} \\qquad ({num}) \\]"
    src = re.sub(r"\\begin\{equation\}(.*?)\\end\{equation\}", eq, src, flags=re.S)

    # figures and tables: numbered, bold captions; images as PNG
    def floatenv(m):
        env, body = m.group(1), m.group(2)
        k = re.search(r"\\label\{([^}]+)\}", body)
        num = lab.get(k.group(1), "?") if k else "?"
        body = re.sub(r"\\input\{diagrams/(\w+)\}",
                      lambda mm: f"\\includegraphics{{{mm.group(1)}.png}}", body)
        body = re.sub(r"\\includegraphics(\[[^]]*\])?\{figures/(\w+)\.pdf\}",
                      lambda mm: f"\\includegraphics{{{mm.group(2)}.png}}", body)
        word = "Fig." if env == "figure" else "Table"

        def cap(cm):
            return f"\\caption{{\\textbf{{{word} {num}.}} {cm.group(1)}}}"
        body = re.sub(r"\\caption(?:\[[^]]*\])?\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}", cap, body)
        body = re.sub(r"\\label\{[^}]+\}", "", body)
        return f"\\begin{{{env}}}{body}\\end{{{env}}}"
    src = re.sub(r"\\begin\{(figure|table)\}(?:\[[^]]*\])?(.*?)\\end\{\1\}", floatenv, src, flags=re.S)

    # tabularx -> tabular
    src = re.sub(r"\\begin\{tabularx\}\{[^}]*\}\{([^}]*)\}",
                 lambda m: "\\begin{tabular}{" + m.group(1).replace("X", "l") + "}", src)
    src = src.replace("\\end{tabularx}", "\\end{tabular}")
    src = re.sub(r"@\{[^}]*\}", "", src)

    def notes(m):
        body = m.group(0)
        found = []

        def grab(mm):
            found.append(mm.group(1))
            return ""
        body = re.sub(r"\\multicolumn\{\d+\}\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}\{\\footnotesize\s*"
                      r"((?:[^{}]|\{[^{}]*\})*)\}\s*(\\\\)?", grab, body)
        if found:
            body = body.replace("\\end{tabular}",
                                "\\end{tabular}\n\n\\textit{Note.} " + " ".join(found) + "\n")
        return body
    src = re.sub(r"\\begin\{table\}.*?\\end\{table\}", notes, src, flags=re.S)

    # cross-references
    src = re.sub(r"\\ref\{([^}]+)\}", lambda m: lab.get(m.group(1), "??"), src)

    # layout-only commands
    for pat in [r"\\singlespacing", r"\\doublespacing", r"\\small\b", r"\\footnotesize\b",
                r"\\setlength\{[^}]*\}\{[^}]*\}", r"\\centering", r"\\begin\{singlespace\}",
                r"\\end\{singlespace\}", r"\\phantomsection", r"\\clearpage", r"\\FloatBarrier",
                r"\\newpage"]:
        src = re.sub(pat, "", src)
    src = re.sub(r"\\begin\{(enumerate|description|itemize)\}\[[^]]*\]", r"\\begin{\1}", src)
    src = re.sub(r"\\q?quad\b", " ", src)
    src = src.replace("\\LaTeX{}", "LaTeX").replace("\\LaTeX", "LaTeX")

    header = r"""
\newcommand{\lamstar}{\lambda^{*}}
\newcommand{\cmark}{✓}
\newcommand{\xmark}{–}
\newcommand{\pmark}{○}
\newcommand{\CovSfour}{34.5}
"""
    # \lamstar is used both in and out of math mode
    src = re.sub(r"\\\[(.*?)\\\]", lambda m: "\\[" + re.sub(r"\\lamstar(\{\})?", r"\\lambda^{*}", m.group(1)) + "\\]",
                 src, flags=re.S)
    parts = re.split(r"(?<!\\)\$", src)
    for i, part in enumerate(parts):
        rep = r"\\lambda^{*}" if i % 2 else r"$\\lambda^{*}$"
        parts[i] = re.sub(r"\\lamstar(\{\})?", rep, part)
    src = "$".join(parts)
    return header + src


# ------------------------------------------------------------ front matter
def raw(xml):
    return "\n```{=openxml}\n" + xml + "\n```\n"


PAGEBREAK = raw('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')


def field(instr, placeholder):
    return raw(
        '<w:p><w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'
        f'<w:r><w:instrText xml:space="preserve"> {instr} </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f'<w:r><w:t>{placeholder}</w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')


def div(style, text):
    return f'\n::: {{custom-style="{style}"}}\n{text}\n:::\n'


def front(d):
    graduate = "\\graduatetrue" in (T / "details.tex").read_text()
    md = []
    # cover
    md += [div("Spacer Large", "\u00a0"), div("Cover Title", f"**{d['ThesisTitle']}**"),
           div("Spacer", "\u00a0"), div("Center Text", "by"),
           div("Center Bold", d["AuthorOne"]), div("Center Bold", d["AuthorTwo"]),
           div("Spacer Large", "\u00a0"), div("Center Text", d["Department"]),
           div("Center Bold", d["UniversityUpper"]), div("Center Text", d["DefenceMonthYear"]),
           PAGEBREAK, div("Center Text", "\u00a0"), PAGEBREAK]
    # title page (Annex-I)
    md += [div("Spacer Large", "\u00a0"), div("Center Bold", d["ThesisTitle"]),
           div("Spacer", "\u00a0"), div("Center Text", "by"), div("Spacer Small", "\u00a0"),
           div("Center Text", d["AuthorOne"]), div("Center Text", d["AuthorTwo"]),
           div("Spacer", "\u00a0"), div("Center Text", d["DegreeName"].upper()),
           div("Spacer Large", "\u00a0"), div("Center Text", d["Department"]),
           div("Center Text", d["UniversityUpper"]), div("Center Text", d["DefenceMonthYear"].upper()),
           "\nSECTMARK_TITLE\n"]
    # approval
    md += ["\n# APPROVAL\n",
           div("Body Single",
               f"The thesis titled **\u201c{d['ThesisTitle']}\u201d** submitted by {d['AuthorOne']} "
               f"(ID: {d['IDOne']}) and {d['AuthorTwo']} (ID: {d['IDTwo']}), Session {d['Session']}, "
               f"has been accepted as satisfactory in partial fulfilment of the requirement for the "
               f"degree of {d['DegreeNameLower']} on {d['DefenceDate']}.")]
    sup = f"{d['SupervisorName']}\\\n{d['SupervisorDesignation']}, Department of CSE, BUP"
    if graduate:
        md += [div("Center Bold", "BOARD OF EXAMINERS"), "\n"]
        rows = [(sup, "Chairman\\\n(Supervisor)"),
                (f"{d['ChairmanName']}\\\n[Designation & Address]", "Member\\\n(Ex-officio)"),
                (f"{d['InternalOneName']}\\\n[Designation & Address]", "Member"),
                (f"{d['InternalTwoName']}\\\n[Designation & Address]", "Member"),
                (f"{d['ExternalName']}\\\n[Designation & Address]", "Member\\\n(External)")]
        for i, (who, role) in enumerate(rows, 1):
            role = role.replace("\\\n", " ")
            md.append(div("Signature Block",
                          f"{i}.\u2003" + "\\_" * 26 + f"\u2003**{role}**\\\n\u2003\u2003{who.replace(chr(92) + chr(10), chr(92) + chr(10) + chr(8195) * 2)}"))
    else:
        md += [div("Spacer Large", "\u00a0"), div("Center Text", "\\_" * 30),
               div("Center Text", "Signature of the Supervisor"), div("Spacer", "\u00a0"),
               div("Center Text", d["SupervisorName"]), div("Center Text", d["SupervisorDesignation"]),
               div("Center Text", d["Department"]), div("Center Text", d["University"] + " (BUP)")]
    md.append(PAGEBREAK)
    # declaration (Annex-IV)
    md += ["\n# DECLARATION\n",
           div("Body Double",
               "We hereby declare that this thesis is our original work and it has been written by us "
               "in its entirety. We have duly acknowledged all the sources of information which have "
               "been used in the thesis. The thesis (fully or partially) has not been submitted for any "
               "degree or diploma in any university or institute previously."),
           div("Spacer Large", "\u00a0"),
           "\n|   |   |\n|:-:|:-:|\n"
           f"| \\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_ | \\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_\\_ |\n"
           f"| {d['AuthorOne']} | {d['AuthorTwo']} |\n| ID: {d['IDOne']} | ID: {d['IDTwo']} |\n",
           div("Spacer", "\u00a0"),
           div("Center Text", d["Department"]), div("Center Text", d["Faculty"]),
           div("Center Text", d["University"]), div("Center Text", d["DeclarationDate"]),
           PAGEBREAK]
    # dedication
    md += [div("Spacer Large", "\u00a0"), div("Spacer Large", "\u00a0"),
           div("Center Italic", "Dedicated to our parents,\\\nwhose patience and quiet sacrifices made "
               "this work possible,\\\nand to our teachers, who taught us to measure before we believe."),
           PAGEBREAK]
    # acknowledgement
    ack = (T / "frontmatter" / "acknowledgement.tex").read_text()
    ack = ack[ack.index("\\doublespacing") + len("\\doublespacing"):ack.index("\\vspace{12mm}")]
    ack = (ack.replace("\\SupervisorName", d["SupervisorName"])
              .replace("\\SupervisorDesignation", d["SupervisorDesignation"])
              .replace("\\Department{}", d["Department"]).replace("\\Department", d["Department"])
              .replace("``", "\u201c").replace("''", "\u201d"))
    md += ["\n# ACKNOWLEDGEMENT\n"] + [div("Body Double", p.strip()) for p in ack.split("\n\n") if p.strip()]
    md += [div("Right Text", f"{d['AuthorOne']}\\\n{d['AuthorTwo']}\\\n{d['DefenceMonthYear']}"), PAGEBREAK]
    # abstract
    ab = (T / "frontmatter" / "abstract.tex").read_text()
    body = ab[ab.index("\\doublespacing") + len("\\doublespacing"):ab.index("\\vspace{6mm}")].strip()
    kw = re.search(r"\\textbf\{Keywords:\}(.*?)\n", ab).group(1).strip()
    md += ["\n# ABSTRACT\n", div("Body Double", body), div("Body Double", f"**Keywords:** {kw}"), PAGEBREAK]
    # lists
    md += [div("Front Heading", "TABLE OF CONTENTS"),
           field('TOC \\o "1-3" \\h \\z \\u', "Open in Word and choose Update Field to build the table of contents."),
           PAGEBREAK, "\n# LIST OF FIGURES\n",
           field('TOC \\h \\z \\t "Image Caption,1"', "Update Field to build the list of figures."),
           PAGEBREAK, "\n# LIST OF TABLES\n",
           field('TOC \\h \\z \\t "Table Caption,1"', "Update Field to build the list of tables."),
           PAGEBREAK, "\n# LIST OF ABBREVIATIONS AND SYMBOLS\n"]
    ab = (T / "frontmatter" / "abbreviations.tex").read_text()
    rows = re.findall(r"^(.+?) & (.+?)\\\\(?:\[2mm\])?$", ab, flags=re.M)
    md.append("\n| Term | Meaning |\n|:--|:--|\n")
    for a, b in rows:
        if a.startswith("\\textbf") or a.startswith("\\multicolumn"):
            continue
        b = b.replace("\\_", "_")
        md.append(f"| {a.replace(chr(92)+'_', '_')} | {b} |\n")
        if a.strip() == "ZTA":
            md.append("| **Symbols** |  |\n")
    md.append("\nSECTMARK_FRONT\n")
    return "".join(md)


# ------------------------------------------------------------ reference doc
def make_reference(path):
    with open(path, "wb") as fh:
        subprocess.run(["pandoc", "--print-default-data-file", "reference.docx"],
                       check=True, stdout=fh)
    doc = Document(str(path))

    class _Styles:
        def __init__(self, styles):
            self.s = styles

        def __getitem__(self, name):
            for x in self.s:
                if x.name == name:
                    return x
            raise KeyError(name)

        def __iter__(self):
            return iter(self.s)

        def add_style(self, *a):
            return self.s.add_style(*a)
    st = _Styles(doc.styles)

    def para_style(name, base="Normal"):
        try:
            return st[name]
        except KeyError:
            s = st.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            s.base_style = st[base]
            return s

    def fmt(s, size=12, bold=None, italic=False, align=None, line=1.0, before=0, after=0,
            indent=None, caps=False, keep=False, color=True):
        f = s.font
        f.name = FONT
        f.size = Pt(size)
        f.bold = bold
        f.italic = italic
        f.all_caps = caps
        if color:
            f.color.rgb = RGBColor(0, 0, 0)
        rpr = s.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rfonts.set(qn(a), FONT)
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if rfonts.get(qn(a)) is not None:
                del rfonts.attrib[qn(a)]
        p = s.paragraph_format
        if align is not None:
            p.alignment = align
        p.line_spacing = line
        p.space_before = Pt(before)
        p.space_after = Pt(after)
        if indent is not None:
            p.first_line_indent = indent
        p.keep_with_next = keep

    J, C, L, R = (WD_ALIGN_PARAGRAPH.JUSTIFY, WD_ALIGN_PARAGRAPH.CENTER,
                  WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT)
    fmt(st["Normal"], line=2.0)
    fmt(st["Body Text"], align=J, line=2.0, indent=Mm(10))
    fmt(st["First Paragraph"], align=J, line=2.0, indent=Mm(0))
    fmt(para_style("Compact", "Body Text"), align=J, line=2.0)
    for name in ("Heading 1",):
        fmt(st[name], size=14, bold=True, align=C, line=1.15, before=0, after=24, caps=True, keep=True)
    fmt(st["Heading 2"], size=12, bold=True, align=L, line=1.15, before=12, after=6, keep=True)
    fmt(st["Heading 3"], size=12, bold=True, align=L, line=1.15, before=10, after=4, keep=True)
    for name in ("Image Caption", "Table Caption"):
        fmt(st[name], size=12, align=C, line=1.0, before=6, after=12)
    st["Table Caption"].paragraph_format.keep_with_next = True
    fmt(st["Captioned Figure"] if "Captioned Figure" in [x.name for x in st] else para_style("Captioned Figure"),
        align=C, line=1.0, before=12, after=0, keep=True)
    fmt(st["Figure"], align=C, line=1.0, keep=True)
    fmt(st["Bibliography"], size=12, align=L, line=1.0, after=12)
    fmt(st["Source Code"] if "Source Code" in [x.name for x in st] else para_style("Source Code"),
        size=9, line=1.0)
    st["Source Code"].font.name = "Courier New"
    fmt(para_style("Cover Title"), size=16, bold=True, align=C, line=1.3)
    fmt(para_style("Center Text"), align=C, line=1.3)
    fmt(para_style("Center Bold"), bold=True, align=C, line=1.3)
    fmt(para_style("Center Italic"), italic=True, align=C, line=1.6)
    fmt(para_style("Right Text"), align=R, line=1.2, before=24)
    fmt(para_style("Body Single"), align=J, line=1.8, after=12)
    fmt(para_style("Body Double"), align=J, line=2.0, indent=Mm(10))
    fmt(para_style("Signature Block"), align=L, line=1.2, before=18)
    fmt(para_style("Front Heading"), size=14, bold=True, align=C, line=1.15, after=24, caps=True)
    fmt(para_style("Spacer"), line=1.0, after=60)
    fmt(para_style("Spacer Small"), line=1.0, after=20)
    fmt(para_style("Spacer Large"), line=1.0, after=120)
    for s in st:
        if s.type == WD_STYLE_TYPE.CHARACTER and s.name in ("Hyperlink",):
            s.font.color.rgb = RGBColor(0, 0, 0)
            s.font.underline = False
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin, sec.right_margin = Mm(35), Mm(25)
    sec.top_margin, sec.bottom_margin = Mm(25), Mm(25)
    sec.header_distance, sec.footer_distance = Mm(12), Mm(12)
    doc.save(str(path))


# ------------------------------------------------------------ post-process
def page_field(par):
    for kind, text in (("begin", None), (None, " PAGE "), ("end", None)):
        r = OxmlElement("w:r")
        if kind:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), kind)
            r.append(fc)
        else:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = text
            r.append(it)
        par._p.append(r)
    for r in par.runs:
        r.font.name = FONT
        r.font.size = Pt(12)


def set_pgnum(sect, fmt_, start=None):
    sp = sect._sectPr
    pg = sp.find(qn("w:pgNumType"))
    if pg is None:
        pg = OxmlElement("w:pgNumType")
        sp.append(pg)
    pg.set(qn("w:fmt"), fmt_)
    if start is not None:
        pg.set(qn("w:start"), str(start))


def postprocess(path):
    doc = Document(str(path))
    body = doc.element.body
    final = body.find(qn("w:sectPr"))

    def sect_break_at(par):
        sp = copy.deepcopy(final)
        for hf in sp.findall(qn("w:headerReference")) + sp.findall(qn("w:footerReference")):
            sp.remove(hf)
        par.text = ""
        ppr = par._p.get_or_add_pPr()
        ppr.append(sp)

    # section break after the title page and after the front matter
    for p in doc.paragraphs:
        if p.text.strip() in ("SECTMARK_TITLE", "SECTMARK_FRONT"):
            sect_break_at(p)
    # every chapter, the reference list and every appendix starts a new section
    heads = [p for p in doc.paragraphs if p.style.name == "Heading 1"
             and (p.text.startswith("CHAPTER") or p.text.startswith("APPENDIX")
                  or p.text.startswith("REFERENCES"))]
    for h in heads[1:]:
        prev = h._p.getprevious()
        np_ = OxmlElement("w:p")
        h._p.addprevious(np_)
        from docx.text.paragraph import Paragraph
        sect_break_at(Paragraph(np_, h._parent))
    # remove manual page breaks that now sit right before a section break
    doc.save(str(path))
    doc = Document(str(path))

    secs = doc.sections
    # 0: cover, blank, title (no numbers); 1: front matter (roman, centred foot);
    # 2..: chapters, references, appendices (arabic, top right, none on first page)
    for i, s in enumerate(secs):
        s.start_type = WD_SECTION.NEW_PAGE
        s.header.is_linked_to_previous = False
        s.footer.is_linked_to_previous = False
        for part in (s.header, s.footer):
            for p in part.paragraphs:
                p.text = ""
        if i == 0:
            continue
        if i == 1:
            set_pgnum(s, "lowerRoman", 2)
            fp = s.footer.paragraphs[0]
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            page_field(fp)
        else:
            set_pgnum(s, "decimal", 1 if i == 2 else None)
            s.different_first_page_header_footer = True
            hp = s.header.paragraphs[0]
            hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            page_field(hp)
            for part in (s.first_page_header, s.first_page_footer):
                part.is_linked_to_previous = False
                for p in part.paragraphs:
                    p.text = ""

    # "CHAPTER n" on its own line above the chapter title
    for p in doc.paragraphs:
        if p.style.name == "Heading 1":
            m = re.match(r"((?:CHAPTER|APPENDIX) \w+) (.+)", p.text)
            if m:
                for r in p.runs[1:]:
                    r._r.getparent().remove(r._r)
                r = p.runs[0]
                r.text = m.group(1)
                r.add_break()
                r2 = p.add_run(m.group(2))

    # tables: booktabs-like rules, single-spaced 10.5 pt text, centred
    for t in doc.tables:
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        tblPr = t._tbl.tblPr
        if "ID: " in t.rows[-1].cells[0].text:   # declaration signatures
            for row in t.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        p.paragraph_format.line_spacing = 1.2
            continue
        lay = OxmlElement("w:tblLayout")
        lay.set(qn("w:type"), "autofit")
        tblPr.append(lay)
        tw = tblPr.find(qn("w:tblW"))
        if tw is None:
            tw = OxmlElement("w:tblW")
            tblPr.append(tw)
        tw.set(qn("w:type"), "pct")
        tw.set(qn("w:w"), "5000")
        for tc in t._tbl.iter(qn("w:tcW")):
            tc.set(qn("w:type"), "auto")
            tc.set(qn("w:w"), "0")
        borders = OxmlElement("w:tblBorders")
        for edge, sz in (("top", 12), ("bottom", 12), ("left", 0), ("right", 0),
                         ("insideH", 0), ("insideV", 0)):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single" if sz else "nil")
            if sz:
                el.set(qn("w:sz"), str(sz))
                el.set(qn("w:color"), "000000")
            borders.append(el)
        old = tblPr.find(qn("w:tblBorders"))
        if old is not None:
            tblPr.remove(old)
        tblPr.append(borders)
        for ri, row in enumerate(t.rows):
            for cell in row.cells:
                if ri == 0:
                    tcPr = cell._tc.get_or_add_tcPr()
                    b = OxmlElement("w:tcBorders")
                    bt = OxmlElement("w:bottom")
                    bt.set(qn("w:val"), "single")
                    bt.set(qn("w:sz"), "6")
                    bt.set(qn("w:color"), "000000")
                    b.append(bt)
                    tcPr.append(b)
                for p in cell.paragraphs:
                    p.paragraph_format.line_spacing = 1.0
                    p.paragraph_format.space_after = Pt(2)
                    p.paragraph_format.first_line_indent = Mm(0)
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    for r in p.runs:
                        r.font.size = Pt(10.5)
                        r.font.name = FONT

    # images: fit the 150 mm text block
    for shape in doc.inline_shapes:
        w, h = shape.width, shape.height
        maxw = Mm(148)
        if w > maxw:
            shape.width, shape.height = maxw, int(h * maxw / w)

    # ask Word to refresh the table of contents and lists on opening
    settings = doc.settings.element
    uf = OxmlElement("w:updateFields")
    uf.set(qn("w:val"), "true")
    settings.append(uf)
    doc.core_properties.title = macros()["ThesisTitle"]
    doc.core_properties.author = macros()["AuthorName"]
    doc.save(str(path))


def main():
    WORK.mkdir(exist_ok=True)
    d = macros()
    lab = labels()
    (WORK / "body.tex").write_text(preprocess(lab))
    subprocess.run(["pandoc", "-f", "latex", "-t", "markdown", "--wrap=none",
                    str(WORK / "body.tex"), "-o", str(WORK / "body.md")], check=True)
    md = (WORK / "body.md").read_text()
    md = md.replace("REFSHERE", "::: {#refs}\n:::")
    (WORK / "thesis.md").write_text(front(d) + "\n\n" + md)
    ref = WORK / "reference.docx"
    make_reference(ref)
    subprocess.run(["pandoc", str(WORK / "thesis.md"), "-o", str(OUT), "--citeproc",
                    "--bibliography", str(T / "references.bib"), "--csl", str(WORK / "ieee.csl"),
                    "--reference-doc", str(ref), "--resource-path", str(PNG),
                    "--metadata", "link-citations=false"], check=True)
    postprocess(OUT)
    print("written", OUT)


if __name__ == "__main__":
    main()
