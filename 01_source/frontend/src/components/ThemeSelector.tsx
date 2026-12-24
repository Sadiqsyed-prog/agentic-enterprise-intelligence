import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Palette } from "lucide-react";
import { THEME_OPTIONS, useTheme } from "../lib/theme";

interface ThemeSelectorProps {
  compact?: boolean;
}

export function ThemeSelector({ compact = false }: ThemeSelectorProps) {
  const { theme, setTheme, activeOption } = useTheme();
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", handleOutside);
    window.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      window.removeEventListener("keydown", handleEsc);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label="Choose color theme"
        className="neu-btn-ghost inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-medium text-ink"
      >
        <span className="inline-flex items-center -space-x-1">
          <span
            className="w-2.5 h-2.5 rounded-full ring-1 ring-white/70"
            style={{ backgroundColor: activeOption.preview.canvas }}
          />
          <span
            className="w-2.5 h-2.5 rounded-full ring-1 ring-white/70"
            style={{ backgroundColor: activeOption.preview.accent }}
          />
          <span
            className="w-2.5 h-2.5 rounded-full ring-1 ring-white/70"
            style={{ backgroundColor: activeOption.preview.secondary }}
          />
        </span>
        {!compact && <span className="hidden sm:inline">{activeOption.name}</span>}
        {compact && (
          <span className="inline-flex items-center gap-1">
            <Palette className="w-3.5 h-3.5 text-brand" />
            Theme: {activeOption.name}
          </span>
        )}
        <ChevronDown
          className={`w-3.5 h-3.5 text-ink-faint transition-transform duration-150 ${
            open ? "rotate-180" : ""
          }`}
        />
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Visual color theme selector"
          className="glass-popover absolute right-0 mt-2.5 w-[336px] sm:w-[368px] z-50 rounded-2xl p-3.5 space-y-2.5 origin-top-right"
        >
          <div className="flex items-center justify-between px-1 pb-2 border-b border-edge">
            <div>
              <div className="font-display text-xs font-bold text-ink">
                Glass &amp; Neumorphic Themes
              </div>
              <div className="text-[11px] text-ink-muted">
                Click any sculpted preview to switch colors live
              </div>
            </div>
            <Palette className="w-4 h-4 text-brand shrink-0" />
          </div>

          <div className="space-y-2 max-h-[65vh] overflow-y-auto p-0.5">
            {THEME_OPTIONS.map((opt) => {
              const selected = theme === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => {
                    setTheme(opt.id);
                  }}
                  aria-pressed={selected}
                  className={`w-full p-2.5 rounded-xl text-left flex items-center gap-3 transition-all duration-150 ${
                    selected
                      ? "neu-inset text-ink"
                      : "neu-btn-ghost opacity-90 hover:opacity-100"
                  }`}
                >
                  {/* Visual Tactile 3D Extruded Thumbnail Preview */}
                  <div
                    className="w-16 h-11 rounded-lg overflow-hidden flex shrink-0 p-1 gap-1"
                    style={{
                      backgroundColor: opt.preview.canvas,
                      boxShadow: `inset 2px 2px 4px ${opt.preview.shadow}, inset -2px -2px 4px ${opt.preview.highlight}`,
                    }}
                  >
                    <div
                      className="w-3.5 h-full rounded-[4px] flex flex-col gap-1 p-0.5"
                      style={{
                        backgroundColor: opt.preview.surface,
                        boxShadow: `1.5px 1.5px 3px ${opt.preview.shadow}, -1.5px -1.5px 3px ${opt.preview.highlight}`,
                      }}
                    >
                      <span
                        className="w-2 h-1.5 rounded-[2px]"
                        style={{ backgroundColor: opt.preview.accent }}
                      />
                      <span
                        className="w-2 h-0.5 rounded-full opacity-35"
                        style={{ backgroundColor: opt.preview.text }}
                      />
                    </div>
                    <div className="flex-1 flex flex-col justify-between">
                      <div className="flex gap-1">
                        <div
                          className="flex-1 h-4 rounded-[4px]"
                          style={{
                            backgroundColor: opt.preview.surface,
                            boxShadow: `1.5px 1.5px 3px ${opt.preview.shadow}, -1.5px -1.5px 3px ${opt.preview.highlight}`,
                          }}
                        />
                        <div
                          className="w-3.5 h-4 rounded-[4px]"
                          style={{ backgroundColor: opt.preview.accent }}
                        />
                      </div>
                      <div
                        className="h-3 rounded-[4px] flex items-center px-1 gap-1"
                        style={{
                          backgroundColor: opt.preview.inset,
                          boxShadow: `inset 1px 1px 2px ${opt.preview.shadow}, inset -1px -1px 2px ${opt.preview.highlight}`,
                        }}
                      >
                        <span
                          className="w-1.5 h-1.5 rounded-full"
                          style={{ backgroundColor: opt.preview.secondary }}
                        />
                        <span
                          className="h-1 flex-1 rounded-full opacity-35"
                          style={{ backgroundColor: opt.preview.text }}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Theme Name, Recommended Tag & Plain Description */}
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <span className="text-xs font-bold text-ink truncate">{opt.name}</span>
                      {opt.recommended && (
                        <span className="text-[9.5px] font-mono font-semibold px-1.5 py-0.5 rounded-md bg-brand-soft text-brand shrink-0">
                          Best Fit
                        </span>
                      )}
                      {opt.isDark && (
                        <span className="text-[9.5px] font-mono px-1.5 py-0.5 rounded-md bg-recessed text-ink-muted shrink-0">
                          Dark
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-ink-muted leading-snug mt-0.5 line-clamp-2">
                      {opt.tagline}
                    </div>
                  </div>

                  {selected && (
                    <span className="w-5 h-5 rounded-full bg-brand text-on-brand flex items-center justify-center shrink-0">
                      <Check className="w-3 h-3" />
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
