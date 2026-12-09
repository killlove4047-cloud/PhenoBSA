"""CLI 包装器：从本地采集目录编译五大物种 app/data/cloned_genes_kb.json.gz。"""

from __future__ import annotations

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.kb_builder import SPECIES_LABELS, build_kb_from_raw


if __name__ == "__main__":
    raw = (
        sys.argv[1]
        if len(sys.argv) > 1
        else r"C:\Users\Administrator\.gemini\antigravity\brain\28f4c6c9-17dc-4b36-8ba3-0d25608ce40c\scratch\kb_raw"
    )
    out = os.path.join(PROJECT_ROOT, "app", "data", "cloned_genes_kb.json.gz")
    kb = build_kb_from_raw(raw, out)
    sz = os.path.getsize(out)
    print(f"Rebuilt {out} ({sz / 1024 / 1024:.2f} MB), total={kb['total_genes']:,}")
    print("Species counts:")
    for sp, cnt in kb.get("species_counts", {}).items():
        lbl = SPECIES_LABELS.get(sp, {}).get("zh", sp)
        print(f"  - {lbl} ({sp}): {cnt:,}")
    print("Sources:")
    for src in kb.get("sources", []):
        print(f"  - {src['name']}: {src['count']:,}")

    by_id: dict[str, dict] = {}
    for g in kb["genes"]:
        for key in (g.get("id"), g.get("m"), g.get("r")):
            if key:
                by_id[str(key).upper()] = g
        for alt in g.get("x") or []:
            if alt:
                by_id[str(alt).upper()] = g

    print("\nSpot-checking 5-species star genes:")
    checks = [
        ("Rice sd1", "LOC_Os01g66100"),
        ("Rice GS3", "Os03g0407400"),
        ("Rice Wx", "LOC_Os06g04200"),
        ("Rice Xa21", "LOC_Os11g35500"),
        ("Arabidopsis FT", "AT1G65480"),
        ("Arabidopsis FLC", "AT5G10140"),
        ("Arabidopsis CLV3", "AT2G27250"),
        ("Arabidopsis BRI1", "AT4G39400"),
        ("Maize tb1", "Zm00001eb054440"),
        ("Maize ra1", "Zm00001eb312340"),
        ("Maize tga1", "Zm00001eb175150"),
        ("Maize o2", "Zm00001eb301570"),
        ("Maize wx1", "Zm00001eb378140"),
        ("Maize d8", "Zm00001eb054480"),
        ("Tomato rin", "Solyc05g012020"),
        ("Tomato fas", "Solyc11g071810"),
        ("Tomato sp", "Solyc06g074350"),
        ("Tomato OVATE", "Solyc02g085510"),
        ("Tomato psy1", "Solyc03g031860"),
        ("Soybean GmDT2", "Glyma.18G273600"),
        ("Soybean Ensembl", "GLYMA_18G273600"),
        ("Soybean GmCESA7", "Glyma.06G225500"),
        ("Soybean GmPGIP11", "Glyma.19G145200"),
    ]
    for label, q in checks:
        g = by_id.get(q.upper())
        if g:
            print(f"  [OK] {label:18s} -> sp={g.get('sp','?'):11s} sym={g['s']:12s} cat={g['c'][0]:18s} src={g['src']} x={g.get('x',[])}")
        else:
            print(f"  [MISS] {label:18s} ({q})")
