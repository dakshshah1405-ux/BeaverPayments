"""Build the ClubLedger Final Report (.docx).

Base: the submitted Architecture Design docx (same course template: cover, TOC, styles,
Sections 1 and 3). Requirements content (Section 2) and validation content (Section 5)
are copied from the submitted Requirements docx. Sections 4 and 6 come from
report_content.py so they can be rewritten and the report rebuilt at any time.

Run:  python -I build_report.py
"""
import copy
import importlib.util
import io
import re
import sys
from pathlib import Path

import docx
from docx.oxml.ns import qn

HERE = Path(__file__).resolve().parent
ORIG = HERE.parent / "clubledger-docs" / "originals"
OUT = HERE / "BeaverPayments_Final_Report.docx"

spec = importlib.util.spec_from_file_location("report_content", HERE / "report_content.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

base = docx.Document(str(ORIG / "05_Architecture_Design.docx"))
src = docx.Document(str(ORIG / "04_Requirements_Document.docx"))
B = list(base.element.body)
S = list(src.element.body)


def text_of(el):
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def find_index(elements, text, style=None, start=0):
    for i in range(start, len(elements)):
        el = elements[i]
        if el.tag != qn("w:p"):
            continue
        if text_of(el).strip() == text:
            if style is None:
                return i
            ps = el.find(qn("w:pPr"))
            st = ps.find(qn("w:pStyle")) if ps is not None else None
            if st is not None and st.get(qn("w:val")) == style:
                return i
    raise ValueError(f"not found: {text!r}")


# ---------------------------------------------------------------- templates (from base)
T_H1 = B[find_index(B, "Design Phase", "Heading1")]
T_H2 = B[find_index(B, "Objective", "Heading2")]
T_H3 = B[find_index(B, "Physical Perspective", "Heading3")]
T_H4 = B[find_index(B, "Deployment Style Allocation View", "Heading4")]
T_BODY = B[find_index(B, "Design Phase", "Heading1") + 2]   # first body paragraph under 3.1
T_LIST = B[find_index(B, "Objective", "Heading2") + 2]       # "1. Show how ..." item
T_CAPTION = B[find_index(B, "Figure 1 Deployment Diagram of ClubLedger")]
T_TABLE = B[find_index(B, "Terminology", "Heading1") + 1]    # 2-column Term/Description table
assert T_TABLE.tag == qn("w:tbl")

_bm = [90000]


def strip_ids(el):
    """Remove bookmarks and paragraph ids so copies don't collide."""
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for n in list(el.iter(qn(tag))):
            n.getparent().remove(n)
    for n in el.iter():
        for a in list(n.attrib):
            if a.endswith("}paraId") or a.endswith("}textId"):
                del n.attrib[a]
    return el


def para(template, text, bold_prefix=None):
    p = strip_ids(copy.deepcopy(template))
    runs = p.findall(qn("w:r"))
    for r in runs[1:]:
        p.remove(r)
    r = runs[0]
    for child in list(r):
        if child.tag != qn("w:rPr"):
            r.remove(child)
    if bold_prefix:
        rb = copy.deepcopy(r)
        rpr = rb.find(qn("w:rPr"))
        if rpr is None:
            rpr = rb.makeelement(qn("w:rPr"), {})
            rb.insert(0, rpr)
        rpr.append(rpr.makeelement(qn("w:b"), {}))
        t = rb.makeelement(qn("w:t"), {})
        t.text = bold_prefix
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        rb.append(t)
        p.insert(list(p).index(r), rb)
    for k, line in enumerate(text.split("\n")):   # keep line breaks (code snippets)
        if k:
            r.append(r.makeelement(qn("w:br"), {}))
        t = r.makeelement(qn("w:t"), {})
        t.text = line
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        r.append(t)
    return p


def set_cell_text(tc, text):
    ps = tc.findall(qn("w:p"))
    for extra in ps[1:]:
        tc.remove(extra)
    p = ps[0]
    runs = p.findall(qn("w:r"))
    if not runs:
        r = p.makeelement(qn("w:r"), {})
        p.append(r)
        runs = [r]
    for extra in runs[1:]:
        p.remove(extra)
    r = runs[0]
    for child in list(r):
        if child.tag != qn("w:rPr"):
            r.remove(child)
    t = r.makeelement(qn("w:t"), {})
    t.text = text
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)


