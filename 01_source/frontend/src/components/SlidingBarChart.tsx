import { useId, useMemo, useState } from "react";
import { TrendingDown, TrendingUp, X } from "lucide-react";
import type { BarDrilldownItem } from "../types/api";

export interface SlidingBarDatum {
  key: string;
  label: string;
  value: number;
  rawRow?: Record<string, unknown>;
}

interface SlidingBarChartProps {
  data: SlidingBarDatum[];
  barColor?: string;
  metricLabel?: string;
  valueFormat?: "usd" | "pct" | "number";
  drilldowns?: Record<string, BarDrilldownItem>;
  drilldownPrefix?: "category" | "region" | "sku" | "priority";
  yDomainMax?: number;
}

function formatMetric(val: number, unit: string): string {
  if (unit === "usd") {
    if (Math.abs(val) >= 1_000_000) return `$${(val / 1_000_000).toFixed(2).replace(/\.?0+$/, "")}M`;
    if (Math.abs(val) >= 1000) return `$${(val / 1000).toFixed(1).replace(/\.0$/, "")}k`;
    return `$${val.toLocaleString()}`;
  }
  if (unit === "pct") return `${val.toFixed(1).replace(/\.0$/, "")}%`;
  return Number.isInteger(val) ? String(val) : val.toFixed(2);
}

