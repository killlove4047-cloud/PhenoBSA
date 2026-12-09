"""将 PhenoBSA 投稿包中的所有 Markdown 稿件、三线表与真实 Hd16 实测数据编译为出版级 Word (.docx) 与 Excel (.xlsx)。"""

from __future__ import annotations

import csv
import re
import shutil
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

PKG_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\scratch\PhenoBSA-Submission-Package")
JOB_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\scratch\PhenoBSA-Windows-Portable\runs\20261209_175604_1ec9df")

# ==============================================================================
# 三张核心主表数据（100% 实测与公开文献核验）
# ==============================================================================
TABLE1_TITLE = "Table 1. Comprehensive feature comparison between PhenoBSA and widely used published BSA-seq tools."
TABLE1_HEADERS = [
    "Feature / Capability",
    "PhenoBSA (This study)",
    "MutMap v3.0 CLI (Sugihara 2022)",
    "QTLseqr (Mansfeld 2018)",
    "PyBSASeq (Zhang 2020)",
    "DeepBSA (Li 2022)",
    "Easymap v2 (Lup 2023)",
    "SHOREmap v3 (Sun 2015)",
]
TABLE1_ROWS = [
    ["Operating System / Deployment", "Native Windows portable (PhenoBSA.exe, 72 MB); zero setup", "Linux / macOS CLI (Conda)", "R package (CLI)", "Python CLI", "Python / GUI (DL)", "Web server / Linux", "Linux CLI"],
    ["Zero-Code Bilingual Graphical UI", "Yes (Default English + 1-click ZH/EN toggle; dual-slot UI)", "No (CLI)", "No (R script)", "No (CLI)", "Partial (GUI)", "Yes (Web, EN only)", "No (CLI)"],
    ["100% Local Data Privacy (No Cloud Upload)", "Yes (Fully offline local execution)", "Yes", "Yes", "Yes", "Yes", "No (Public server)*", "Yes"],
    ["Pre-Flight Hardware & C-Drive Protection", "Yes (CPU/RAM/Disk auto-check + non-C routing)", "No", "No", "No", "No", "N/A", "No"],
    ["Local End-to-End FASTQ -> VCF on Windows", "Yes (1-click WSL2, nproc-1 multi-core, ext4 /tmp, parallel call)", "Linux/macOS only", "No (VCF/table only)", "No (VCF/table only)", "No (VCF/table only)", "Server-side only", "Linux only"],
    ["Multi-Algorithm Consensus Cross-Validation", "Yes (Exact PMF + G'-value BH-FDR + ED^4 3/3)", "SNP-index only", "Delta-SNP & G'", "G-test / Fisher", "DL + K / ED / G'", "AF / Mapping score", "AF / SHORE"],
    ["Zero-Java Coding Variant Annotation (GFF3)", "Yes (Pure-Python CDS/HGVS, no SnpEff/Java)", "Optional SnpEff/GFF", "No", "No", "No", "Yes (built-in)", "Yes (built-in)"],
    ["Offline Multi-Species Cloned-Gene Phenotype KB", "Yes (5 species, 41,791 genes + custom CSV)", "No", "No", "No", "No", "No", "No"],
    ["Cultivar / Mutant vs. WT Comparative Mode", "Yes (joint_vcf, two_vcf, single_vcf_vs_ref)", "No", "No", "No", "No", "Partial", "Partial"],
    ["One-Click Crop Reference Genome Hub", "Yes (23 official assemblies across 17 species)", "No", "No", "No", "No", "Limited preset", "No"],
    ["Integrated Sanger / CAPS / KASP Primer Design", "Yes (SantaLucia Tm + >100 CAPS + FAM/HEX KASP)", "No", "No", "No", "No", "No", "No"],
    ["Interactive HTML Report & Publication Plots", "Yes (SNPindexViewer + 300 DPI PNG/PDF/SVG)", "Yes (HTML + PNG)", "Static ggplot2", "Static Matplotlib", "Static plots", "HTML summary", "Static plots"],
]