def table2(rows, header=("Item", "Description")):
    """2-column table cloned from the Terminology table's look."""
    tbl = strip_ids(copy.deepcopy(T_TABLE))
    trs = tbl.findall(qn("w:tr"))
    head, body = trs[0], trs[1]
    for tr in trs[1:]:
        tbl.remove(tr)
    for tc, txt in zip(head.findall(qn("w:tc")), header):
        set_cell_text(tc, txt)
    for a, b in rows:
        tr = copy.deepcopy(body)
        tcs = tr.findall(qn("w:tc"))
        set_cell_text(tcs[0], a)
        set_cell_text(tcs[1], b)
        tbl.append(tr)
    return tbl


def seq_caption(template, text):
    """Copy a caption that holds a SEQ field ('Figure {n}' / 'Table {n}') and replace only
    the text after the number, so Word keeps numbering it and lists it in the contents."""
    p = strip_ids(copy.deepcopy(template))
    runs = p.findall(qn("w:r"))
    end_i = max(i for i, r in enumerate(runs) if r.find(qn("w:fldChar")) is not None
                and r.find(qn("w:fldChar")).get(qn("w:fldCharType")) == "end")
    tail = runs[end_i + 1:]
    for r in tail[1:]:
        p.remove(r)
    if tail:
        r = tail[0]
    else:
        r = copy.deepcopy(runs[0])
        for c in list(r):
            if c.tag != qn("w:rPr"):
                r.remove(c)
        p.append(r)
    for c in list(r):
        if c.tag != qn("w:rPr"):
            r.remove(c)
    t = r.makeelement(qn("w:t"), {})
    t.text = " " + text
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    r.append(t)
    return p


def caption(text):            # figure caption
    return seq_caption(T_CAPTION, text)


def tcaption(text):           # table caption
    return seq_caption(T_TCAPTION, text)


def add_image(path, width_in):
    """Picture paragraph built by python-docx, then detached for manual placement."""
    from docx.shared import Inches
    p = base.add_paragraph()
    p.alignment = 1
    p.add_run().add_picture(str(path), width=Inches(width_in))
    el = p._p
    el.getparent().remove(el)
    return el


def render(blocks):
    """blocks: list of (kind, payload) from report_content.py."""
    out = []
    for kind, val in blocks:
        if kind == "h1":
            out.append(para(T_H1, val))
        elif kind == "h2":
            out.append(para(T_H2, val))
        elif kind == "h3":
            out.append(para(T_H3, val))
        elif kind == "h4":
            out.append(para(T_H4, val))
        elif kind == "p":
            out.append(para(T_BODY, val))
        elif kind == "li":
            out.append(para(T_LIST, val))
        elif kind == "lib":           # list item with bold lead-in: (lead, rest)
            out.append(para(T_LIST, val[1], bold_prefix=val[0]))
        elif kind == "code":
            p = para(T_BODY, val)
            for r in p.iter(qn("w:rPr")):
                f = r.find(qn("w:rFonts"))
                if f is None:
                    f = r.makeelement(qn("w:rFonts"), {})
                    r.insert(0, f)
                f.set(qn("w:ascii"), "Consolas")
                f.set(qn("w:hAnsi"), "Consolas")
                sz = r.makeelement(qn("w:sz"), {qn("w:val"): "18"})
                r.append(sz)
            ppr = p.find(qn("w:pPr"))
            ind = ppr.find(qn("w:ind"))
            if ind is not None:
                ppr.remove(ind)
            jc = ppr.find(qn("w:jc"))
            if jc is not None:
                jc.set(qn("w:val"), "left")
            out.append(p)
        elif kind == "table":
            header, rows = val
            out.append(table2(rows, header))
        elif kind == "caption":
            out.append(caption(val))
        elif kind == "tcaption":
            out.append(tcaption(val))
        elif kind == "img":
            path, width = val
            out.append(add_image(path, width))
        else:
            raise ValueError(kind)
    return out


# ---------------------------------------------------------------- renumber 05 citations
# The merged reference list follows the 04 numbering (see report_content.REFERENCES).
CITE_MAP_05 = [("equipment. [1]", "equipment. [2]"), ("agents. [3]", "agents. [9]"), ("CMU [4][5]", "CMU [6][7]")]
for el in base.element.body:
    for t in el.iter(qn("w:t")):
        for a, b in CITE_MAP_05:
            if t.text and a in t.text:
                t.text = t.text.replace(a, b)

# ---------------------------------------------------------------- copy from the 04 docx
base_footer_rid = None
for s in base.element.body.iter(qn("w:sectPr")):
    for ref in s.findall(qn("w:footerReference")):
        base_footer_rid = ref.get(qn("r:id"))
base_pgnum = base.element.body[-1].find(qn("w:pgNumType"))


