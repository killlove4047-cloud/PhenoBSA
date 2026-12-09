"""Per-chromosome and genome-wide Manhattan plotting for MutMap and MutMap+."""

import gzip
import os
import re
import sys
import warnings

import matplotlib
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mutmap.index import natural_chrom_key

VECTOR_FORMATS = {'pdf', 'svg', 'svgz', 'eps', 'ps', 'pgf'}
MAX_RASTER_DIM_PX = 28000


def read_contig_lengths(vcf_path):
    """Parse ##contig lengths from VCF header without scanning variant records."""
    if not vcf_path or not os.path.isfile(vcf_path):
        return {}
    opener = gzip.open if (vcf_path.endswith('.gz') or vcf_path.endswith('.bgz')) else open
    lengths = {}
    with opener(vcf_path, 'rt') as vcf_fh:
        for line in vcf_fh:
            if line.startswith('#CHROM') or not line.startswith('#'):
                break
            if line.startswith('##contig'):
                id_m = re.search(r'ID=([^,>]+)', line)
                len_m = re.search(r'length=(\d+)', line)
                if id_m and len_m:
                    lengths[id_m.group(1)] = int(len_m.group(1))
    return lengths


def filter_and_select_contigs(snp_df, win_df, vcf_path, chroms=None, min_contig_len=0, max_contigs=50):
    """Filter contigs by --chroms / --min-contig-len and cap to --max-contigs longest."""
    contig_lengths = read_contig_lengths(vcf_path)
    present = list(win_df['CHROM'].unique())
    max_pos_bp = (snp_df.groupby('CHROM', sort=False)['POSI'].max() * 1_000_000.0).to_dict()

    def est_len(c):
        return contig_lengths.get(c, float(max_pos_bp.get(c, 0.0) or 0.0))

    if chroms:
        requested = [c.strip() for c in chroms.split(',') if c.strip()] if isinstance(chroms, str) else list(chroms)
        present = [c for c in requested if c in set(present)]
        if not present:
            raise RuntimeError('None of the requested --chroms matched contigs in sliding_window.tsv.')

    if min_contig_len and min_contig_len > 0:
        present = [c for c in present if est_len(c) >= min_contig_len]
        if not present:
            raise RuntimeError('No contigs remained after applying --min-contig-len {}.'.format(min_contig_len))

    if max_contigs and len(present) > max_contigs:
        sys.stderr.write(
            '!!WARNING!! Plotting top {} longest contigs (of {} matching contigs).\n'.format(
                max_contigs, len(present)
            )
        )
        present = sorted(present, key=est_len, reverse=True)[:max_contigs]
        if not chroms:
            present = sorted(present, key=natural_chrom_key)

    keep = set(present)
    return present, snp_df[snp_df['CHROM'].isin(keep)], win_df[win_df['CHROM'].isin(keep)]


def _effective_dpi(fig, requested_dpi, is_vector):
    if is_vector:
        return None
    dpi = max(40, int(requested_dpi))
    w_in, h_in = fig.get_size_inches()
    max_in = max(float(w_in), float(h_in))
    if max_in * dpi > MAX_RASTER_DIM_PX:
        safe_dpi = max(40, int(MAX_RASTER_DIM_PX / max_in))
        sys.stderr.write(
            '!!WARNING!! Clamping DPI from {} to {} to prevent oversized image errors ({:.1f} in).\n'.format(
                dpi, safe_dpi, max_in
            )
        )
        return safe_dpi
    return dpi