TABLE2_TITLE = "Table 2. Real-world rice Hd16/EL1 (10079 WT vs. SC247 F2 bulk) mapping summary, Chr3 EMS missense candidates, and automatically designed validation markers."
TABLE2_HEADERS = [
    "Category / Gene ID",
    "Locus / Genomic Position",
    "Allele & Amino Acid Change",
    "Depth & SNP-index (Sig.)",
    "Prioritization Tier & Cloned Phenotype / Marker Assay",
]
TABLE2_ROWS = [
    ["[Mapping Consensus] Unique 3/3 Interval", "Chr3: 27.50–36.30 Mb (Peak 33.50 Mb)", "8.80 Mb core (2,044 kept variants)", "SNP-index 0.9911 (p99)", "3/3 Consensus: G'=57.53 (FDR=1.24e-3), ED^4=3.89; 6/7 false peaks removed"],
    ["LOC_Os03g57940 (Hd16 / EL1 / CKI)", "Chr3: 33,002,790 (Os03g0793500)", "C>T · c.992C>T · p.Ala331Val", "DP=15x · SI=1.0000 (p99)", "Rank #1 · Sole S-tier (Score 88) · Heading date & GA kinase (FunRiceGenes+Oryzabase)"],
    ["LOC_Os03g56200", "Chr3: 32,020,608", "C>T · c.20G>A · p.Ser7Asn", "DP=18x · SI=1.0000 (p99)", "Uncharacterized protein (not linked to heading-date cloned KB)"],
    ["LOC_Os03g62388", "Chr3: 35,340,511", "G>A · c.74C>T · p.Pro25Leu", "DP=26x · SI=0.9231 (p99)", "Uncharacterized protein (not linked to heading-date cloned KB)"],
    ["LOC_Os03g51220 (OsCHB706)", "Chr3: 29,296,343", "C>T · c.164C>T · p.Pro55Leu", "DP=13x · SI=0.8462 (p95)", "A-tier (Score 70) · Chromatin remodeling locus (p95 flank)"],
    ["LOC_Os03g46070 (TLP / OsPR5)", "Chr3: 26,034,689", "C>T · c.638G>A · p.Ser213Asn", "DP=18x · SI=0.8333 (p95)", "A-tier (Score 80) · Pathogenesis-related protein (outside core p99 peak)"],
    ["[Marker 1] Sanger PCR Pair (312 bp)", "Chr3: 33,002,598–33,002,909", "F: GAAATCATGCAGCATCCAGGTGGA", "Tm 59.40°C / 59.87°C", "R: AGGCTACCTGATACCCTTGCCAAG (Delta-Tm=0.47°C, 0 cross-dimer, SNP @ 193 bp)"],
    ["[Marker 2] Natural CAPS Assay (NheI)", "Chr3: 33,002,790 (5'-GCTAGC-3' LOSS)", "Digests 312 bp Sanger amplicon", "WT: 193 + 119 bp", "hd16 Mutant (T allele): Uncut 312 bp single band on agarose gel"],
    ["[Marker 3] KASP Assay (95 bp)", "Chr3: 33,002,764–33,002,858", "FAM-WT(C) / HEX-Mut(T) + Com-R", "Tm 55.7 / 54.6 / 55.6°C", "Com-R: GGGTGTAAGCCAGTGACTCTAA; FAM/HEX tails pre-appended for synthesis"],
]

TABLE3_TITLE = "Table 3. End-to-end runtime, throughput, and memory profile of PhenoBSA processing 44.0 GB of real rice Clean Data on a personal Windows desktop."
TABLE3_HEADERS = [
    "Pipeline Stage",
    "Input / Output Scale",
    "Wall-Clock Runtime",
    "Memory / Parallelism Configuration",
    "Key Engineering Optimization",
]
TABLE3_ROWS = [
    ["0. Pre-Flight Hardware & FASTQ Check", "44.0 GB (4 PE files) + 373 Mb Ref", "< 1 s", "Pure Python + Win32 API (< 50 MB)", "0.1 s zero-copy path bind; auto C-drive protection -> F: (1,579 GB free)"],
    ["1. Reference Genome Indexing", "NIP_MSU7.fa (373 Mb, 12 Chr)", "0.0 s reuse (36.5 s 1st)", "minibwa -t 8 (1st Peak RSS 3.97 GB)", "Persistent shared index stored beside FASTA; 0 s reuse on future runs"],
    ["2a. WT Cultivar Alignment & Dedup (10079)", "26.0 GB PE (85.98M -> 82.46M reads)", "40.97 min (2,458 s)", "minibwa 2.30 GB RSS; sort 4x512 MB", "Clean Data fast-path skips fastp; RAM-guarded samtools prevents WSL2 OOM"],
    ["2b. F2 Bulk Alignment & Dedup (SC247)", "19.0 GB PE (64.63M -> 61.81M reads)", "30.73 min (1,844 s)", "minibwa 2.40 GB RSS; sort 4x512 MB", "Atomic .partial BAM + 5.82/4.64 GB BAMs isolated on F: data drive"],
    ["3. Parallel Joint Variant Calling", "10.46 GB BAMs -> 24,580 variants (1.3 MB)", "8.22 min (493 s)", "6-way parallel per-Chr bcftools", "12 rice chromosomes split across 6 concurrent workers + concat + tabix"],
    ["4. MutMap + GFF3 + 3-Alg + Phenotype + HTML", "24,580 VCF -> 2,044 kept; 3,470 windows", "17 s (0.28 min)", "Pure Python / NumPy (< 0.8 GB)", "Exact PMF + G'/ED^4 consensus + 41,791-gene KB + 3.3 MB report.html"],
    ["Total End-to-End (FASTQ -> Causal Gene)", "44.0 GB FASTQ -> Hd16 + Primers", "80.26 min (4,815 s)", "Host: 12-core, 31.8 GB RAM (WSL2 15.9 GB)", "100% local, zero CLI commands, zero C-drive bloat, zero OOM"],
]