def copy_from_src(i0, i1, first_section=False):
    out = []
    first_sect_done = not first_section
    for el in S[i0:i1]:
        el = strip_ids(copy.deepcopy(el))
        # images: re-add the picture parts to the base package
        for blip in el.iter(qn("a:blip")):
            rid = blip.get(qn("r:embed"))
            if rid:
                blob = src.part.related_parts[rid].blob
                new_rid, _ = base.part.get_or_add_image(io.BytesIO(blob))
                blip.set(qn("r:embed"), new_rid)
        # section breaks: point at the base footer, keep page numbering like the base
        for s in el.iter(qn("w:sectPr")):
            for ref in s.findall(qn("w:footerReference")):
                ref.set(qn("r:id"), base_footer_rid)
            if not first_sect_done:
                if s.find(qn("w:pgNumType")) is None and base_pgnum is not None:
                    pg = s.find(qn("w:pgMar"))
                    s.insert(list(s).index(pg) + 1, copy.deepcopy(base_pgnum))
                first_sect_done = True
            else:
                for n in s.findall(qn("w:pgNumType")):
                    s.remove(n)
        out.append(el)
    return out


req_start = find_index(S, "Goal Models for ClubLedger", "Heading2")
req_end = find_index(S, "Requirements Analysis", "Heading1")
val_start = find_index(S, "Validation Criteria", "Heading1")
val_end = find_index(S, "Appendices", "Heading1")
# stop right after the last table, dropping the trailing empty paragraphs and page break
while S[val_end - 1].tag != qn("w:tbl"):
    val_end -= 1
T_TCAPTION = S[find_index(S, "Table 2 Measurable Targets for Each Goal")]

requirements = [para(T_H1, "Requirements Engineering Phase")] + copy_from_src(req_start, req_end, first_section=True)
# The first copied section break now carries "start at 0"; the base's final section must
# continue numbering instead of restarting.
for n in base.element.body[-1].findall(qn("w:pgNumType")):
    base.element.body[-1].remove(n)
validation = copy_from_src(val_start, val_end)

# Rename "Testing Plan" -> "Testing Overview" and replace its body with the final text.
for i, el in enumerate(validation):
    if el.tag == qn("w:p") and text_of(el).strip() == "Testing Plan":
        validation[i] = para(T_H2, "Testing Overview")
        j = i + 1
        while j < len(validation) and not (validation[j].tag == qn("w:p") and text_of(validation[j]).strip() == "System Testing Template"):
            j += 1
        validation[i + 1:j] = render(C.TESTING_OVERVIEW)
        break

# Fill actual results into the copied system test tables (Result column) where provided.
def apply_test_results(elements, results):
    for el in elements:
        if el.tag != qn("w:tbl"):
            continue
        rows = el.findall(qn("w:tr"))
        tid = None
        for tr in rows:
            for tc in tr.findall(qn("w:tc")):
                m = re.match(r"TS-\d\d-\d\d", text_of(tc).strip())
                if m:
                    tid = m.group(0)
        if not tid or tid not in results:
            continue
        r = results[tid]
        for tr in rows:
            tcs = tr.findall(qn("w:tc"))
            cells = [text_of(tc).strip() for tc in tcs]
            if "Date" in cells:
                k = cells.index("Date")
                set_cell_text(tcs[k + 1], r.get("date", ""))
            # step rows: the cell holding the step number, last cell is the result
            for k, c in enumerate(cells):
                if c in r.get("steps", {}) and k + 1 < len(cells) and k <= 2:
                    set_cell_text(tcs[-1], r["steps"][c])
                    break


apply_test_results(validation, getattr(C, "TEST_RESULTS", {}))


def apply_checklist(elements, marks):
    """marks: {'UC-06': 'OOOOO', 'QA-PE-02': 'OOOOO'} -> overwrite the five O/X cells."""
    for el in elements:
        if el.tag != qn("w:tbl"):
            continue
        for tr in el.findall(qn("w:tr")):
            tcs = tr.findall(qn("w:tc"))
            key = text_of(tcs[0]).strip() if tcs else ""
            if key in marks and len(tcs) >= 7:
                for tc, m in zip(tcs[-5:], marks[key]):
                    set_cell_text(tc, m)


apply_checklist(validation, getattr(C, "CHECKLIST", {}))

implementation = render(C.IMPLEMENTATION)
conclusion = render(C.CONCLUSION)

# ---------------------------------------------------------------- assemble into base
body = base.element.body
design_h1 = B[find_index(B, "Design Phase", "Heading1")]
for el in requirements:
    design_h1.addprevious(el)