def _grid_dims(n_chr):
    if n_chr == 1:
        return (1, 1)
    if n_chr == 2:
        return (1, 2)
    if n_chr % 2 == 0:
        return (2, n_chr // 2)
    return (2, n_chr // 2 + 1)


def _chr_label(chr_name):
    return 'Chr {}'.format(chr_name) if str(chr_name).isdigit() else str(chr_name)


def _smooth_monotone_curve(x_arr, y_arr, samples_per_seg=6):
    """Fritsch-Carlson 单调保形三次样条插值（平滑折线且绝不产生过冲假峰）。"""
    x = np.asarray(x_arr, dtype=np.float64)
    y = np.asarray(y_arr, dtype=np.float64)
    valid = np.isfinite(x) & np.isfinite(y)
    if valid.sum() < 3 or samples_per_seg <= 1:
        return x, y

    # 若存在 NaN 分段，逐段平滑并用 NaN 衔接
    idx = np.where(valid)[0]
    splits = np.where(np.diff(idx) > 1)[0] + 1
    groups = np.split(idx, splits)

    out_x = []
    out_y = []
    for g_i, grp in enumerate(groups):
        if g_i > 0:
            out_x.append(np.array([np.nan]))
            out_y.append(np.array([np.nan]))
        xg = x[grp]
        yg = y[grp]
        n = len(xg)
        if n < 3:
            out_x.append(xg)
            out_y.append(yg)
            continue
        dx = np.diff(xg)
        dy = np.diff(yg)
        m = np.where(np.abs(dx) > 1e-12, dy / np.where(np.abs(dx) > 1e-12, dx, 1.0), 0.0)
        tangents = np.zeros(n, dtype=np.float64)
        tangents[0] = m[0]
        tangents[-1] = m[-1]
        for i in range(1, n - 1):
            if m[i - 1] * m[i] <= 0.0:
                tangents[i] = 0.0
            else:
                w1 = 2.0 * dx[i] + dx[i - 1]
                w2 = dx[i] + 2.0 * dx[i - 1]
                tangents[i] = (w1 + w2) / (w1 / m[i - 1] + w2 / m[i])

        seg_x = []
        seg_y = []
        t = np.linspace(0.0, 1.0, samples_per_seg, endpoint=False)
        h00 = 2.0 * t**3 - 3.0 * t**2 + 1.0
        h10 = t**3 - 2.0 * t**2 + t
        h01 = -2.0 * t**3 + 3.0 * t**2
        h11 = t**3 - t**2
        for i in range(n - 1):
            step = dx[i]
            if abs(step) <= 1e-12:
                continue
            seg_x.append(xg[i] + step * t)
            seg_y.append(h00 * yg[i] + h10 * step * tangents[i] + h01 * yg[i + 1] + h11 * step * tangents[i + 1])
        seg_x.append(np.array([xg[-1]]))
        seg_y.append(np.array([yg[-1]]))
        out_x.append(np.concatenate(seg_x))
        out_y.append(np.concatenate(seg_y))

    return np.concatenate(out_x), np.concatenate(out_y)


def _style_chrom_axes(ax):
    ax.set_facecolor('#FFFFFF')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.spines['bottom'].set_color('#D1D1D6')
    ax.spines['bottom'].set_linewidth(0.9)
    ax.yaxis.grid(True, linestyle='-', linewidth=0.65, color='#ECECEF', zorder=0)
    ax.xaxis.grid(False)
    ax.tick_params(axis='y', length=0, pad=6, colors='#6E6E73')
    ax.tick_params(axis='x', length=3.5, color='#C7C7CC', colors='#6E6E73')
    ax.set_axisbelow(True)


def _style_manhattan_axes(ax):
    ax.set_facecolor('#FFFFFF')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.spines['bottom'].set_color('#D1D1D6')
    ax.spines['bottom'].set_linewidth(0.9)
    ax.yaxis.grid(True, linestyle='-', linewidth=0.65, color='#ECECEF', zorder=0)
    ax.xaxis.grid(False)
    ax.tick_params(axis='y', length=0, pad=6, colors='#6E6E73')
    ax.tick_params(axis='x', length=3.5, color='#C7C7CC', colors='#6E6E73')
    ax.set_axisbelow(True)


def _plot_dots(ax, x_vals, chr_snp_df, dot_color, has_annotation, is_vector, markersize=4.0, alpha=0.38):
    if not has_annotation or 'impact' not in chr_snp_df.columns:
        ax.plot(
            x_vals,
            chr_snp_df['SNPindex'].to_numpy(),
            linestyle='None',
            marker='o',
            markersize=markersize,
            markeredgewidth=0,
            color=dot_color,
            alpha=alpha,
            zorder=2,
            rasterized=is_vector,
        )
        return

    y_all = chr_snp_df['SNPindex'].to_numpy()
    for impact in ('MODIFIER', 'LOW'):
        mask = (chr_snp_df['impact'] == impact).to_numpy()
        if mask.any():
            ax.plot(
                x_vals[mask],
                y_all[mask],
                linestyle='None',
                marker='o',
                markersize=markersize,
                markeredgewidth=0,
                color=dot_color,
                alpha=alpha,
                zorder=2,
                rasterized=is_vector,
            )

    mod_mask = (chr_snp_df['impact'] == 'MODERATE').to_numpy()
    if mod_mask.any():
        ax.plot(
            x_vals[mod_mask],
            y_all[mod_mask],
            linestyle='None',
            marker='o',
            markersize=max(4.6, markersize + 1.2),
            markerfacecolor='#FF9500',
            markeredgecolor='#FFFFFF',
            markeredgewidth=1.0,
            alpha=0.92,
            zorder=6.5,
            rasterized=is_vector,
        )

    high_mask = (chr_snp_df['impact'] == 'HIGH').to_numpy()
    if high_mask.any():
        ax.plot(
            x_vals[high_mask],
            y_all[high_mask],
            linestyle='None',
            marker='o',
            markersize=max(9.0, markersize + 5.5),
            markerfacecolor='#FF3B30',
            markeredgewidth=0,
            alpha=0.20,
            zorder=6.8,
            rasterized=is_vector,
        )
        ax.plot(
            x_vals[high_mask],
            y_all[high_mask],
            linestyle='None',
            marker='o',
            markersize=max(5.8, markersize + 2.2),
            markerfacecolor='#FF3B30',
            markeredgecolor='#FFFFFF',
            markeredgewidth=1.3,
            alpha=0.98,
            zorder=7.2,
            rasterized=is_vector,
        )


def _line_style_for(win_col, line_colors):
    if win_col == 'mean_p95':
        return {'color': line_colors[1], 'linewidth': 1.25, 'linestyle': (0, (4, 3)), 'alpha': 0.80, 'zorder': 4, 'solid_capstyle': 'round'}
    if win_col == 'mean_p99':
        return {'color': line_colors[2], 'linewidth': 1.35, 'linestyle': '-', 'alpha': 0.82, 'zorder': 4, 'solid_capstyle': 'round'}
    return {
        'color': line_colors[0],
        'linewidth': 2.5,
        'linestyle': '-',
        'alpha': 1.0,
        'zorder': 6,
        'solid_capstyle': 'round',
        'solid_joinstyle': 'round',
        'path_effects': [pe.Stroke(linewidth=4.2, foreground='#FFFFFF', alpha=0.92), pe.Normal()],
    }


def _build_legend_handles(line_colors, has_annotation):
    handles = [
        Line2D([0], [0], color=line_colors[0], linewidth=2.5, solid_capstyle='round', label='Mean'),
        Patch(facecolor=line_colors[0], alpha=0.20, edgecolor='none', label='Peak (>p95)'),
        Line2D([0], [0], color=line_colors[1], linewidth=1.25, linestyle=(0, (4, 3)), label='p95'),
        Line2D([0], [0], color=line_colors[2], linewidth=1.35, linestyle='-', label='p99'),
    ]
    if has_annotation:
        handles.append(Line2D([0], [0], marker='o', markersize=6.5, markerfacecolor='#FF3B30', markeredgecolor='#FFFFFF', markeredgewidth=1.1, linestyle='None', label='HIGH'))
        handles.append(Line2D([0], [0], marker='o', markersize=5.6, markerfacecolor='#FF9500', markeredgecolor='#FFFFFF', markeredgewidth=0.9, linestyle='None', label='MODERATE'))
    return handles


def plot_chromosomes(
    out_dir,
    out_format,
    win_grouped,
    snp_by_chr,
    empty_snp,
    grid_rc,
    xmax,
    fig_width,
    fig_height,
    white_space,
    dpi,
    line_colors,
    dot_color,
    has_annotation,
    mutmap_plus=False,
):
    """Render per-chromosome MutMap / MutMap+ SNP-index figure."""
    n_col, n_raw = grid_rc
    total_h = fig_height * n_raw
    fig = plt.figure(figsize=(fig_width * n_col, total_h), facecolor='#FFFFFF')
    is_vector = out_format.lower() in VECTOR_FORMATS

    ylim = (-1.05, 1.05) if mutmap_plus else (0, 1.05)
    yticks = [-1.0, -0.5, 0.0, 0.5, 1.0] if mutmap_plus else [0.0, 0.25, 0.5, 0.75, 1.0]
    hline_y = 0.0 if mutmap_plus else 0.5
    ylabel = '$\\Delta$SNP-index' if mutmap_plus else 'SNP-index'
    prefix = 'delta_snp_index' if mutmap_plus else 'snp_index'

    try:
        for idx, (chr_name, chr_win) in enumerate(win_grouped):
            chr_snp = snp_by_chr.get(chr_name, empty_snp)
            ax = fig.add_subplot(n_raw, n_col, idx + 1)
            _style_chrom_axes(ax)

            if not chr_snp.empty:
                _plot_dots(
                    ax,
                    chr_snp['POSI'].to_numpy(),
                    chr_snp,
                    dot_color,
                    has_annotation,
                    is_vector,
                )

            x_win = chr_win['POSI'].to_numpy()
            y_mean = chr_win['mean_SNPindex'].to_numpy()
            y_p95 = chr_win['mean_p95'].to_numpy()
            y_p99 = chr_win['mean_p99'].to_numpy()

            xs_m, ys_m = _smooth_monotone_curve(x_win, y_mean)
            xs_95, ys_95 = _smooth_monotone_curve(x_win, y_p95)
            xs_99, ys_99 = _smooth_monotone_curve(x_win, y_p99)

            valid_s = np.isfinite(xs_m) & np.isfinite(ys_m) & np.isfinite(ys_95)
            ax.fill_between(
                xs_m, hline_y, ys_m,
                where=np.isfinite(xs_m) & np.isfinite(ys_m),
                interpolate=True, color=line_colors[0], alpha=0.06, linewidth=0, zorder=2.5,
            )
            ax.fill_between(
                xs_m, ys_95, ys_m,
                where=valid_s & (ys_m >= ys_95),
                interpolate=True, color=line_colors[0], alpha=0.20, linewidth=0, zorder=3.5,
            )
            if mutmap_plus:
                ax.fill_between(
                    xs_m, ys_m, -ys_95,
                    where=valid_s & (ys_m <= -ys_95),
                    interpolate=True, color=line_colors[0], alpha=0.20, linewidth=0, zorder=3.5,
                )

            ax.plot(xs_99, ys_99, **_line_style_for('mean_p99', line_colors))
            ax.plot(xs_95, ys_95, **_line_style_for('mean_p95', line_colors))
            if mutmap_plus:
                ax.plot(xs_99, -ys_99, **_line_style_for('mean_p99', line_colors))
                ax.plot(xs_95, -ys_95, **_line_style_for('mean_p95', line_colors))
            ax.plot(xs_m, ys_m, **_line_style_for('mean_SNPindex', line_colors))

            ax.axhline(hline_y, linestyle=(0, (4, 4)), linewidth=0.9, color='#AEAEB2', zorder=1.5)
            ax.set_xlabel('Position (Mbp)', fontsize=9.5, color='#6E6E73', labelpad=5)
            ax.set_ylabel(ylabel, fontsize=9.5, color='#6E6E73', labelpad=6)
            ax.set_xlim(-0.02 * xmax, xmax * 1.02)
            ax.set_ylim(*ylim)
            ax.set_yticks(yticks)
            ax.tick_params(labelsize=9.0, colors='#6E6E73')
            ax.set_title(_chr_label(chr_name), fontsize=11.5, fontweight='semibold', color='#1D1D1F', loc='left', pad=8)

        handles = _build_legend_handles(line_colors, has_annotation=has_annotation)
        fig.legend(
            handles=handles,
            loc='upper center',
            bbox_to_anchor=(0.5, 1.0 - 0.08 / max(total_h, 1.0)),
            ncol=len(handles),
            frameon=False,
            fontsize=9.6,
            handlelength=1.9,
            columnspacing=1.4,
        )
        top_frac = max(0.84, 1.0 - 0.62 / max(total_h, 1.0))
        fig.tight_layout(rect=(0.0, 0.0, 1.0, top_frac), h_pad=white_space, w_pad=1.0)

        eff_dpi = _effective_dpi(fig, dpi, is_vector)
        save_kw = {'bbox_inches': 'tight', 'pad_inches': 0.20, 'facecolor': '#FFFFFF'}
        if eff_dpi is not None:
            save_kw['dpi'] = eff_dpi
        fig.savefig(os.path.join(out_dir, '{}.{}'.format(prefix, out_format)), **save_kw)
    finally:
        plt.close(fig)


def plot_manhattan(
    out_dir,
    out_format,
    win_grouped,
    snp_by_chr,
    empty_snp,
    line_colors,
    dot_color,
    fig_width,
    fig_height,
    dpi,
    has_annotation,
    mutmap_plus=False,
    unplaced_snp=None,
    contig_lengths=None,
):
    """Render side-by-side genome-wide Manhattan plot of SNP-index (or ΔSNP-index)."""
    n_chr = len(win_grouped)
    spans = []
    for chr_name, chr_win in win_grouped:
        chr_snp = snp_by_chr.get(chr_name, empty_snp)
        max_s = float(chr_snp['POSI'].max()) if not chr_snp.empty else 0.0
        max_w = float(chr_win['POSI'].max()) if not chr_win.empty else 0.0
        spans.append(max(max_s, max_w, 1e-4))

    total_span = sum(spans)
    gap = (total_span * 0.015 / max(1, n_chr - 1)) if n_chr > 1 else 0.0
    fig, ax = plt.subplots(
        figsize=(max(fig_width * 2.2, 13.0), max(fig_height * 1.6, 4.4)),
        facecolor='#FFFFFF',
    )
    _style_manhattan_axes(ax)
    is_vector = out_format.lower() in VECTOR_FORMATS
    alt_dot_color = '#A8BCCF'

    ylim = (-1.05, 1.05) if mutmap_plus else (0, 1.05)
    yticks = [-1.0, -0.5, 0.0, 0.5, 1.0] if mutmap_plus else [0.0, 0.25, 0.5, 0.75, 1.0]
    hline_y = 0.0 if mutmap_plus else 0.5
    ylabel = '$\\Delta$SNP-index' if mutmap_plus else 'SNP-index'
    title = 'Genome-wide $\\Delta$SNP-index (MutMap+)' if mutmap_plus else 'Genome-wide SNP-index'
    out_name = 'delta_snp_index_manhattan.{}'.format(out_format) if mutmap_plus else 'snp_index_manhattan.{}'.format(out_format)

    try:
        offset = 0.0
        ticks = []
        labels = []

        for idx, (chr_name, chr_win) in enumerate(win_grouped):
            span = spans[idx]
            start = offset
            end = offset + span
            ticks.append((start + end) * 0.5)
            labels.append(chr_name)

            if idx % 2 == 1:
                ax.axvspan(
                    start,
                    end + (gap if idx < n_chr - 1 else 0.0),
                    color='#F8F8FA',
                    alpha=1.0,
                    zorder=0,
                )

            chr_snp = snp_by_chr.get(chr_name, empty_snp)
            if not chr_snp.empty:
                d_col = dot_color if (idx % 2 == 0) else alt_dot_color
                d_alpha = 0.36 if (idx % 2 == 0) else 0.42
                _plot_dots(
                    ax,
                    chr_snp['POSI'].to_numpy() + offset,
                    chr_snp,
                    d_col,
                    has_annotation,
                    is_vector,
                    markersize=3.2,
                    alpha=d_alpha,
                )

            x_win = chr_win['POSI'].to_numpy() + offset
            y_mean = chr_win['mean_SNPindex'].to_numpy()
            y_p95 = chr_win['mean_p95'].to_numpy()
            y_p99 = chr_win['mean_p99'].to_numpy()
            xs_m, ys_m = _smooth_monotone_curve(x_win, y_mean)
            xs_95, ys_95 = _smooth_monotone_curve(x_win, y_p95)
            xs_99, ys_99 = _smooth_monotone_curve(x_win, y_p99)
            valid_s = np.isfinite(xs_m) & np.isfinite(ys_m) & np.isfinite(ys_95)
            ax.fill_between(
                xs_m, hline_y, ys_m,
                where=np.isfinite(xs_m) & np.isfinite(ys_m),
                interpolate=True, color=line_colors[0], alpha=0.06, linewidth=0, zorder=2.5,
            )
            ax.fill_between(
                xs_m, ys_95, ys_m,
                where=valid_s & (ys_m >= ys_95),
                interpolate=True, color=line_colors[0], alpha=0.20, linewidth=0, zorder=3.5,
            )
            if mutmap_plus:
                ax.fill_between(
                    xs_m, ys_m, -ys_95,
                    where=valid_s & (ys_m <= -ys_95),
                    interpolate=True, color=line_colors[0], alpha=0.20, linewidth=0, zorder=3.5,
                )
            ax.plot(xs_99, ys_99, **_line_style_for('mean_p99', line_colors))
            ax.plot(xs_95, ys_95, **_line_style_for('mean_p95', line_colors))
            if mutmap_plus:
                ax.plot(xs_99, -ys_99, **_line_style_for('mean_p99', line_colors))
                ax.plot(xs_95, -ys_95, **_line_style_for('mean_p95', line_colors))
            ax.plot(xs_m, ys_m, **_line_style_for('mean_SNPindex', line_colors))

            offset = end + gap

        if unplaced_snp is not None and not unplaced_snp.empty:
            other_chroms = sorted(unplaced_snp['CHROM'].unique(), key=natural_chrom_key)
            other_grouped = dict(tuple(unplaced_snp.groupby('CHROM', sort=False)))
            other_spans = []
            for cname in other_chroms:
                cdf = other_grouped[cname]
                max_p = float(cdf['POSI'].max()) if not cdf.empty else 0.0
                clen_mbp = (float(contig_lengths[cname]) / 1_000_000.0) if (contig_lengths and cname in contig_lengths) else 0.0
                other_spans.append(max(clen_mbp, max_p, 0.05))
            raw_other_span = sum(other_spans)
            other_span = min(max(total_span * 0.06, raw_other_span), total_span * 0.14)
            scale = other_span / max(raw_other_span, 1e-6)

            other_start = offset + gap * 0.5
            other_end = other_start + other_span
            ax.axvline(offset + gap * 0.25, color='#94A3B8', linestyle=':', linewidth=1.0, zorder=2)
            ax.axvspan(other_start, other_end, color='#F1F5F9', alpha=0.85, zorder=0)

            local_off = 0.0
            for cname, cspan in zip(other_chroms, other_spans):
                cdf = other_grouped[cname]
                if not cdf.empty:
                    _plot_dots(
                        ax,
                        other_start + (local_off + cdf['POSI'].to_numpy()) * scale,
                        cdf,
                        '#94A3B8',
                        has_annotation,
                        is_vector,
                        markersize=2.6,
                        alpha=0.60,
                    )
                local_off += cspan

            ticks.append((other_start + other_end) * 0.5)
            labels.append('Other\n({})'.format(len(other_chroms)))
            offset = other_end + gap

        total_x = max(offset - gap, 1e-4)
        ax.axhline(hline_y, linestyle=(0, (4, 4)), linewidth=0.9, color='#AEAEB2', zorder=1.5)
        ax.set_xlim(-total_x * 0.008, total_x * 1.008)
        ax.set_ylim(*ylim)
        ax.set_yticks(yticks)
        max_lbl_len = max((len(str(l).splitlines()[0]) for l in labels), default=1)
        if n_chr > 20 or max_lbl_len > 6:
            min_dx = total_x * 0.020
            cand_pairs = list(zip(ticks, labels))
            has_other = bool(cand_pairs and str(cand_pairs[-1][1]).startswith('Other'))
            priority = ([cand_pairs[-1]] if has_other else []) + [cand_pairs[0]] + cand_pairs[1:(-1 if has_other else None)]
            kept_pairs = []
            for tk, lb in priority:
                if all(abs(tk - pk) >= min_dx for pk, _ in kept_pairs):
                    kept_pairs.append((tk, lb))
            kept_pairs.sort(key=lambda x: x[0])
            ax.set_xticks([pk for pk, _ in kept_pairs])
            ax.set_xticklabels([lb for _, lb in kept_pairs], rotation=45, ha='right', fontsize=9.5)
        else:
            ax.set_xticks(ticks)
            ax.set_xticklabels(labels, fontsize=10.5)
        ax.set_xlabel('Chromosome', fontsize=10.0, color='#6E6E73', labelpad=6)
        ax.set_ylabel(ylabel, fontsize=10.0, color='#6E6E73', labelpad=8)
        ax.set_title(title, fontsize=14.0, fontweight='semibold', color='#1D1D1F', loc='left', pad=14)

        handles = _build_legend_handles(line_colors, has_annotation=has_annotation)
        ax.legend(
            handles=handles,
            loc='lower right',
            bbox_to_anchor=(1.0, 1.02),
            ncol=len(handles),
            frameon=False,
            fontsize=9.5,
            handlelength=1.8,
            columnspacing=1.2,
        )

        fig.tight_layout(pad=0.8)
        eff_dpi = _effective_dpi(fig, dpi, is_vector)
        save_kw = {'bbox_inches': 'tight', 'pad_inches': 0.25, 'facecolor': '#FFFFFF'}
        if eff_dpi is not None:
            save_kw['dpi'] = eff_dpi
        fig.savefig(os.path.join(out_dir, out_name), **save_kw)
    finally:
        plt.close(fig)


def render_plots(
    out_dir,
    vcf_path,
    snp_index_df,
    sliding_window_df,
    line_colors,
    dot_color,
    fig_width=6.1,
    fig_height=2.7,
    white_space=0.9,
    out_format='png',
    include_indel=False,
    has_annotation=False,
    chroms=None,
    min_contig_len=0,
    max_contigs=50,
    dpi=150,
    mutmap_plus=False,
):
    """Generate per-chromosome MutMap/MutMap+ plots and genome-wide Manhattan plot."""
    line_cols = [c.strip() for c in line_colors] if isinstance(line_colors, (list, tuple)) else [
        c.strip() for c in line_colors.split(',')
    ]
    d_color = dot_color.strip()

    snp_df = snp_index_df.copy()
    win_df = sliding_window_df.copy()
    snp_df['CHROM'] = snp_df['CHROM'].astype(str)
    snp_df['POSI'] = pd.to_numeric(snp_df['POSI'], errors='coerce') / 1_000_000.0
    win_df['CHROM'] = win_df['CHROM'].astype(str)
    win_df['POSI'] = pd.to_numeric(win_df['POSI'], errors='coerce') / 1_000_000.0

    if not include_indel:
        snp_df = snp_df[snp_df['variant'] == 'snp']

    if snp_df.empty or win_df.empty:
        raise RuntimeError('No records are available for plotting.')

    raw_snp_df = snp_df
    contig_lengths = read_contig_lengths(vcf_path)
    selected_order, snp_df, win_df = filter_and_select_contigs(
        snp_df, win_df, vcf_path,
        chroms=chroms, min_contig_len=min_contig_len, max_contigs=max_contigs,
    )
    n_chr = len(selected_order)
    unplaced_snp = None if chroms else raw_snp_df[~raw_snp_df['CHROM'].isin(set(selected_order))]

    xmax = snp_df['POSI'].max()
    if pd.isna(xmax) or xmax <= 0:
        xmax = win_df['POSI'].max()
    if pd.isna(xmax) or xmax <= 0:
        raise RuntimeError('Failed to determine x-axis range from positions.')

    empty_snp = snp_df.iloc[0:0]
    snp_by_chr = dict(tuple(snp_df.groupby('CHROM', sort=False)))
    win_map = dict(tuple(win_df.groupby('CHROM', sort=False)))
    win_grouped = [(c, win_map[c]) for c in selected_order if c in win_map]
    grid_rc = _grid_dims(n_chr)

    if matplotlib.get_backend().lower() != 'agg':
        try:
            matplotlib.use('Agg')
        except Exception:
            pass

    rc_style = {
        'font.family': 'sans-serif',
        'font.sans-serif': ['SF Pro Display', 'Segoe UI', 'Microsoft YaHei', 'Helvetica Neue', 'Arial', 'DejaVu Sans'],
        'mathtext.default': 'regular',
        'font.size': 10.5,
        'axes.edgecolor': '#D1D1D6',
        'axes.linewidth': 0.9,
        'xtick.direction': 'out',
        'ytick.direction': 'out',
        'xtick.major.size': 3.5,
        'ytick.major.size': 0,
        'xtick.major.width': 0.8,
        'ytick.major.width': 0,
        'pdf.fonttype': 42,
        'ps.fonttype': 42,
        'svg.fonttype': 'none',
    }
    with warnings.catch_warnings(), plt.rc_context(rc_style):
        warnings.simplefilter('ignore', UserWarning)
        plot_chromosomes(
            out_dir, out_format, win_grouped, snp_by_chr, empty_snp, grid_rc, xmax,
            fig_width, fig_height, white_space, dpi, line_cols, d_color, has_annotation,
            mutmap_plus=mutmap_plus,
        )
        plot_manhattan(
            out_dir, out_format, win_grouped, snp_by_chr, empty_snp,
            line_cols, d_color, fig_width, fig_height, dpi, has_annotation,
            mutmap_plus=mutmap_plus, unplaced_snp=unplaced_snp, contig_lengths=contig_lengths,
        )