# ==============================================================================
# Word 三线表与富文本辅助工具
# ==============================================================================
def set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def apply_three_line_table_style(table) -> None:
    """严格应用 SCI 期刊标准三线表边框（顶线 1.5pt、表头底线 0.75pt、底线 1.5pt，无竖线）。"""
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="12" w:space="0" w:color="1F2937"/>'
        '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="1F2937"/>'
        '<w:left w:val="none"/>'
        '<w:right w:val="none"/>'
        '<w:insideH w:val="none"/>'
        '<w:insideV w:val="none"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)

    # 表头下加细横线 (0.75pt) + 浅灰底色
    if len(table.rows) > 0:
        for cell in table.rows[0].cells:
            set_cell_shading(cell, "F1F5F9")
            tcPr = cell._tc.get_or_add_tcPr()
            tcBorders = parse_xml(
                f'<w:tcBorders {nsdecls("w")}>'
                '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="475569"/>'
                '</w:tcBorders>'
            )
            tcPr.append(tcBorders)


def add_formatted_runs(p, text: str, base_size: float = 10.5, font_name: str = "Times New Roman") -> None:
    """解析常见 Markdown 行内格式（**加粗**、*斜体*、`代码`、LaTeX 简单公式）并写入段落。"""
    # 先把常见简单 LaTeX 转为规范 Unicode 排版字符
    cleaned = (
        text.replace(r"$\Delta\text{SNP-index}$", "ΔSNP-index")
        .replace(r"$\Delta$SNP-index", "ΔSNP-index")
        .replace(r"$\mathrm{ED}^4$", "ED⁴")
        .replace(r"$G'$", "G'")
        .replace(r"$G$", "G")
        .replace(r"$p$", "p")
        .replace(r"$q$", "q")
        .replace(r"$1.24\times10^{-3}$", "1.24 × 10⁻³")
        .replace(r"$\text{FDR} = 1.24\times10^{-3}$", "FDR = 1.24 × 10⁻³")
        .replace(r"$T_m = 59.40\,^\circ\text{C}$", "Tm = 59.40 °C")
        .replace(r"$T_m = 59.87\,^\circ\text{C}$", "Tm = 59.87 °C")
        .replace(r"$\Delta T_m = 0.47\,^\circ\text{C}$", "ΔTm = 0.47 °C")
        .replace(r"$T_m = 55.66\,^\circ\text{C}$", "Tm = 55.66 °C")
        .replace(r"$T_m = 54.58\,^\circ\text{C}$", "Tm = 54.58 °C")
        .replace(r"$T_m = 55.55\,^\circ\text{C}$", "Tm = 55.55 °C")
        .replace(r"$T_m$", "Tm")
        .replace(r"$\Delta T_m$", "ΔTm")
        .replace(r"$\ge$", "≥")
        .replace(r"$\le$", "≤")
        .replace(r"$\pm$", "±")
        .replace(r"$\times$", "×")
        .replace(r"$4.25\times$", "4.25×")
        .replace(r"$3\times$", "3×")
        .replace(r"$2.5\times$", "2.5×")
        .replace(r"$n = 111$", "n = 111")
        .replace(r"$\in [d, D]$", "∈ [d, D]")
        .replace(r"$\alpha = 0.05$", "α = 0.05")
        .replace(r"$\alpha = 0.01$", "α = 0.01")
    )
    # 去除残留简单美元符号包裹
    cleaned = re.sub(r"\$([^$]{1,40})\$", r"\1", cleaned)

    token_re = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")
    parts = token_re.split(cleaned)
    for part in parts:
        if not part:
            continue
        run = p.add_run()
        run.font.size = Pt(base_size)
        if part.startswith("**") and part.endswith("**"):
            run.text = part[2:-2]
            run.bold = True
            run.font.name = font_name
        elif part.startswith("*") and part.endswith("*"):
            run.text = part[1:-1]
            run.italic = True
            run.font.name = font_name
        elif part.startswith("`") and part.endswith("`"):
            run.text = part[1:-1]
            run.font.name = "Consolas"
            run.font.size = Pt(base_size - 1.0)
        else:
            run.text = part
            run.font.name = font_name