# references block = the sdt that holds the "References" heading
ref_sdt = None
for el in body:
    if el.tag == qn("w:sdt") and "References" in text_of(el)[:40]:
        ref_sdt = el
anchor = ref_sdt
while anchor.getprevious() is not None and anchor.getprevious().tag == qn("w:bookmarkStart"):
    anchor = anchor.getprevious()
for el in implementation + validation + conclusion:
    anchor.addprevious(el)

# References: replace the list with the merged IEEE list from report_content.py
content = ref_sdt.find(qn("w:sdtContent"))
ref_paras = [p for p in content.findall(qn("w:p")) if re.match(r"\[\d+\]", text_of(p).strip())]
ref_template = ref_paras[0]
for p in ref_paras:
    content.remove(p)
for ref in C.REFERENCES:
    content.append(para(ref_template, ref))

# ---------------------------------------------------------------- front matter edits
for el in body:
    if el.tag != qn("w:p"):
        continue
    for t in el.iter(qn("w:t")):
        if t.text and "Version: 1.2v" in t.text:
            t.text = t.text.replace("1.2v", C.VERSION)
        if t.text and re.search(r"10/30/2026", t.text) and "Submission" in text_of(el):
            t.text = t.text.replace("10/30/2026", C.DATE)
    # Section 1 objective intro sentence
    if text_of(el).strip() == "The objectives of this architecture design are as follows:":
        for t in el.iter(qn("w:t")):
            t.text = ""
        el.findall(qn("w:r"))[0].find(qn("w:t")).text = "The objectives of this project are as follows:"

# Section 1 objective list: replace the four architecture objectives with the project objectives
obj_items = [el for el in body if el.tag == qn("w:p") and re.match(r"[1-4]\. (Show|Split|Give)", text_of(el).strip())]
for el in obj_items[1:]:
    body.remove(el)
first = obj_items[0]
for i, txt in enumerate(C.OBJECTIVES, 1):
    first.addprevious(para(T_LIST, f"{i}. {txt}"))
body.remove(first)

# Project description: append the final-report paragraph(s)
pd = [el for el in body if el.tag == qn("w:p") and text_of(el).startswith("After the proposal feedback, ClubLedger was designed")]
anchor = pd[0]
for txt in reversed(C.DESCRIPTION_EXTRA):
    anchor.addnext(para(T_BODY, txt))

# Revision table: add the final-report rows
rev_tbl = body[[i for i, el in enumerate(body) if el.tag == qn("w:p") and text_of(el).strip() == "Revision"][0] + 1]
last = rev_tbl.findall(qn("w:tr"))[-1]
for rev in C.REVISION_ROWS:
    row = strip_ids(copy.deepcopy(last))
    for tc, txt in zip(row.findall(qn("w:tc")), rev):
        set_cell_text(tc, txt)
    rev_tbl.append(row)

# Terminology: add terms from the requirements doc that the architecture doc lacked
term_tbl = body[[i for i, el in enumerate(body) if el.tag == qn("w:p") and text_of(el).strip() == "Terminology"][0] + 1]
have = {text_of(tr.findall(qn("w:tc"))[0]).strip() for tr in term_tbl.findall(qn("w:tr"))}
last = term_tbl.findall(qn("w:tr"))[-1]
for term, desc in C.EXTRA_TERMS:
    if term in have:
        continue
    row = strip_ids(copy.deepcopy(last))
    tcs = row.findall(qn("w:tc"))
    set_cell_text(tcs[0], term)
    set_cell_text(tcs[1], desc)
    term_tbl.append(row)

# Ask Word to refresh TOC, table of figures and caption numbers when the file is opened
settings = base.settings.element
if settings.find(qn("w:updateFields")) is None:
    uf = settings.makeelement(qn("w:updateFields"), {qn("w:val"): "true"})
    settings.insert(0, uf)

# Project renamed: ClubLedger -> BeaverPayments (body, headers, footers). The revision row keeps the old name.
def _rename(root):
    for t in root.iter(qn("w:t")):
        if t.text and "ClubLedger" in t.text and "renamed from ClubLedger" not in t.text:
            t.text = t.text.replace("ClubLedger", "BeaverPayments")
        # 05 doc referred to the layer view by its old figure number
        if t.text and "The layer view is shown in Figure 3" in t.text:
            t.text = t.text.replace("The layer view is shown in Figure 3", "The layer view is shown in Figure 5")
_rename(base.element.body)
for s in base.sections:
    for hf in (s.header, s.footer, s.first_page_header, s.first_page_footer):
        _rename(hf._element)
base.core_properties.title = "BeaverPayments Final Report"
base.save(str(OUT))
print("wrote", OUT)