function formatAxisTick(val: number, unit: string): string {
  if (val === 0) return unit === "usd" ? "$0" : "0";
  if (unit === "usd") {
    if (Math.abs(val) >= 1_000_000) return `$${(val / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
    return Math.abs(val) >= 1000 ? `$${Math.round(val / 1000)}k` : `$${Math.round(val)}`;
  }
  if (unit === "pct") return `${Math.round(val)}%`;
  return Number.isInteger(val) ? String(val) : val.toFixed(1);
}

function formatShortPeriod(raw: string): string {
  const m = raw.match(/^(\d{4})-(Q\d)$/);
  if (m) return `'${m[1].slice(2)} ${m[2]}`;
  return raw;
}

function resolveDrilldown(
  item: SlidingBarDatum,
  allItems: SlidingBarDatum[],
  metricLabel: string,
  valueFormat: string,
  drilldowns?: Record<string, BarDrilldownItem>,
  prefix?: string
): BarDrilldownItem {
  if (drilldowns) {
    if (prefix && drilldowns[`${prefix}:${item.key}`]) {
      return drilldowns[`${prefix}:${item.key}`];
    }
    const candidates = [
      `category:${item.key}`,
      `region:${item.key}`,
      `sku:${item.key}`,
      `priority:${item.key}`,
    ];
    for (const c of candidates) {
      if (drilldowns[c]) return drilldowns[c];
    }
  }

  const total = allItems.reduce((acc, r) => acc + Math.max(0, r.value), 0);
  const avg = allItems.length > 0 ? total / allItems.length : item.value;
  const maxVal = Math.max(...allItems.map((r) => r.value), 1);
  const sharePct = total > 0 ? (item.value / total) * 100 : 0;

  return {
    subtitle: `${metricLabel} Comparison`,
    metric_label: metricLabel,
    unit: valueFormat,
    series: [
      { label: "Selected", value: item.value },
      { label: "Avg", value: Number(avg.toFixed(2)) },
      { label: "Peak", value: maxVal },
    ],
    footer: `${sharePct.toFixed(1)}% share across ${allItems.length} item(s)`,
  };
}

interface StockMiniLineProps {
  series: { label: string; value: number }[];
  unit: string;
}

function StockMiniLine({ series, unit }: StockMiniLineProps) {
  const gradId = useId();
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  const W = 216;
  const H = 64;
  const padX = 7;
  const padY = 8;

  const { pts, areaPath, activeIdx, deltaPct, isOverallUp } = useMemo(() => {
    if (series.length === 0) {
      return { pts: [], areaPath: "", activeIdx: 0, deltaPct: 0, isOverallUp: true };
    }
    const vals = series.map((s) => s.value);
    const minV = Math.min(...vals);
    const maxV = Math.max(...vals);
    const span = Math.max(maxV - minV, Math.max(maxV * 0.15, 1));
    const plotMin = Math.max(0, minV - span * 0.12);
    const plotMax = maxV + span * 0.1;
    const range = Math.max(plotMax - plotMin, 1);

    const computed = series.map((s, idx) => {
      const x =
        series.length === 1
          ? W / 2
          : padX + (idx / (series.length - 1)) * (W - padX * 2);
      const y = H - padY - ((s.value - plotMin) / range) * (H - padY * 2);
      const prevVal = idx > 0 ? series[idx - 1].value : s.value;
      const stepDelta = prevVal > 0 ? ((s.value - prevVal) / prevVal) * 100 : 0;
      return {
        ...s,
        x,
        y,
        upFromPrev: idx === 0 ? true : s.value >= prevVal,
        stepDelta,
      };
    });

    const linePoly = computed.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const firstX = computed[0].x.toFixed(1);
    const lastX = computed[computed.length - 1].x.toFixed(1);
    const baseLineY = (H - 2).toFixed(1);
    const area =
      computed.length >= 2
        ? `M ${firstX},${baseLineY} L ${linePoly.replace(/ /g, " L ")} L ${lastX},${baseLineY} Z`
        : "";

    const firstVal = series[0].value;
    const lastVal = series[series.length - 1].value;
    const overall = firstVal > 0 ? ((lastVal - firstVal) / firstVal) * 100 : 0;

    return {
      pts: computed,
      areaPath: area,
      activeIdx: hoverIdx !== null && hoverIdx < computed.length ? hoverIdx : computed.length - 1,
      deltaPct: overall,
      isOverallUp: lastVal >= firstVal,
    };
  }, [series, hoverIdx]);

  if (pts.length === 0) return null;

  const activePt = pts[activeIdx];
  const showDelta = hoverIdx !== null && hoverIdx > 0 ? activePt.stepDelta : deltaPct;
  const showUp = hoverIdx !== null && hoverIdx > 0 ? activePt.upFromPrev : isOverallUp;
  const xTicks =
    pts.length <= 3
      ? pts.map((p) => formatShortPeriod(p.label))
      : [
          formatShortPeriod(pts[0].label),
          formatShortPeriod(pts[Math.floor((pts.length - 1) / 2)].label),
          formatShortPeriod(pts[pts.length - 1].label),
        ];

  return (
    <div className="flex-1 min-h-0 flex flex-col justify-between pt-1">
      {/* Live Point / Overall Trend Pill */}
      <div className="flex items-center justify-between gap-1.5 text-[10.5px] leading-none pb-1">
        <div className="font-mono font-semibold text-ink truncate tabular-nums">
          <span className="text-ink-faint font-normal mr-1">
            {formatShortPeriod(activePt.label)}
          </span>
          {formatMetric(activePt.value, unit)}
        </div>
        {pts.length > 1 && (
          <span
            className={`inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded border font-mono text-[9.5px] font-semibold shrink-0 tabular-nums ${
              showUp ? "status-ok" : "status-err"
            }`}
          >
            {showUp ? (
              <TrendingUp className="w-2.5 h-2.5" />
            ) : (
              <TrendingDown className="w-2.5 h-2.5" />
            )}
            {showDelta >= 0 ? "+" : ""}
            {showDelta.toFixed(0)}%
          </span>
        )}
      </div>

      {/* Interactive Crash & Grow Stock SVG */}
      <div
        className="flex-1 min-h-0 w-full relative"
        onMouseLeave={() => setHoverIdx(null)}
      >
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-full overflow-visible">
          <defs>
            <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="0%"
                stopColor={isOverallUp ? "#16A34A" : "#EF4444"}
                stopOpacity="0.18"
              />
              <stop
                offset="100%"
                stopColor={isOverallUp ? "#16A34A" : "#EF4444"}
                stopOpacity="0.01"
              />
            </linearGradient>
          </defs>

          {/* Subtle reference guide lines */}
          <line
            x1={padX}
            y1={H / 2}
            x2={W - padX}
            y2={H / 2}
            stroke="var(--border-stone)"
            strokeDasharray="3 3"
          />

          {areaPath && <path d={areaPath} fill={`url(#${gradId})`} />}

          {/* Segment-by-segment green (growth) / red (crash) line */}
          {pts.slice(1).map((pt, i) => {
            const prev = pts[i];
            const rising = pt.value >= prev.value;
            return (
              <line
                key={pt.label}
                x1={prev.x}
                y1={prev.y}
                x2={pt.x}
                y2={pt.y}
                stroke={rising ? "#16A34A" : "#EF4444"}
                strokeWidth="2.1"
                strokeLinecap="round"
              />
            );
          })}

          {/* Vertical scrubber hairline on active hover */}
          {hoverIdx !== null && (
            <line
              x1={activePt.x}
              y1={3}
              x2={activePt.x}
              y2={H - 2}
              stroke="var(--border-strong)"
              strokeWidth="1"
              strokeDasharray="2 2"
            />
          )}

          {/* Data vertices + wide invisible hover zones */}
          {pts.map((pt, idx) => {
            const isActive = idx === activeIdx;
            const dotColor = pt.upFromPrev ? "#16A34A" : "#EF4444";
            return (
              <g
                key={pt.label}
                onMouseEnter={() => setHoverIdx(idx)}
                className="cursor-crosshair"
              >
                <circle
                  cx={pt.x}
                  cy={pt.y}
                  r={isActive ? 3.5 : 2}
                  fill={isActive ? "var(--bg-surface)" : dotColor}
                  stroke={dotColor}
                  strokeWidth={isActive ? 2 : 1}
                />
                <circle cx={pt.x} cy={pt.y} r={8} fill="transparent" />
              </g>
            );
          })}
        </svg>
      </div>

      {/* Boundary X-axis dates without crowding */}
      <div className="flex items-center justify-between text-[9px] font-mono text-ink-faint border-t border-edge pt-1 leading-none">
        {xTicks.map((lbl, i) => (
          <span key={i}>{lbl}</span>
        ))}
      </div>
    </div>
  );
}

export function SlidingBarChart({
  data,
  barColor = "#0E5A52",
  metricLabel = "Value",
  valueFormat = "number",
  drilldowns,
  drilldownPrefix,
  yDomainMax,
}: SlidingBarChartProps) {
  const [hoveredKey, setHoveredKey] = useState<string | null>(null);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);

  const maxVal = useMemo(() => {
    if (yDomainMax !== undefined) return Math.max(yDomainMax, 1);
    const top = Math.max(...data.map((d) => d.value), 0);
    return top > 0 ? top : 1;
  }, [data, yDomainMax]);

  const yTicks = useMemo(
    () => [maxVal, Number((maxVal * 0.5).toFixed(2)), 0],
    [maxVal]
  );

  if (data.length === 0) return null;

  return (
    <div className="w-full h-full flex flex-col justify-between select-none">
      <div className="flex-1 min-h-0 flex items-stretch gap-2">
        {/* Y-Axis Scale aligned with plot band (top-8 .. bottom-7) */}
        <div className="w-12 shrink-0 pt-8 pb-7 flex flex-col justify-between text-right pr-1.5 text-[10.5px] font-mono text-ink-faint tabular-nums leading-none">
          {yTicks.map((t, i) => (
            <span key={i}>{formatAxisTick(t, valueFormat)}</span>
          ))}
        </div>

        {/* Plot Canvas + Horizontally Sliding Bars */}
        <div className="flex-1 min-w-0 overflow-x-auto overflow-y-hidden pb-1">
          <div className="relative h-full min-w-full w-fit">
            {/* Subtle Horizontal Gridlines strictly spanning the bar height band (top-8 .. bottom-7) */}
            <div className="absolute inset-x-0 top-8 bottom-7 pointer-events-none flex flex-col justify-between">
              <div className="border-t border-dashed border-edge" />
              <div className="border-t border-dashed border-edge" />
              <div className="border-t border-edge-strong" />
            </div>

            <div className="relative h-full flex items-stretch gap-2.5 px-1">
              {data.map((item) => {
                const isSelected = selectedKey === item.key;
                const isHovered = hoveredKey === item.key;
                const pct = Math.max(0, Math.min(100, (item.value / maxVal) * 100));
                const barHeightPct = item.value > 0 ? Math.max(pct, 6) : 0;
                const detail = isSelected
                  ? resolveDrilldown(item, data, metricLabel, valueFormat, drilldowns, drilldownPrefix)
                  : null;

                return (
                  <div
                    key={item.key}
                    className="flex items-stretch shrink-0 flex-1 min-w-[54px] transition-[min-width,transform] duration-300 ease-out"
                  >
                    {/* Individual Bar Column */}
                    <button
                      type="button"
                      onMouseEnter={() => setHoveredKey(item.key)}
                      onMouseLeave={() => setHoveredKey((prev) => (prev === item.key ? null : prev))}
                      onFocus={() => setHoveredKey(item.key)}
                      onBlur={() => setHoveredKey((prev) => (prev === item.key ? null : prev))}
                      onClick={() => setSelectedKey((prev) => (prev === item.key ? null : item.key))}
                      aria-pressed={isSelected}
                      aria-label={`${item.label}: ${formatMetric(item.value, valueFormat)}. Click to toggle detail chart.`}
                      className="flex-1 min-w-[50px] flex flex-col items-center justify-end focus:outline-none group"
                    >
                      <div className="relative w-full flex-1 mt-8 flex items-end justify-center">
                        {/* Floating Tooltip Pill directly above the bar */}
                        {(isHovered || isSelected) && (
                          <div
                            style={{ bottom: `calc(${barHeightPct}% + 6px)` }}
                            className="absolute z-20 pointer-events-none whitespace-nowrap px-2.5 py-1 rounded-xl glass-popover text-[11px] font-medium text-ink"
                          >
                            <span className="font-semibold">{formatMetric(item.value, valueFormat)}</span>
                            <span className="ml-1 text-[10px] text-ink-faint">
                              {isSelected ? "· open" : "· click"}
                            </span>
                          </div>
                        )}

                        {/* Bar Column Shape */}
                        <div
                          style={{
                            height: `${barHeightPct}%`,
                            backgroundColor: barColor,
                            opacity:
                              selectedKey && !isSelected
                                ? isHovered
                                  ? 0.88
                                  : 0.55
                                : 1,
                          }}
                          className={`w-11 sm:w-12 max-w-full rounded-t-md transition-[height,opacity,transform,box-shadow] duration-200 ease-out ${
                            isSelected
                              ? "ring-2 ring-brand ring-offset-2 ring-offset-[var(--bg-canvas)] shadow-sm"
                              : isHovered
                                ? "brightness-110 -translate-y-0.5 shadow-sm"
                                : ""
                          }`}
                        />
                      </div>

                      {/* X-Axis Label */}
                      <div
                        title={item.label}
                        className={`h-7 pt-1.5 w-full text-center text-[10.5px] leading-tight truncate px-0.5 ${
                          isSelected
                            ? "font-semibold text-ink"
                            : "font-medium text-ink-muted"
                        }`}
                      >
                        {item.label}
                      </div>
                    </button>

                    {/* Inline Sliding Stock-Style Line Graph Slot */}
                    <div
                      aria-hidden={!isSelected}
                      className={`overflow-hidden transition-[max-width,width,opacity,margin] duration-300 ease-out pt-8 pb-7 ${
                        isSelected
                          ? "w-[252px] max-w-[252px] opacity-100 ml-2.5 shrink-0"
                          : "w-0 max-w-0 opacity-0 ml-0 pointer-events-none shrink-0"
                      }`}
                    >
                      {detail && (
                        <div className="w-[252px] h-full rounded-2xl surface-card p-3 flex flex-col justify-between">
                          <div className="flex items-start justify-between gap-1.5">
                            <div className="min-w-0">
                              <div className="text-[11px] font-bold text-ink truncate leading-tight">
                                {item.label}
                              </div>
                              <div className="text-[9.5px] font-medium text-ink-muted truncate">
                                {detail.subtitle}
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedKey(null);
                              }}
                              aria-label={`Close ${item.label} breakdown`}
                              className="p-1 rounded-lg text-ink-faint hover:text-ink hover:bg-subtle transition-colors shrink-0"
                            >
                              <X className="w-3.5 h-3.5" />
                            </button>
                          </div>

                          <StockMiniLine series={detail.series} unit={detail.unit} />

                          <div
                            title={detail.footer}
                            className="pt-1 text-[9.5px] font-medium text-ink-muted truncate leading-tight"
                          >
                            {detail.footer}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