def add_three_line_table_to_doc(doc: Document, title: str, headers: list[str], rows: list[list[str]], font_size: float = 8.5) -> None:
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(12)
    p_title.paragraph_format.space_after = Pt(4)
    p_title.paragraph_format.keep_with_next = True
    r_t = p_title.add_run(title)
    r_t.bold = True
    r_t.font.name = "Times New Roman"
    r_t.font.size = Pt(10.0)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    apply_three_line_table_style(tbl)

    for j, h in enumerate(headers):
        cell = tbl.rows[0].cells[j]
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(h)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size)

    for i, row in enumerate(rows, start=1):
        for j, val in enumerate(row):
            cell = tbl.rows[i].cells[j]
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(font_size)
            if j == 0:
                r.bold = True


def markdown_to_docx(md_path: Path, docx_path: Path, line_spacing: float = 1.35, append_tables: bool = False, append_legends_md: Path | None = None) -> None:
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.95)
        sec.bottom_margin = Inches(0.95)
        sec.left_margin = Inches(0.95)
        sec.right_margin = Inches(0.95)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11.0)
    normal.paragraph_format.line_spacing = line_spacing
    normal.paragraph_format.space_after = Pt(6)

    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if not s or s == "---":
            i += 1
            continue

        # Markdown 表格块
        if s.startswith("|") and i + 1 < len(lines) and lines[i + 1].strip().startswith("|"):
            tbl_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i].strip())
                i += 1
            parsed = []
            for tl in tbl_lines:
                cells = [c.strip() for c in tl.strip("|").split("|")]
                if all(re.match(r"^[:\- ]+$", c) for c in cells):
                    continue
                parsed.append(cells)
            if len(parsed) >= 2:
                add_three_line_table_to_doc(doc, "", parsed[0], parsed[1:], font_size=8.5)
            continue

        if s.startswith("# "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(10)
            p.paragraph_format.line_spacing = 1.2
            r = p.add_run(s[2:].strip())
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(15.5)
            r.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
        elif s.startswith("## "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(5)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(s[3:].strip())
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(13.0)
            r.font.color.rgb = RGBColor(0x0E, 0x5E, 0x6F)
        elif s.startswith("### "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(s[4:].strip())
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(11.5)
            r.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)
        elif s.startswith("- ") or s.startswith("* "):
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.line_spacing = line_spacing
            p.paragraph_format.space_after = Pt(3)
            add_formatted_runs(p, s[2:].strip(), base_size=10.5)
        elif re.match(r"^\d+\.\s+", s):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.25)
            p.paragraph_format.first_line_indent = Inches(-0.25)
            p.paragraph_format.line_spacing = 1.25
            p.paragraph_format.space_after = Pt(3.5)
            add_formatted_runs(p, s, base_size=10.0)
        elif s.startswith("$$") and s.endswith("$$"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(s[2:-2].strip())
            r.italic = True
            r.font.name = "Cambria Math"
            r.font.size = Pt(10.0)
        else:
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = line_spacing
            p.paragraph_format.space_after = Pt(5.5)
            add_formatted_runs(p, s, base_size=10.5)
        i += 1

    if append_legends_md and append_legends_md.is_file():
        doc.add_page_break()
        p_h = doc.add_paragraph()
        r_h = p_h.add_run("Figure Legends")
        r_h.bold = True
        r_h.font.name = "Times New Roman"
        r_h.font.size = Pt(13.5)
        r_h.font.color.rgb = RGBColor(0x0E, 0x5E, 0x6F)
        for ln in append_legends_md.read_text(encoding="utf-8").splitlines():
            ls = ln.strip()
            if not ls or ls == "---" or ls.startswith("# "):
                continue
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = 1.3
            p.paragraph_format.space_after = Pt(6)
            add_formatted_runs(p, ls, base_size=10.5)

    if append_tables:
        doc.add_page_break()
        p_t = doc.add_paragraph()
        r_t = p_t.add_run("Main Tables")
        r_t.bold = True
        r_t.font.name = "Times New Roman"
        r_t.font.size = Pt(13.5)
        r_t.font.color.rgb = RGBColor(0x0E, 0x5E, 0x6F)
        add_three_line_table_to_doc(doc, TABLE1_TITLE, TABLE1_HEADERS, TABLE1_ROWS, font_size=8.0)
        doc.add_paragraph()
        add_three_line_table_to_doc(doc, TABLE2_TITLE, TABLE2_HEADERS, TABLE2_ROWS, font_size=8.5)
        doc.add_paragraph()
        add_three_line_table_to_doc(doc, TABLE3_TITLE, TABLE3_HEADERS, TABLE3_ROWS, font_size=8.5)

    docx_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(docx_path)
    print(f"DOCX_SAVED: {docx_path.relative_to(PKG_DIR)} ({docx_path.stat().st_size/1024:.1f} KB)")


def write_styled_table_files(stem: str, title: str, headers: list[str], rows: list[list[str]]) -> None:
    tdir = PKG_DIR / "04_Tables"
    tdir.mkdir(parents=True, exist_ok=True)

    # 1. Styled Excel (.xlsx)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = stem[:31]

    # Title row
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    c_title = ws.cell(row=1, column=1, value=title)
    c_title.font = Font(name="Arial", size=11, bold=True, color="0F172A")
    c_title.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 26

    # Header row
    hdr_fill = PatternFill(start_color="0E5E6F", end_color="0E5E6F", fill_type="solid")
    hdr_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    thin_side = Side(style="thin", color="CBD5E1")
    top_thick = Side(style="medium", color="0F172A")
    bot_thick = Side(style="medium", color="0F172A")

    for j, h in enumerate(headers, start=1):
        c = ws.cell(row=2, column=j, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = Border(top=top_thick, bottom=thin_side)
    ws.row_dimensions[2].height = 28

    alt_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    for i, row in enumerate(rows, start=3):
        is_last = (i == len(rows) + 2)
        for j, val in enumerate(row, start=1):
            c = ws.cell(row=i, column=j, value=val)
            c.font = Font(name="Arial", size=9.5, bold=(j == 1), color="1E293B")
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            if i % 2 == 0:
                c.fill = alt_fill
            c.border = Border(bottom=bot_thick if is_last else thin_side)
        ws.row_dimensions[i].height = 26

    for j in range(1, len(headers) + 1):
        max_len = max([len(str(headers[j - 1]))] + [len(str(r[j - 1])) for r in rows])
        ws.column_dimensions[get_column_letter(j)].width = min(46, max(16, max_len * 0.78 + 4))
    ws.freeze_panes = "A3"
    xlsx_path = tdir / f"{stem}.xlsx"
    wb.save(xlsx_path)

    # 2. Standalone Word Three-Line Table (.docx)
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.8)
        sec.bottom_margin = Inches(0.8)
        sec.left_margin = Inches(0.7)
        sec.right_margin = Inches(0.7)
    add_three_line_table_to_doc(doc, title, headers, rows, font_size=8.5)
    docx_path = tdir / f"{stem}.docx"
    doc.save(docx_path)
    print(f"TABLE_SAVED: {xlsx_path.name} + {docx_path.name}")


def export_real_hd16_supplementary_data() -> None:
    sdir = PKG_DIR / "05_Supplementary_Materials"
    sdir.mkdir(parents=True, exist_ok=True)

    # 1. Convert candidate_variants.tsv -> Excel UTF-8 BOM CSV
    cand_tsv = JOB_DIR / "out" / "candidates" / "candidate_variants.tsv"
    cand_csv = sdir / "Supplementary_Table_S3_Hd16_Candidate_Variants.csv"
    with open(cand_tsv, "r", encoding="utf-8", errors="replace") as fin, \
         open(cand_csv, "w", encoding="utf-8-sig", newline="") as fout:
        rdr = csv.reader(fin, delimiter="\t")
        wtr = csv.writer(fout)
        for row in rdr:
            wtr.writerow(row)

    # 2. Copy cloned_gene_phenotype_summary.csv & chrom_snp_index_summary.csv
    shutil.copy2(
        JOB_DIR / "out" / "phenotype" / "cloned_gene_phenotype_summary.csv",
        sdir / "Supplementary_Table_S4_Hd16_Cloned_Gene_Phenotypes.csv",
    )
    shutil.copy2(
        JOB_DIR / "out" / "tables" / "chrom_snp_index_summary.csv",
        sdir / "Supplementary_Table_S5_Hd16_Chrom_SNP_Index_Summary.csv",
    )

    # 3. Copy lightweight 1.30 MB standardized Hd16 validation VCF (+ .tbi) for 10-second reviewer reproduction!
    vcf_dir = sdir / "Hd16_Reviewer_Demo_VCF"
    vcf_dir.mkdir(parents=True, exist_ok=True)
    src_vcf = JOB_DIR / "upstream" / "work" / "vcf" / "mutmap_input.vcf.gz"
    shutil.copy2(src_vcf, vcf_dir / "Hd16_10079_vs_SC247.vcf.gz")
    if (src_vcf.parent / (src_vcf.name + ".tbi")).is_file():
        shutil.copy2(src_vcf.parent / (src_vcf.name + ".tbi"), vcf_dir / "Hd16_10079_vs_SC247.vcf.gz.tbi")
    print("SUPPLEMENTARY_HD16_DATA_COPIED")


def build_package_zip() -> None:
    out_zip = PKG_DIR.parent / "PhenoBSA-Submission-Package.zip"
    count = 0
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(PKG_DIR.rglob("*")):
            if p.is_file():
                zf.write(p, f"{PKG_DIR.name}/{p.relative_to(PKG_DIR).as_posix()}")
                count += 1
    print(f"SUBMISSION_ZIP_OK: {out_zip} ({count} files, {out_zip.stat().st_size / (1024*1024):.2f} MB)")


def main() -> None:
    # 1. Build Main Manuscript DOCX (with embedded Figure Legends & 3 Three-Line Main Tables!)
    markdown_to_docx(
        PKG_DIR / "01_Manuscript" / "Manuscript_Main_EN.md",
        PKG_DIR / "01_Manuscript" / "Manuscript_Main_EN.docx",
        line_spacing=1.5,
        append_tables=True,
        append_legends_md=PKG_DIR / "03_Figures_300DPI" / "Figure_Legends.md",
    )

    # 2. Build Cover Letters & Figure Legends & Supplementary S1 DOCXs
    markdown_to_docx(
        PKG_DIR / "02_Cover_Letter_and_Highlights" / "Cover_Letter_iMeta.md",
        PKG_DIR / "02_Cover_Letter_and_Highlights" / "Cover_Letter_iMeta.docx",
        line_spacing=1.2,
    )
    markdown_to_docx(
        PKG_DIR / "02_Cover_Letter_and_Highlights" / "Cover_Letter_Plant_Communications.md",
        PKG_DIR / "02_Cover_Letter_and_Highlights" / "Cover_Letter_Plant_Communications.docx",
        line_spacing=1.2,
    )
    markdown_to_docx(
        PKG_DIR / "03_Figures_300DPI" / "Figure_Legends.md",
        PKG_DIR / "03_Figures_300DPI" / "Figure_Legends.docx",
        line_spacing=1.35,
    )
    markdown_to_docx(
        PKG_DIR / "05_Supplementary_Materials" / "Supplementary_Material_S1_Methods_and_Tables.md",
        PKG_DIR / "05_Supplementary_Materials" / "Supplementary_Material_S1_Methods_and_Tables.docx",
        line_spacing=1.3,
    )

    # 3. Build Styled Excel + Standalone Word Three-Line Tables
    write_styled_table_files("Table1_Software_Feature_Comparison", TABLE1_TITLE, TABLE1_HEADERS, TABLE1_ROWS)
    write_styled_table_files("Table2_Hd16_CaseStudy_Mapping_and_Primers", TABLE2_TITLE, TABLE2_HEADERS, TABLE2_ROWS)
    write_styled_table_files("Table3_Hardware_Runtime_Benchmark", TABLE3_TITLE, TABLE3_HEADERS, TABLE3_ROWS)

    # 4. Copy Real Hd16 Supplementary Data & Reviewer 10s Reproduction VCF
    export_real_hd16_supplementary_data()

    # 5. Compress full submission package
    build_package_zip()


if __name__ == "__main__":
    main()
