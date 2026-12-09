/* Interactive Genome Minimap & Dynamic-Height Chromosome Explorer (Apple macOS Swift Charts Aesthetic) */
(function (root) {
  "use strict";

  const FONT_SANS = '-apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Segoe UI Variable", "Segoe UI", "PingFang SC", "Microsoft YaHei UI", sans-serif';

  const LIGHT_PALETTE = {
    mean: "#007AFF",
    p95: "#FF9500",
    p99: "#FF3B30",
    peakFill: "rgba(0, 122, 255, 0.22)",
    peakFillTop: "rgba(0, 122, 255, 0.28)",
    peakFillBottom: "rgba(0, 122, 255, 0.04)",
    areaTop: "rgba(0, 122, 255, 0.11)",
    areaBottom: "rgba(0, 122, 255, 0.0)",
    dotPrimary: "#8E9AAF",
    dotBulk1: "#32ADE6",
    dotBulk2: "#FF9500",
    high: "#FF3B30",
    highGlow: "rgba(255, 59, 48, 0.22)",
    moderate: "#FF9500",
    moderateGlow: "rgba(255, 149, 0, 0.18)",
    baseline: "rgba(60, 60, 67, 0.28)",
    selTint: "rgba(0, 122, 255, 0.065)",
    brushFill: "rgba(0, 122, 255, 0.12)",
  };

  const DARK_PALETTE = {
    mean: "#0A84FF",
    p95: "#FF9F0A",
    p99: "#FF453A",
    peakFill: "rgba(10, 132, 255, 0.26)",
    peakFillTop: "rgba(10, 132, 255, 0.34)",
    peakFillBottom: "rgba(10, 132, 255, 0.05)",
    areaTop: "rgba(10, 132, 255, 0.15)",
    areaBottom: "rgba(10, 132, 255, 0.0)",
    dotPrimary: "#8E8E93",
    dotBulk1: "#64D2FF",
    dotBulk2: "#FF9F0A",
    high: "#FF453A",
    highGlow: "rgba(255, 69, 58, 0.28)",
    moderate: "#FF9F0A",
    moderateGlow: "rgba(255, 159, 10, 0.24)",
    baseline: "rgba(235, 235, 245, 0.26)",
    selTint: "rgba(10, 132, 255, 0.12)",
    brushFill: "rgba(10, 132, 255, 0.18)",
  };

  const PALETTE = LIGHT_PALETTE;

  function themeColors() {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const base = isDark ? DARK_PALETTE : LIGHT_PALETTE;
    const cs = getComputedStyle(document.documentElement);
    const get = (v, fb) => (cs.getPropertyValue(v) || "").trim() || fb;
    return {
      isDark,
      surface: get("--surface", isDark ? "#1c1c1e" : "#ffffff"),
      surfaceSub: get("--surface-sub", isDark ? "#242426" : "#f9f9fb"),
      ink: get("--ink", isDark ? "#f5f5f7" : "#1d1d1f"),
      muted: get("--ink-muted", isDark ? "#98989d" : "#6e6e73"),
      border: get("--border", isDark ? "rgba(255,255,255,0.10)" : "rgba(60,60,67,0.11)"),
      borderStrong: get("--border-strong", isDark ? "rgba(255,255,255,0.18)" : "rgba(60,60,67,0.19)"),
      signal: base.mean,
      grid: get("--grid-line", isDark ? "rgba(255,255,255,0.08)" : "rgba(60,60,67,0.075)"),
      ...base,
    };
  }

  function resizeHiDpiCanvas(canvas, cssHeight) {
    const dpr = Math.max(window.devicePixelRatio || 1, 2);
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(320, Math.round(rect.width || (canvas.parentElement && canvas.parentElement.clientWidth) || 900));
    const h = cssHeight;
    canvas.style.height = `${h}px`;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, w, h };
  }

  function getMetricMeta(dataset, metric) {
    const pal = themeColors();
    const isQtl = dataset.tool === "qtlseq";
    if (!isQtl || metric === "delta") {
      if (isQtl) {
        return {
          key: "delta",
          label: "ΔSNP-index",
          yMin: -1.08,
          yMax: 1.08,
          ticks: [-1.0, -0.5, 0.0, 0.5, 1.0],
          baseline: 0.0,
          twoSided: true,
          showCI: true,
          dotColor: pal.dotPrimary,
          varVal: (v) => v.delta,
          winVal: (w) => w.meanIdx,
        };
      }
      const isPlus = dataset.tool === "mutmap_plus";
      return {
        key: "snpIndex",
        label: isPlus ? "ΔSNP-index" : "SNP-index",
        yMin: isPlus ? -1.08 : -0.05,
        yMax: isPlus ? 1.08 : 1.06,
        ticks: isPlus ? [-1.0, -0.5, 0.0, 0.5, 1.0] : [0.0, 0.25, 0.5, 0.75, 1.0],
        baseline: isPlus ? 0.0 : 0.5,
        twoSided: isPlus,
        showCI: true,
        dotColor: pal.dotPrimary,
        varVal: (v) => v.snpIndex,
        winVal: (w) => w.meanIdx,
      };
    }
    if (metric === "bulk1") {
      return {
        key: "bulk1",
        label: "Bulk 1 SNP-index",
        yMin: -0.05,
        yMax: 1.06,
        ticks: [0.0, 0.25, 0.5, 0.75, 1.0],
        baseline: 0.5,
        twoSided: false,
        showCI: false,
        dotColor: pal.dotBulk1,
        varVal: (v) => v.bulk1Idx,
        winVal: (w) => w.meanBulk1,
      };
    }
    return {
      key: "bulk2",
      label: "Bulk 2 SNP-index",
      yMin: -0.05,
      yMax: 1.06,
      ticks: [0.0, 0.25, 0.5, 0.75, 1.0],
      baseline: 0.5,
      twoSided: false,
      showCI: false,
      dotColor: pal.dotBulk2,
      varVal: (v) => v.bulk2Idx,
      winVal: (w) => w.meanBulk2,
    };
  }

  function getActiveTracks(dataset, state) {
    if (!dataset || dataset.tool !== "qtlseq") {
      return [getMetricMeta(dataset, (state && state.metric) || "delta")];
    }
    const qt = state && state.qtlTracks;
    if (!qt) {
      return [
        getMetricMeta(dataset, "bulk1"),
        getMetricMeta(dataset, "bulk2"),
        getMetricMeta(dataset, "delta"),
      ];
    }
    const keys = ["bulk1", "bulk2", "delta"].filter((k) => Boolean(qt[k]));
    return (keys.length ? keys : ["delta"]).map((k) => getMetricMeta(dataset, k));
  }

  function getOverviewMetricKey(dataset, state) {
    if (!dataset || dataset.tool !== "qtlseq") return "delta";
    const qt = state && state.qtlTracks;
    if (!qt || qt.delta) return "delta";
    const active = getActiveTracks(dataset, state);
    return active.length ? active[0].key : "delta";
  }

  function computeTrackBands(tracks, topY, totalH, gap) {
    const n = tracks.length;
    if (n <= 1) return [{ meta: tracks[0], top: topY, height: totalH }];
    const availH = Math.max(90, totalH - gap * (n - 1));
    const hasDelta = tracks.some((t) => t.key === "delta");
    const weights = n === 3
      ? tracks.map((t) => (t.key === "delta" ? 0.42 : 0.29))
      : (hasDelta ? tracks.map((t) => (t.key === "delta" ? 0.56 : 0.44)) : [0.5, 0.5]);
    const wSum = weights.reduce((a, b) => a + b, 0) || 1;
    let curY = topY;
    return tracks.map((meta, idx) => {
      const h = (availH * weights[idx]) / wSum;
      const band = { meta, top: curY, height: h };
      curY += h + gap;
      return band;
    });
  }

  function computeManhattanLayout(dataset, analysis, plotW) {
    const chroms = (dataset.primaryChroms && dataset.primaryChroms.length ? dataset.primaryChroms : dataset.chroms).slice(0, 50);
    const otherChroms = dataset.otherChroms || [];
    const spans = chroms.map((c) => {
      const len = dataset.chromLengths[c] || 1;
      const vars = analysis.byChr.get(c) || [];
      const wins = analysis.windowsByChr.get(c) || [];
      const maxV = vars.length ? vars[vars.length - 1].pos : 0;
      const maxW = wins.length ? wins[wins.length - 1].pos : 0;
      return Math.max(len, maxV, maxW, 1000);
    });

    let otherSpan = 0;
    const otherVars = [];
    if (otherChroms.length > 0) {
      let sumOtherLen = 0;
      for (const oc of otherChroms) {
        sumOtherLen += (dataset.chromLengths[oc] || 1000);
        const ov = analysis.byChr.get(oc) || [];
        for (const v of ov) otherVars.push(v);
      }
      const medianSpan = spans.length ? spans[Math.floor(spans.length / 2)] : 1000000;
      otherSpan = Math.max(medianSpan * 0.45, Math.min(sumOtherLen, medianSpan * 0.9));
    }

    const allSpans = otherSpan > 0 ? [...spans, otherSpan] : spans;
    const totalRaw = allSpans.reduce((a, b) => a + b, 0) || 1;
    const nSlots = allSpans.length;
    const gapPx = nSlots > 1 ? Math.min(6, Math.max(3, plotW * 0.005)) : 0;
    const usableW = Math.max(50, plotW - gapPx * Math.max(0, nSlots - 1));

    let xCursor = 0;
    const regions = [];
    for (let i = 0; i < chroms.length; i++) {
      const wPx = (spans[i] / totalRaw) * usableW;
      regions.push({ chrom: chroms[i], spanBp: spans[i], x0: xCursor, x1: xCursor + wPx, idx: i, isOther: false });
      xCursor += wPx + gapPx;
    }
    if (otherSpan > 0) {
      const wPx = (otherSpan / totalRaw) * usableW;
      regions.push({
        chrom: `Other (${otherChroms.length})`,
        spanBp: otherSpan,
        x0: xCursor,
        x1: xCursor + wPx,
        idx: chroms.length,
        isOther: true,
        otherChroms,
        otherVars,
      });
    }
    return { regions, totalBp: totalRaw };
  }

  /* ================= 单调保形三次样条（Apple Swift Charts 平滑曲线） ================= */
  function splitFiniteSegments(coords) {
    const segs = [];
    let cur = [];
    for (let i = 0; i < coords.length; i++) {
      const p = coords[i];
      if (!p || !Number.isFinite(p[0]) || !Number.isFinite(p[1])) {
        if (cur.length) {
          segs.push(cur);
          cur = [];
        }
      } else {
        cur.push(p);
      }
    }
    if (cur.length) segs.push(cur);
    return segs;
  }

  function monotoneTangents(pts) {
    const n = pts.length;
    if (n <= 1) return [0];
    const dx = new Array(n - 1);
    const dy = new Array(n - 1);
    const m = new Array(n - 1);
    for (let i = 0; i < n - 1; i++) {
      dx[i] = pts[i + 1][0] - pts[i][0];
      dy[i] = pts[i + 1][1] - pts[i][1];
      m[i] = Math.abs(dx[i]) > 1e-6 ? dy[i] / dx[i] : 0;
    }
    const t = new Array(n);
    t[0] = m[0];
    t[n - 1] = m[n - 2];
    for (let i = 1; i < n - 1; i++) {
      if (m[i - 1] * m[i] <= 0) {
        t[i] = 0;
      } else {
        const w1 = 2 * dx[i] + dx[i - 1];
        const w2 = dx[i] + 2 * dx[i - 1];
        t[i] = (w1 + w2) / (w1 / m[i - 1] + w2 / m[i]);
      }
    }
    return t;
  }

  function traceSmoothSegment(ctx, pts, moveToFirst) {
    const n = pts.length;
    if (n === 0) return;
    if (moveToFirst) ctx.moveTo(pts[0][0], pts[0][1]);
    else ctx.lineTo(pts[0][0], pts[0][1]);
    if (n === 1) return;
    if (n === 2) {
      ctx.lineTo(pts[1][0], pts[1][1]);
      return;
    }
    const tangents = monotoneTangents(pts);
    for (let i = 0; i < n - 1; i++) {
      const step = pts[i + 1][0] - pts[i][0];
      if (Math.abs(step) <= 1e-6) {
        ctx.lineTo(pts[i + 1][0], pts[i + 1][1]);
        continue;
      }
      const c1x = pts[i][0] + step / 3;
      const c1y = pts[i][1] + (tangents[i] * step) / 3;
      const c2x = pts[i + 1][0] - step / 3;
      const c2y = pts[i + 1][1] - (tangents[i + 1] * step) / 3;
      ctx.bezierCurveTo(c1x, c1y, c2x, c2y, pts[i + 1][0], pts[i + 1][1]);
    }
  }

  function smoothSvgPath(points) {
    const segs = splitFiniteSegments(points);
    const chunks = [];
    for (const pts of segs) {
      const n = pts.length;
      if (n === 0) continue;
      chunks.push(`M${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`);
      if (n === 2) {
        chunks.push(`L${pts[1][0].toFixed(1)},${pts[1][1].toFixed(1)}`);
        continue;
      }
      if (n > 2) {
        const tangents = monotoneTangents(pts);
        for (let i = 0; i < n - 1; i++) {
          const step = pts[i + 1][0] - pts[i][0];
          if (Math.abs(step) <= 1e-6) {
            chunks.push(`L${pts[i + 1][0].toFixed(1)},${pts[i + 1][1].toFixed(1)}`);
          } else {
            const c1x = pts[i][0] + step / 3;
            const c1y = pts[i][1] + (tangents[i] * step) / 3;
            const c2x = pts[i + 1][0] - step / 3;
            const c2y = pts[i + 1][1] - (tangents[i + 1] * step) / 3;
            chunks.push(
              `C${c1x.toFixed(1)},${c1y.toFixed(1)} ${c2x.toFixed(1)},${c2y.toFixed(1)} ${pts[i + 1][0].toFixed(1)},${pts[i + 1][1].toFixed(1)}`
            );
          }
        }
      }
    }
    return chunks.join(" ");
  }

  function drawVariantDot(ctx, x, y, v, baseColor, pal, isSelected, opts, compact) {
    if (isSelected) {
      ctx.save();
      ctx.beginPath();
      ctx.arc(x, y, 10, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(0, 122, 255, 0.20)";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(x, y, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = pal.mean;
      ctx.fill();
      ctx.strokeStyle = pal.surface;
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.restore();
      return;
    }
    const showHigh = !opts || opts.showHigh !== false;
    const showMod = !opts || opts.showModerate !== false;
    if (v.impact === "HIGH" && showHigh) {
      ctx.save();
      if (!compact) {
        ctx.beginPath();
        ctx.arc(x, y, 8.2, 0, Math.PI * 2);
        ctx.fillStyle = pal.highGlow;
        ctx.fill();
      }
      ctx.beginPath();
      ctx.arc(x, y, compact ? 3.2 : 4.5, 0, Math.PI * 2);
      ctx.fillStyle = pal.high;
      ctx.fill();
      ctx.strokeStyle = pal.surface;
      ctx.lineWidth = compact ? 1.2 : 1.7;
      ctx.stroke();
      ctx.restore();
    } else if (v.impact === "MODERATE" && showMod) {
      ctx.save();
      if (!compact) {
        ctx.beginPath();
        ctx.arc(x, y, 6.4, 0, Math.PI * 2);
        ctx.fillStyle = pal.moderateGlow;
        ctx.fill();
      }
      ctx.beginPath();
      ctx.arc(x, y, compact ? 2.6 : 3.6, 0, Math.PI * 2);
      ctx.fillStyle = pal.moderate;
      ctx.fill();
      ctx.strokeStyle = pal.surface;
      ctx.lineWidth = compact ? 1.0 : 1.4;
      ctx.stroke();
      ctx.restore();
    } else {
      ctx.fillStyle = baseColor;
      ctx.globalAlpha = compact ? 0.34 : 0.40;
      ctx.beginPath();
      ctx.arc(x, y, compact ? 1.6 : 2.15, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
    }
  }

  function drawLineSeries(ctx, pts, xFn, yFn, color, width, dash, haloSurface, smooth) {
    const coords = pts.map((p) => {
      const yVal = yFn(p);
      return Number.isFinite(yVal) ? [xFn(p), yVal] : null;
    });
    const segs = splitFiniteSegments(coords);
    if (!segs.length) return;

    if (haloSurface) {
      drawLineSeries(ctx, pts, xFn, yFn, haloSurface, width + 2.2, dash, null, smooth);
    }

    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    if (dash) ctx.setLineDash(dash);
    ctx.beginPath();
    for (const seg of segs) {
      if (smooth) {
        traceSmoothSegment(ctx, seg, true);
      } else {
        ctx.moveTo(seg[0][0], seg[0][1]);
        for (let i = 1; i < seg.length; i++) ctx.lineTo(seg[i][0], seg[i][1]);
      }
    }
    ctx.stroke();
    ctx.restore();
  }

  function drawSoftAreaUnderCurve(ctx, wins, xFn, yScale, metricMeta, bandTop, bandBottom, pal) {
    if (!wins.length) return;
    const baseY = yScale(metricMeta.baseline);
    const coords = wins.map((w) => {
      const v = metricMeta.winVal(w);
      return Number.isFinite(v) ? [xFn(w.pos), yScale(v)] : null;
    });
    const segs = splitFiniteSegments(coords);
    if (!segs.length) return;

    ctx.save();
    const grad = ctx.createLinearGradient(0, bandTop, 0, bandBottom);
    if (metricMeta.twoSided) {
      grad.addColorStop(0, pal.areaTop);
      grad.addColorStop(0.5, pal.areaBottom);
      grad.addColorStop(1, pal.areaTop);
    } else {
      grad.addColorStop(0, pal.areaTop);
      grad.addColorStop(1, pal.areaBottom);
    }
    ctx.fillStyle = grad;

    for (const seg of segs) {
      if (seg.length < 2) continue;
      ctx.beginPath();
      traceSmoothSegment(ctx, seg, true);
      ctx.lineTo(seg[seg.length - 1][0], baseY);
      ctx.lineTo(seg[0][0], baseY);
      ctx.closePath();
      ctx.fill();
    }
    ctx.restore();
  }

  function drawPeakFill(ctx, wins, xFn, yScale, metricMeta, pal, bandTop, bandBottom) {
    if (!metricMeta.showCI || !wins.length) return;
    ctx.save();
    const grad = ctx.createLinearGradient(0, bandTop, 0, bandBottom);
    if (metricMeta.twoSided) {
      grad.addColorStop(0, pal.peakFillTop);
      grad.addColorStop(0.5, pal.peakFillBottom);
      grad.addColorStop(1, pal.peakFillTop);
    } else {
      grad.addColorStop(0, pal.peakFillTop);
      grad.addColorStop(1, pal.peakFillBottom);
    }
    ctx.fillStyle = grad;

    const drawSide = (sign) => {
      let runTop = [];
      let runBot = [];
      const flush = () => {
        if (runTop.length >= 2) {
          ctx.beginPath();
          traceSmoothSegment(ctx, runTop, true);
          for (let j = runBot.length - 1; j >= 0; j--) {
            ctx.lineTo(runBot[j][0], runBot[j][1]);
          }
          ctx.closePath();
          ctx.fill();
        }
        runTop = [];
        runBot = [];
      };
      for (let i = 0; i < wins.length; i++) {
        const w = wins[i];
        const mv = metricMeta.winVal(w);
        const p95 = sign * Math.abs(w.meanP95);
        const active = Number.isFinite(mv) && Number.isFinite(p95) && (sign > 0 ? mv > p95 : mv < p95);
        if (active) {
          const x = xFn(w.pos);
          runTop.push([x, yScale(mv)]);
          runBot.push([x, yScale(p95)]);
        } else {
          flush();
        }
      }
      flush();
    };
    drawSide(1);
    if (metricMeta.twoSided) drawSide(-1);
    ctx.restore();
  }

  function drawCrispAxesAndGrid(ctx, pad, plotW, plotH, yScale, metricMeta, pal, showYTitle, compact) {
    ctx.font = compact
      ? `500 10.5px ${FONT_SANS}`
      : `500 11.5px ${FONT_SANS}`;
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    const ticks = compact ? (metricMeta.twoSided ? [-1.0, 0.0, 1.0] : [0.0, 0.5, 1.0]) : metricMeta.ticks;
    for (const tick of ticks) {
      const y = yScale(tick);
      ctx.save();
      const isBase = Math.abs(tick - metricMeta.baseline) < 1e-6;
      ctx.strokeStyle = isBase ? pal.baseline : pal.grid;
      if (isBase) ctx.setLineDash([4, 4]);
      ctx.lineWidth = isBase ? 1.05 : 0.9;
      ctx.beginPath();
      ctx.moveTo(pad.l, y);
      ctx.lineTo(pad.l + plotW, y);
      ctx.stroke();
      ctx.restore();
      ctx.fillStyle = pal.muted;
      ctx.fillText(tick.toFixed(metricMeta.twoSided ? 1 : (compact ? 1 : 2)), pad.l - 9, y);
    }

    if (showYTitle) {
      ctx.save();
      ctx.translate(15, pad.t + plotH / 2);
      ctx.rotate(-Math.PI / 2);
      ctx.textAlign = "center";
      ctx.fillStyle = pal.muted;
      ctx.font = `600 11.5px ${FONT_SANS}`;
      ctx.fillText(metricMeta.label, 0, 0);
      ctx.restore();
    }
  }

  function drawMinimalBottomAxis(ctx, pad, plotW, plotH, pal) {
    ctx.save();
    ctx.strokeStyle = pal.borderStrong;
    ctx.lineWidth = 1.0;
    ctx.beginPath();
    ctx.moveTo(pad.l, pad.t + plotH);
    ctx.lineTo(pad.l + plotW, pad.t + plotH);
    ctx.stroke();
    ctx.restore();
  }

  function shortenContigLabel(name, maxLen) {
    const lim = maxLen || 16;
    const s = String(name || "");
    if (s.length <= lim) return s;
    const head = Math.max(4, Math.min(6, Math.floor((lim - 1) / 2)));
    const tail = Math.max(4, lim - head - 1);
    return `${s.slice(0, head)}…${s.slice(-tail)}`;
  }

  function planOverviewXLabels(regions, padL, plotW, selectedChrom, peakChromSet, measureFn) {
    const meas = typeof measureFn === "function" ? measureFn : (t) => String(t).length * 6.4;
    const cands = (regions || []).map((reg) => {
      const label = shortenContigLabel(reg.chrom, 16);
      const cx = padL + (reg.x0 + reg.x1) / 2;
      const tw = meas(label);
      return {
        reg,
        cx,
        drawX: cx,
        align: "center",
        left: cx - tw / 2,
        right: cx + tw / 2,
        label,
        tw,
        isSelected: !reg.isOther && reg.chrom === selectedChrom,
        isPeak: Boolean(!reg.isOther && peakChromSet && peakChromSet.has(reg.chrom)),
      };
    });
    if (!cands.length) return { rotated: false, padBottom: 24, items: [] };

    if (cands[0].left < padL - 2) {
      cands[0].align = "left";
      cands[0].drawX = padL;
      cands[0].left = padL;
      cands[0].right = padL + cands[0].tw;
    }
    const last = cands[cands.length - 1];
    if (last.right > padL + plotW + 2) {
      last.align = "right";
      last.drawX = padL + plotW;
      last.right = padL + plotW;
      last.left = padL + plotW - last.tw;
    }

    let fitsHoriz = cands[0].left >= padL - 2 && last.right <= padL + plotW + 2;
    for (let i = 1; fitsHoriz && i < cands.length; i++) {
      if (cands[i].left < cands[i - 1].right + 6) {
        fitsHoriz = false;
      }
    }
    if (fitsHoriz) {
      return { rotated: false, padBottom: 24, items: cands };
    }

    const angle = (40 * Math.PI) / 180;
    const cos40 = Math.cos(angle);
    const sin40 = Math.sin(angle);
    const minPitch = 15;
    const ordered = [
      ...cands.filter((c) => c.isSelected),
      ...cands.filter((c) => !c.isSelected && c.isPeak),
      ...cands.filter((c) => !c.isSelected && !c.isPeak && (c.reg.idx === 0 || c.reg.isOther)),
      ...cands.filter((c) => !c.isSelected && !c.isPeak && c.reg.idx !== 0 && !c.reg.isOther),
    ];

    const placed = [];
    for (const c of ordered) {
      const collides = placed.some((p) => Math.abs(c.cx - p.cx) < minPitch);
      if (collides && !(c.isSelected && placed.length === 0)) continue;
      let lbl = c.label;
      let tw = c.tw;
      if (c.cx - tw * cos40 < 4) {
        for (let lim = 12; lim >= 7; lim -= 2) {
          const candLbl = shortenContigLabel(c.reg.chrom, lim);
          const candTw = meas(candLbl);
          lbl = candLbl;
          tw = candTw;
          if (c.cx - tw * cos40 >= 4) break;
        }
      }
      placed.push({ ...c, label: lbl, tw });
    }
    placed.sort((a, b) => a.cx - b.cx);
    const maxTw = placed.reduce((m, p) => Math.max(m, p.tw), 24);
    const padBottom = Math.min(82, Math.max(50, Math.ceil(maxTw * sin40 + 18)));
    return { rotated: true, padBottom, items: placed };
  }

  function renderOverviewToCtx(ctx, w, h, dataset, analysis, state) {
    const pal = themeColors();
    const metricMeta = getMetricMeta(dataset, getOverviewMetricKey(dataset, state));
    const provPad = { l: 48, r: 14 };
    const plotW = Math.max(100, w - provPad.l - provPad.r);
    const { regions } = computeManhattanLayout(dataset, analysis, plotW);
    const peakChromSet = new Set((analysis && analysis.intervals ? analysis.intervals : []).map((iv) => iv.chrom));
    const xLabelPlan = planOverviewXLabels(regions, provPad.l, plotW, state.selectedChrom, peakChromSet, (txt) => {
      ctx.font = `500 11px ${FONT_SANS}`;
      return ctx.measureText(txt).width;
    });
    const pad = { l: provPad.l, r: provPad.r, t: 10, b: xLabelPlan.padBottom };
    const plotH = Math.max(50, h - pad.t - pad.b);

    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = pal.surface;
    ctx.fillRect(0, 0, w, h);

    const yScale = (v) => pad.t + ((metricMeta.yMax - v) / (metricMeta.yMax - metricMeta.yMin)) * plotH;

    for (const reg of regions) {
      const xStart = pad.l + reg.x0;
      const bandW = reg.x1 - reg.x0;
      if (reg.idx % 2 === 1) {
        ctx.fillStyle = pal.surfaceSub;
        ctx.fillRect(xStart, pad.t, bandW, plotH);
      }
      if (!reg.isOther && reg.chrom === state.selectedChrom) {
        ctx.fillStyle = pal.selTint;
        ctx.fillRect(xStart, pad.t, bandW, plotH);
        ctx.fillStyle = pal.signal;
        ctx.beginPath();
        if (ctx.roundRect) {
          ctx.roundRect(xStart, pad.t, bandW, 3, [2, 2, 0, 0]);
        } else {
          ctx.rect(xStart, pad.t, bandW, 3);
        }
        ctx.fill();
      }
      if (reg.isOther && reg.idx > 0) {
        ctx.save();
        ctx.strokeStyle = pal.borderStrong;
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        ctx.moveTo(xStart - 2, pad.t);
        ctx.lineTo(xStart - 2, pad.t + plotH);
        ctx.stroke();
        ctx.restore();
      }
    }

    drawCrispAxesAndGrid(ctx, pad, plotW, plotH, yScale, metricMeta, pal, false, true);

    const impactOpts = {
      showHigh: state.showHigh !== false,
      showModerate: state.showModerate !== false,
    };

    for (const reg of regions) {
      const xBase = pad.l + reg.x0;
      const bw = reg.x1 - reg.x0;
      if (reg.isOther) {
        const vars = reg.otherVars || [];
        const nO = vars.length || 1;
        const stride = nO > 800 ? Math.ceil(nO / 800) : 1;
        for (let i = 0; i < nO; i += stride) {
          const v = vars[i];
          const x = xBase + ((i + 0.5) / nO) * bw;
          drawVariantDot(ctx, x, yScale(metricMeta.varVal(v)), v, metricMeta.dotColor, pal, false, impactOpts, true);
        }
      } else {
        const xMap = (bp) => xBase + (Math.min(Math.max(bp, 0), reg.spanBp) / reg.spanBp) * bw;
        const wins = analysis.windowsByChr.get(reg.chrom) || [];
        if (wins.length > 0) {
          drawSoftAreaUnderCurve(ctx, wins, xMap, yScale, metricMeta, pad.t, pad.t + plotH, pal);
          drawPeakFill(ctx, wins, xMap, yScale, metricMeta, pal, pad.t, pad.t + plotH);
        }

        const vars = analysis.byChr.get(reg.chrom) || [];
        const stride = vars.length > 1500 ? Math.ceil(vars.length / 1500) : 1;
        for (let i = 0; i < vars.length; i++) {
          const v = vars[i];
          const isHighActive = v.impact === "HIGH" && impactOpts.showHigh;
          if (!isHighActive && i % stride !== 0) continue;
          drawVariantDot(ctx, xMap(v.pos), yScale(metricMeta.varVal(v)), v, metricMeta.dotColor, pal, false, impactOpts, true);
        }

        if (wins.length > 0) {
          if (metricMeta.showCI) {
            if (metricMeta.twoSided) {
              drawLineSeries(ctx, wins, (u) => xMap(u.pos), (u) => yScale(Math.abs(u.meanP99)), pal.p99, 1.05, null, null, true);
              drawLineSeries(ctx, wins, (u) => xMap(u.pos), (u) => yScale(-Math.abs(u.meanP99)), pal.p99, 1.05, null, null, true);
              drawLineSeries(ctx, wins, (u) => xMap(u.pos), (u) => yScale(Math.abs(u.meanP95)), pal.p95, 0.95, [3, 3], null, true);
              drawLineSeries(ctx, wins, (u) => xMap(u.pos), (u) => yScale(-Math.abs(u.meanP95)), pal.p95, 0.95, [3, 3], null, true);
            } else {
              drawLineSeries(ctx, wins, (u) => xMap(u.pos), (u) => yScale(u.meanP99), pal.p99, 1.05, null, null, true);
              drawLineSeries(ctx, wins, (u) => xMap(u.pos), (u) => yScale(u.meanP95), pal.p95, 0.95, [3, 3], null, true);
            }
          }
          drawLineSeries(ctx, wins, (u) => xMap(u.pos), (u) => yScale(metricMeta.winVal(u)), pal.mean, 2.0, null, pal.surface, true);
        }
      }
    }

    drawMinimalBottomAxis(ctx, pad, plotW, plotH, pal);

    if (!xLabelPlan.rotated) {
      ctx.textBaseline = "top";
      for (const it of xLabelPlan.items) {
        ctx.textAlign = it.align || "center";
        ctx.fillStyle = it.isSelected ? pal.signal : pal.muted;
        ctx.font = it.isSelected ? `600 11px ${FONT_SANS}` : `500 11px ${FONT_SANS}`;
        ctx.fillText(it.label, it.drawX !== undefined ? it.drawX : it.cx, pad.t + plotH + 6);
      }
    } else {
      const rot = -(40 * Math.PI) / 180;
      for (const it of xLabelPlan.items) {
        ctx.save();
        ctx.translate(it.cx, pad.t + plotH + 6);
        ctx.rotate(rot);
        ctx.textAlign = "right";
        ctx.textBaseline = "top";
        ctx.fillStyle = it.isSelected ? pal.signal : pal.muted;
        ctx.font = it.isSelected ? `600 10.5px ${FONT_SANS}` : `500 10.5px ${FONT_SANS}`;
        ctx.fillText(it.label, 0, 0);
        ctx.restore();
      }
    }

    return regions.filter((r) => !r.isOther).map((r) => ({
      chrom: r.chrom,
      x0: pad.l + r.x0,
      x1: pad.l + r.x1,
      spanBp: r.spanBp,
    }));
  }

  function drawOverview(canvas, dataset, analysis, state) {
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const wEst = Math.max(320, Math.round(rect.width || (canvas.parentElement && canvas.parentElement.clientWidth) || 900));
    const { regions } = computeManhattanLayout(dataset, analysis, Math.max(100, wEst - 62));
    const peakChromSet = new Set((analysis && analysis.intervals ? analysis.intervals : []).map((iv) => iv.chrom));
    const xLabelPlan = planOverviewXLabels(regions, 48, Math.max(100, wEst - 62), state && state.selectedChrom, peakChromSet);
    const cssHeight = xLabelPlan.rotated ? 132 + xLabelPlan.padBottom : 156;
    const { ctx, w, h } = resizeHiDpiCanvas(canvas, cssHeight);
    canvas._chrRegions = renderOverviewToCtx(ctx, w, h, dataset, analysis, state);
  }

  function renderChrToCtx(ctx, w, h, dataset, analysis, state) {
    const pal = themeColors();
    const tracks = getActiveTracks(dataset, state);
    const chrom = state.selectedChrom;
    const chromLen = dataset.chromLengths[chrom] || 1;
    const xStart = state.zoomRange ? state.zoomRange[0] : 0;
    const xEnd = state.zoomRange ? state.zoomRange[1] : chromLen;
    const span = Math.max(1, xEnd - xStart);
    const chromVars = analysis.byChr.get(chrom) || [];
    const chromWins = analysis.windowsByChr.get(chrom) || [];

    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = pal.surface;
    ctx.fillRect(0, 0, w, h);

    const pad = { l: 58, r: 28, t: 14, b: 30 };
    const plotW = Math.max(120, w - pad.l - pad.r);
    const totalPlotH = Math.max(120, h - pad.t - pad.b);
    const gap = tracks.length > 1 ? 14 : 0;
    const bands = computeTrackBands(tracks, pad.t, totalPlotH, gap);
    const xScale = (pos) => pad.l + ((pos - xStart) / span) * plotW;

    const visWins = chromWins.filter((u) => u.pos >= xStart - span * 0.2 && u.pos <= xEnd + span * 0.2);
    const visVars = [];
    for (let i = 0; i < chromVars.length; i++) {
      const v = chromVars[i];
      if (v.pos >= xStart && v.pos <= xEnd) visVars.push(v);
    }
    const stride = visVars.length > 6000 ? Math.ceil(visVars.length / 6000) : 1;
    const hits = [];

    for (const band of bands) {
      const mMeta = band.meta;
      const subPad = { l: pad.l, r: pad.r, t: band.top, b: 0 };
      const subH = band.height;
      const yScale = (val) => band.top + ((mMeta.yMax - val) / (mMeta.yMax - mMeta.yMin)) * subH;
      const compact = subH < 105;

      drawCrispAxesAndGrid(ctx, subPad, plotW, subH, yScale, mMeta, pal, tracks.length === 1, compact);

      ctx.save();
      ctx.beginPath();
      ctx.rect(pad.l, band.top, plotW, subH);
      ctx.clip();

      drawSoftAreaUnderCurve(ctx, visWins, xScale, yScale, mMeta, band.top, band.top + subH, pal);
      drawPeakFill(ctx, visWins, xScale, yScale, mMeta, pal, band.top, band.top + subH);

      const impactOpts = {
        showHigh: state.showHigh !== false,
        showModerate: state.showModerate !== false,
      };
      // 先画背景普通散点，再画置信线和平滑主线，最后将 HIGH/MODERATE 发光焦点圆点置于顶层，视觉层次极其清澈！
      const specialPoints = [];
      for (let i = 0; i < visVars.length; i++) {
        const v = visVars[i];
        const isSpecial = (v.impact === "HIGH" && impactOpts.showHigh) || (v.impact === "MODERATE" && impactOpts.showModerate);
        const isSel = state.selectedVariant && state.selectedVariant.chrom === v.chrom && state.selectedVariant.pos === v.pos;
        if (!isSpecial && !isSel && i % stride !== 0) continue;
        const vx = xScale(v.pos);
        const vy = yScale(mMeta.varVal(v));
        if (isSpecial || isSel) {
          specialPoints.push({ vx, vy, v, isSel });
        } else {
          drawVariantDot(ctx, vx, vy, v, mMeta.dotColor, pal, false, impactOpts, false);
        }
        hits.push({ x: vx, y: vy, v, trackKey: mMeta.key, trackLabel: mMeta.label });
      }

      if (mMeta.showCI) {
        ctx.save();
        ctx.globalAlpha = 0.80;
        if (mMeta.twoSided) {
          drawLineSeries(ctx, visWins, (u) => xScale(u.pos), (u) => yScale(Math.abs(u.meanP99)), pal.p99, 1.35, null, null, true);
          drawLineSeries(ctx, visWins, (u) => xScale(u.pos), (u) => yScale(-Math.abs(u.meanP99)), pal.p99, 1.35, null, null, true);
          drawLineSeries(ctx, visWins, (u) => xScale(u.pos), (u) => yScale(Math.abs(u.meanP95)), pal.p95, 1.25, [5, 4], null, true);
          drawLineSeries(ctx, visWins, (u) => xScale(u.pos), (u) => yScale(-Math.abs(u.meanP95)), pal.p95, 1.25, [5, 4], null, true);
        } else {
          drawLineSeries(ctx, visWins, (u) => xScale(u.pos), (u) => yScale(u.meanP99), pal.p99, 1.35, null, null, true);
          drawLineSeries(ctx, visWins, (u) => xScale(u.pos), (u) => yScale(u.meanP95), pal.p95, 1.25, [5, 4], null, true);
        }
        ctx.restore();
      }

      drawLineSeries(ctx, visWins, (u) => xScale(u.pos), (u) => yScale(mMeta.winVal(u)), pal.mean, 2.7, null, pal.surface, true);

      if (state.selectedVariant && state.selectedVariant.chrom === chrom && state.selectedVariant.pos >= xStart && state.selectedVariant.pos <= xEnd) {
        const sx = xScale(state.selectedVariant.pos);
        ctx.save();
        ctx.strokeStyle = "rgba(0, 122, 255, 0.32)";
        ctx.lineWidth = 1.2;
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        ctx.moveTo(sx, band.top);
        ctx.lineTo(sx, band.top + subH);
        ctx.stroke();
        ctx.restore();
      }

      // 顶层绘制 MODERATE -> HIGH -> Selected 苹果风格发光焦点圆点
      specialPoints.sort((a, b) => (Number(a.isSel) - Number(b.isSel)) || (Number(a.v.impact === "HIGH") - Number(b.v.impact === "HIGH")));
      for (const sp of specialPoints) {
        drawVariantDot(ctx, sp.vx, sp.vy, sp.v, mMeta.dotColor, pal, sp.isSel, impactOpts, false);
      }

      if (tracks.length > 1) {
        ctx.font = `600 11px ${FONT_SANS}`;
        const badgeText = mMeta.label;
        const badgeW = Math.ceil(ctx.measureText(badgeText).width) + 22;
        ctx.fillStyle = pal.isDark ? "rgba(28, 28, 30, 0.88)" : "rgba(255, 255, 255, 0.90)";
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(pad.l + 8, band.top + 6, badgeW, 20, 6);
        else ctx.rect(pad.l + 8, band.top + 6, badgeW, 20);
        ctx.fill();
        ctx.strokeStyle = pal.border;
        ctx.lineWidth = 0.8;
        ctx.stroke();
        ctx.fillStyle = mMeta.key === "delta" ? pal.mean : mMeta.dotColor;
        ctx.beginPath();
        ctx.arc(pad.l + 17, band.top + 16, 3.2, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = pal.ink;
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        ctx.fillText(badgeText, pad.l + 24, band.top + 16);
      }
      ctx.restore();

      drawMinimalBottomAxis(ctx, subPad, plotW, subH, pal);
    }

    const bottomY = pad.t + totalPlotH;
    ctx.fillStyle = pal.muted;
    ctx.font = `500 11.5px ${FONT_SANS}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    for (let i = 0; i <= 6; i++) {
      const pos = xStart + (span * i) / 6;
      const px = pad.l + (plotW * i) / 6;
      ctx.strokeStyle = pal.borderStrong;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(px, bottomY);
      ctx.lineTo(px, bottomY + 4);
      ctx.stroke();
      const label = span >= 1_000_000 ? `${(pos / 1e6).toFixed(2)} Mb` : `${Math.round(pos / 1000)} kb`;
      ctx.fillText(label, px, bottomY + 7);
    }

    if (state.brush && state.brush.active) {
      const bx0 = Math.max(pad.l, Math.min(state.brush.startX, state.brush.curX));
      const bx1 = Math.min(pad.l + plotW, Math.max(state.brush.startX, state.brush.curX));
      ctx.fillStyle = pal.brushFill;
      ctx.fillRect(bx0, pad.t, bx1 - bx0, totalPlotH);
      ctx.strokeStyle = pal.signal;
      ctx.lineWidth = 1.2;
      ctx.strokeRect(bx0, pad.t, bx1 - bx0, totalPlotH);
    }

    return { padL: pad.l, padR: pad.r, plotW, padT: pad.t, bottomY, xStart, xEnd, chromLen, hits, w };
  }

  function drawChrExplorer(canvas, legendEl, dataset, analysis, state) {
    if (!canvas) return;
    const tracks = getActiveTracks(dataset, state);
    if (canvas.parentElement) {
      canvas.parentElement.classList.toggle("is-tracks-2", tracks.length === 2);
      canvas.parentElement.classList.toggle("is-tracks-3", tracks.length === 3);
    }
    const minH = tracks.length === 3 ? 290 : (tracks.length === 2 ? 250 : 225);
    const parentH = canvas.parentElement ? canvas.parentElement.clientHeight : 320;
    const targetH = Math.min(560, Math.max(minH, parentH || minH));
    const dpr = Math.max(window.devicePixelRatio || 1, 2);
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(320, Math.round(rect.width || (canvas.parentElement && canvas.parentElement.clientWidth) || 900));
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(targetH * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    canvas._hitState = renderChrToCtx(ctx, w, targetH, dataset, analysis, state);

    if (legendEl) {
      const pal = themeColors();
      const hasCI = tracks.some((t) => t.showCI);
      const titleSuffix = tracks.length === 1 ? tracks[0].label : "Window mean";
      const items = [
        `<span class="legend-item"><span class="legend-swatch" style="background:${pal.mean}"></span>${tracks.length === 1 ? `Mean ${titleSuffix}` : titleSuffix}</span>`,
      ];
      if (hasCI) {
        items.push(`<span class="legend-item"><span class="legend-swatch-fill" style="background:${pal.peakFill};border:1px solid ${pal.mean}"></span>Peak (&gt;p95)</span>`);
        items.push(`<span class="legend-item"><span class="legend-swatch-dash" style="border-color:${pal.p95}"></span>p95</span>`);
        items.push(`<span class="legend-item"><span class="legend-swatch" style="background:${pal.p99}"></span>p99</span>`);
      }
      if (tracks.length > 1) {
        for (const t of tracks) {
          const shortLbl = t.key === "bulk1" ? "Bulk 1" : (t.key === "bulk2" ? "Bulk 2" : "ΔSNP-index");
          items.push(`<span class="legend-item"><span class="legend-dot" style="background:${t.dotColor}"></span>${shortLbl}</span>`);
        }
      } else {
        items.push(`<span class="legend-item"><span class="legend-dot" style="background:${tracks[0].dotColor};opacity:0.65"></span>Variant</span>`);
      }
      if (dataset.hasImpact) {
        const showHigh = state.showHigh !== false;
        const showMod = state.showModerate !== false;
        items.push(`<button type="button" class="legend-toggle${showHigh ? "" : " is-off"}" data-legend-toggle="high" aria-pressed="${showHigh ? "true" : "false"}" title="点击切换 HIGH 影响突变显示"><span class="legend-marker-dot" style="background:${pal.high}"></span>HIGH</button>`);
        items.push(`<button type="button" class="legend-toggle${showMod ? "" : " is-off"}" data-legend-toggle="moderate" aria-pressed="${showMod ? "true" : "false"}" title="点击切换 MODERATE 影响突变显示"><span class="legend-marker-dot" style="background:${pal.moderate}"></span>MOD</button>`);
      }
      legendEl.innerHTML = items.join("");
    }
  }

  function svgEsc(s) {
    return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function buildOverviewSvg(dataset, analysis, state) {
    const pal = LIGHT_PALETTE;
    const metricMeta = getMetricMeta(dataset, getOverviewMetricKey(dataset, state));
    const w = 1200;
    const padBase = { l: 68, r: 24, t: 38 };
    const plotW = w - padBase.l - padBase.r;
    const plotH = 260;
    const { regions } = computeManhattanLayout(dataset, analysis, plotW);
    const peakChromSet = new Set((analysis && analysis.intervals ? analysis.intervals : []).map((iv) => iv.chrom));
    const xLabelPlan = planOverviewXLabels(
      regions, padBase.l, plotW, state && state.selectedChrom, peakChromSet,
      (t) => String(t).length * 6.8
    );
    const pad = { ...padBase, b: xLabelPlan.rotated ? xLabelPlan.padBottom + 10 : 48 };
    const h = pad.t + plotH + pad.b;
    const yScale = (v) => pad.t + ((metricMeta.yMax - v) / (metricMeta.yMax - metricMeta.yMin)) * plotH;
    const parts = [
      `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="background:#ffffff;font-family:-apple-system,'SF Pro Display','Segoe UI',sans-serif">`,
      `<defs><clipPath id="ov-plot-clip"><rect x="${pad.l}" y="${pad.t}" width="${plotW}" height="${plotH}"/></clipPath></defs>`,
      `<text x="${pad.l}" y="22" text-anchor="start" font-size="15" font-weight="700" fill="#1d1d1f">Genome-wide ${svgEsc(metricMeta.label)} · ${svgEsc(dataset.name)}</text>`,
    ];

    for (const reg of regions) {
      if (reg.idx % 2 === 1) {
        parts.push(`<rect x="${(pad.l + reg.x0).toFixed(1)}" y="${pad.t}" width="${(reg.x1 - reg.x0).toFixed(1)}" height="${plotH}" fill="#f9f9fb"/>`);
      }
    }
    for (const tk of metricMeta.ticks) {
      const y = yScale(tk).toFixed(1);
      const isBase = Math.abs(tk - metricMeta.baseline) < 1e-6;
      const dash = isBase ? ' stroke-dasharray="4 4" stroke="rgba(60,60,67,0.28)"' : ' stroke="rgba(60,60,67,0.08)"';
      parts.push(`<line x1="${pad.l}" y1="${y}" x2="${pad.l + plotW}" y2="${y}"${dash} stroke-width="1"/>`);
      parts.push(`<text x="${pad.l - 10}" y="${y}" text-anchor="end" dominant-baseline="middle" font-size="11.5" fill="#6e6e73">${tk.toFixed(metricMeta.twoSided ? 1 : 2)}</text>`);
    }

    const showHigh = !state || state.showHigh !== false;
    parts.push('<g clip-path="url(#ov-plot-clip)">');
    for (const reg of regions) {
      const xBase = pad.l + reg.x0;
      const bw = reg.x1 - reg.x0;
      if (reg.isOther) {
        const vars = reg.otherVars || [];
        const stride = vars.length > 1000 ? Math.ceil(vars.length / 1000) : 1;
        for (let i = 0; i < vars.length; i += stride) {
          const v = vars[i];
          const vx = (xBase + ((i + 0.5) / vars.length) * bw).toFixed(1);
          const vy = yScale(metricMeta.varVal(v)).toFixed(1);
          parts.push(`<circle cx="${vx}" cy="${vy}" r="1.8" fill="${pal.dotPrimary}" opacity="0.40"/>`);
        }
      } else {
        const xMap = (bp) => xBase + (Math.min(Math.max(bp, 0), reg.spanBp) / reg.spanBp) * bw;
        const vars = analysis.byChr.get(reg.chrom) || [];
        const stride = vars.length > 2000 ? Math.ceil(vars.length / 2000) : 1;
        const highDots = [];
        for (let i = 0; i < vars.length; i++) {
          const v = vars[i];
          const isHighActive = v.impact === "HIGH" && showHigh;
          if (!isHighActive && i % stride !== 0) continue;
          const vx = xMap(v.pos).toFixed(1);
          const vy = yScale(metricMeta.varVal(v)).toFixed(1);
          if (isHighActive) {
            highDots.push(`<circle cx="${vx}" cy="${vy}" r="4.2" fill="${pal.high}" stroke="#ffffff" stroke-width="1.5"/>`);
          } else {
            parts.push(`<circle cx="${vx}" cy="${vy}" r="1.8" fill="${pal.dotPrimary}" opacity="0.40"/>`);
          }
        }
        const wins = analysis.windowsByChr.get(reg.chrom) || [];
        if (wins.length) {
          if (metricMeta.showCI) {
            if (metricMeta.twoSided) {
              parts.push(`<path d="${smoothSvgPath(wins.map((u) => [xMap(u.pos), yScale(Math.abs(u.meanP99))]))}" fill="none" stroke="${pal.p99}" stroke-width="1.25" opacity="0.82"/>`);
              parts.push(`<path d="${smoothSvgPath(wins.map((u) => [xMap(u.pos), yScale(-Math.abs(u.meanP99))]))}" fill="none" stroke="${pal.p99}" stroke-width="1.25" opacity="0.82"/>`);
              parts.push(`<path d="${smoothSvgPath(wins.map((u) => [xMap(u.pos), yScale(Math.abs(u.meanP95))]))}" fill="none" stroke="${pal.p95}" stroke-width="1.15" stroke-dasharray="4 3" opacity="0.82"/>`);
              parts.push(`<path d="${smoothSvgPath(wins.map((u) => [xMap(u.pos), yScale(-Math.abs(u.meanP95))]))}" fill="none" stroke="${pal.p95}" stroke-width="1.15" stroke-dasharray="4 3" opacity="0.82"/>`);
            } else {
              parts.push(`<path d="${smoothSvgPath(wins.map((u) => [xMap(u.pos), yScale(u.meanP99)]))}" fill="none" stroke="${pal.p99}" stroke-width="1.25" opacity="0.82"/>`);
              parts.push(`<path d="${smoothSvgPath(wins.map((u) => [xMap(u.pos), yScale(u.meanP95)]))}" fill="none" stroke="${pal.p95}" stroke-width="1.15" stroke-dasharray="4 3" opacity="0.82"/>`);
            }
          }
          parts.push(`<path d="${smoothSvgPath(wins.map((u) => [xMap(u.pos), yScale(metricMeta.winVal(u))]))}" fill="none" stroke="#ffffff" stroke-width="4.0" stroke-linecap="round"/>`);
          parts.push(`<path d="${smoothSvgPath(wins.map((u) => [xMap(u.pos), yScale(metricMeta.winVal(u))]))}" fill="none" stroke="${pal.mean}" stroke-width="2.3" stroke-linecap="round"/>`);
        }
        parts.push(...highDots);
      }
    }
    parts.push("</g>");
    parts.push(`<line x1="${pad.l}" y1="${pad.t + plotH}" x2="${pad.l + plotW}" y2="${pad.t + plotH}" stroke="rgba(60,60,67,0.22)" stroke-width="1"/>`);
    if (!xLabelPlan.rotated) {
      for (const it of xLabelPlan.items) {
        const anchor = it.align === "right" ? "end" : (it.align === "left" ? "start" : "middle");
        const tx = (it.drawX !== undefined ? it.drawX : it.cx).toFixed(1);
        parts.push(`<text x="${tx}" y="${pad.t + plotH + 18}" text-anchor="${anchor}" font-size="11.5" font-weight="${it.isSelected ? "600" : "500"}" fill="${it.isSelected ? pal.mean : "#6e6e73"}">${svgEsc(it.label)}</text>`);
      }
    } else {
      for (const it of xLabelPlan.items) {
        const xStr = it.cx.toFixed(1);
        const yTick = pad.t + plotH;
        const yTxt = yTick + 7;
        parts.push(`<text x="${xStr}" y="${yTxt}" text-anchor="end" dominant-baseline="hanging" transform="rotate(-40 ${xStr} ${yTxt})" font-size="10.5" fill="${it.isSelected ? pal.mean : "#6e6e73"}">${svgEsc(it.label)}</text>`);
      }
    }
    parts.push("</svg>");
    return parts.join("\n");
  }

  function buildChrSvg(dataset, analysis, state) {
    const pal = LIGHT_PALETTE;
    const tracks = getActiveTracks(dataset, state);
    const chrom = state.selectedChrom;
    const chromLen = dataset.chromLengths[chrom] || 1;
    const xStart = state.zoomRange ? state.zoomRange[0] : 0;
    const xEnd = state.zoomRange ? state.zoomRange[1] : chromLen;
    const span = Math.max(1, xEnd - xStart);
    const w = 1000;
    const h = tracks.length === 3 ? 520 : (tracks.length === 2 ? 440 : 370);
    const pad = { l: 68, r: 24, t: 38, b: 44 };
    const plotW = w - pad.l - pad.r;
    const totalPlotH = h - pad.t - pad.b;
    const gap = tracks.length > 1 ? 16 : 0;
    const bands = computeTrackBands(tracks, pad.t, totalPlotH, gap);
    const xMap = (pos) => pad.l + ((pos - xStart) / span) * plotW;

    const chromVars = (analysis.byChr.get(chrom) || []).filter((v) => v.pos >= xStart && v.pos <= xEnd);
    const chromWins = (analysis.windowsByChr.get(chrom) || []).filter((u) => u.pos >= xStart - span * 0.2 && u.pos <= xEnd + span * 0.2);
    const titleLabel = tracks.map((t) => t.label).join(" + ");
    const chrDisp = /^chr/i.test(String(chrom || "")) ? chrom : `Chr ${chrom}`;

    const clipDefs = bands.map((b, idx) =>
      `<clipPath id="chr-band-clip-${idx}"><rect x="${pad.l}" y="${b.top.toFixed(1)}" width="${plotW}" height="${b.height.toFixed(1)}"/></clipPath>`
    ).join("");
    const parts = [
      `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="background:#ffffff;font-family:-apple-system,'SF Pro Display','Segoe UI',sans-serif">`,
      `<defs>${clipDefs}</defs>`,
      `<text x="${pad.l}" y="22" text-anchor="start" font-size="15" font-weight="700" fill="#1d1d1f">${svgEsc(chrDisp)} · ${svgEsc(titleLabel)} (${Math.round(xStart).toLocaleString("en-US")}–${Math.round(xEnd).toLocaleString("en-US")} bp)</text>`,
    ];
    const showHigh = !state || state.showHigh !== false;
    const showMod = !state || state.showModerate !== false;
    const stride = chromVars.length > 5000 ? Math.ceil(chromVars.length / 5000) : 1;
    for (let bIdx = 0; bIdx < bands.length; bIdx++) {
      const band = bands[bIdx];
      const mMeta = band.meta;
      const yMap = (val) => band.top + ((mMeta.yMax - val) / (mMeta.yMax - mMeta.yMin)) * band.height;
      const ticks = band.height < 110 ? (mMeta.twoSided ? [-1.0, 0.0, 1.0] : [0.0, 0.5, 1.0]) : mMeta.ticks;
      for (const tk of ticks) {
        const yv = yMap(tk).toFixed(1);
        const isBase = Math.abs(tk - mMeta.baseline) < 1e-6;
        const dash = isBase ? ' stroke-dasharray="4 4" stroke="rgba(60,60,67,0.28)"' : ' stroke="rgba(60,60,67,0.08)"';
        parts.push(`<line x1="${pad.l}" y1="${yv}" x2="${pad.l + plotW}" y2="${yv}"${dash} stroke-width="1"/>`);
        parts.push(`<text x="${pad.l - 10}" y="${yv}" text-anchor="end" dominant-baseline="middle" font-size="11.5" fill="#6e6e73">${tk.toFixed(mMeta.twoSided ? 1 : 2)}</text>`);
      }
      parts.push(`<g clip-path="url(#chr-band-clip-${bIdx})">`);
      const topMarkers = [];
      for (let i = 0; i < chromVars.length; i++) {
        const v = chromVars[i];
        const isHighActive = v.impact === "HIGH" && showHigh;
        const isModActive = v.impact === "MODERATE" && showMod;
        if (!isHighActive && !isModActive && i % stride !== 0) continue;
        const vx = xMap(v.pos).toFixed(1);
        const vy = yMap(mMeta.varVal(v)).toFixed(1);
        if (isHighActive) {
          topMarkers.push(`<circle cx="${vx}" cy="${vy}" r="4.6" fill="${pal.high}" stroke="#ffffff" stroke-width="1.6"/>`);
        } else if (isModActive) {
          topMarkers.push(`<circle cx="${vx}" cy="${vy}" r="3.6" fill="${pal.moderate}" stroke="#ffffff" stroke-width="1.4"/>`);
        } else {
          parts.push(`<circle cx="${vx}" cy="${vy}" r="2.1" fill="${pal.dotPrimary}" opacity="0.40"/>`);
        }
      }
      if (chromWins.length) {
        if (mMeta.showCI) {
          if (mMeta.twoSided) {
            parts.push(`<path d="${smoothSvgPath(chromWins.map((u) => [xMap(u.pos), yMap(Math.abs(u.meanP99))]))}" fill="none" stroke="${pal.p99}" stroke-width="1.35" opacity="0.82"/>`);
            parts.push(`<path d="${smoothSvgPath(chromWins.map((u) => [xMap(u.pos), yMap(-Math.abs(u.meanP99))]))}" fill="none" stroke="${pal.p99}" stroke-width="1.35" opacity="0.82"/>`);
            parts.push(`<path d="${smoothSvgPath(chromWins.map((u) => [xMap(u.pos), yMap(Math.abs(u.meanP95))]))}" fill="none" stroke="${pal.p95}" stroke-width="1.25" stroke-dasharray="5 4" opacity="0.82"/>`);
            parts.push(`<path d="${smoothSvgPath(chromWins.map((u) => [xMap(u.pos), yMap(-Math.abs(u.meanP95))]))}" fill="none" stroke="${pal.p95}" stroke-width="1.25" stroke-dasharray="5 4" opacity="0.82"/>`);
          } else {
            parts.push(`<path d="${smoothSvgPath(chromWins.map((u) => [xMap(u.pos), yMap(u.meanP99)]))}" fill="none" stroke="${pal.p99}" stroke-width="1.35" opacity="0.82"/>`);
            parts.push(`<path d="${smoothSvgPath(chromWins.map((u) => [xMap(u.pos), yMap(u.meanP95)]))}" fill="none" stroke="${pal.p95}" stroke-width="1.25" stroke-dasharray="5 4" opacity="0.82"/>`);
          }
        }
        parts.push(`<path d="${smoothSvgPath(chromWins.map((u) => [xMap(u.pos), yMap(mMeta.winVal(u))]))}" fill="none" stroke="#ffffff" stroke-width="4.4" stroke-linecap="round"/>`);
        parts.push(`<path d="${smoothSvgPath(chromWins.map((u) => [xMap(u.pos), yMap(mMeta.winVal(u))]))}" fill="none" stroke="${pal.mean}" stroke-width="2.6" stroke-linecap="round"/>`);
      }
      parts.push(...topMarkers);
      parts.push("</g>");
      if (tracks.length > 1) {
        parts.push(`<text x="${pad.l + 8}" y="${band.top + 14}" font-size="11.5" font-weight="600" fill="#1d1d1f">${svgEsc(mMeta.label)}</text>`);
      }
      parts.push(`<line x1="${pad.l}" y1="${(band.top + band.height).toFixed(1)}" x2="${pad.l + plotW}" y2="${(band.top + band.height).toFixed(1)}" stroke="rgba(60,60,67,0.22)" stroke-width="1"/>`);
    }
    parts.push("</svg>");
    return parts.join("\n");
  }

  root.SNPindexViewer = root.SNPindexViewer || {};
  root.SNPindexViewer.GenomeView = {
    PALETTE,
    getMetricMeta,
    getActiveTracks,
    shortenContigLabel,
    planOverviewXLabels,
    drawOverview,
    drawChrExplorer,
    buildOverviewSvg,
    buildChrSvg,
    renderOverviewToCtx,
    renderChrToCtx,
  };
})(typeof window !== "undefined" ? window : globalThis);
