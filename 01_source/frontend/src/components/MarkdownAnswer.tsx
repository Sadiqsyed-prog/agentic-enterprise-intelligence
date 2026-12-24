import { Fragment, ReactNode } from "react";
import { CheckCircle2, Sparkles, AlertTriangle, ShieldAlert } from "lucide-react";
import type { CitationItem } from "../types/api";

interface MarkdownAnswerProps {
  content: string;
  citations: CitationItem[];
  onSelectCitation: (cit: CitationItem) => void;
}

function renderCitationChip(
  citId: string,
  key: string | number,
  citations: CitationItem[],
  onSelectCitation: (cit: CitationItem) => void
): ReactNode {
  const matched = citations.find((c) => c.citation_id === citId);
  if (matched) {
    return (
      <button
        key={key}
        type="button"
        onClick={() => onSelectCitation(matched)}
        title={`Inspect source ${citId}: ${matched.document_name || matched.table_names.join(", ")}`}
        className="inline-flex items-center mx-0.5 px-1.5 py-0.5 rounded bg-brand-soft hover:opacity-85 text-brand border border-brand-edge font-mono text-[11px] font-semibold transition-opacity duration-150 align-baseline"
      >
        [{citId}]
      </button>
    );
  }
  return (
    <span
      key={key}
      className="inline-flex items-center mx-0.5 px-1.5 py-0.5 rounded bg-recessed text-ink-muted font-mono text-[11px] font-semibold"
    >
      [{citId}]
    </span>
  );
}

function renderInlineTokens(
  text: string,
  citations: CitationItem[],
  onSelectCitation: (cit: CitationItem) => void
): ReactNode[] {
  const tokenRegex =
    /(\*\*\[(?:C\d+|SQL\d+)(?:\s*,\s*(?:C\d+|SQL\d+))*\]\*\*|\[(?:C\d+|SQL\d+)(?:\s*,\s*(?:C\d+|SQL\d+))*\]|\*\*[^*]+\*\*|`[^`]+`)/g;
  const parts = text.split(tokenRegex);

  return parts.map((part, idx) => {
    if (!part) return null;

    const citMatch = part.match(
      /^(?:\*\*)?\[((?:C\d+|SQL\d+)(?:\s*,\s*(?:C\d+|SQL\d+))*)\](?:\*\*)?$/
    );
    if (citMatch) {
      const ids = citMatch[1].split(/\s*,\s*/).filter(Boolean);
      return (
        <Fragment key={idx}>
          {ids.map((citId, cIdx) =>
            renderCitationChip(citId, `${idx}-${cIdx}`, citations, onSelectCitation)
          )}
        </Fragment>
      );
    }

    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-ink">
          {part.slice(2, -2)}
        </strong>
      );
    }

    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 mx-0.5 rounded bg-subtle text-ink border border-edge font-mono text-[12px]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }

    return <Fragment key={idx}>{part}</Fragment>;
  });
}

interface ParsedSection {
  heading: string;
  lines: string[];
}

function splitIntoSections(content: string): ParsedSection[] {
  const rawLines = content.split(/\r?\n/);
  const sections: ParsedSection[] = [];
  let current: ParsedSection = { heading: "", lines: [] };

  for (const line of rawLines) {
    const hMatch = line.match(/^#{1,4}\s+(.+)$/);
    if (hMatch) {
      if (current.heading || current.lines.some((l) => l.trim())) {
        sections.push(current);
      }
      current = { heading: hMatch[1].trim(), lines: [] };
    } else {
      current.lines.push(line);
    }
  }
  if (current.heading || current.lines.some((l) => l.trim())) {
    sections.push(current);
  }
  return sections;
}

function sectionStyle(heading: string) {
  const lower = heading.toLowerCase();
  if (lower.includes("refusal") || lower.includes("denied")) {
    return {
      wrapper: "status-err",
      titleColor: "text-[var(--err-ink)]",
      Icon: ShieldAlert,
      iconColor: "text-[var(--err-ink)]",
    };
  }
  if (lower.includes("evidence gap") || lower.includes("limitation")) {
    return {
      wrapper: "status-warn",
      titleColor: "text-[var(--warn-ink)]",
      Icon: AlertTriangle,
      iconColor: "text-[var(--warn-ink)]",
    };
  }
  if (lower.includes("inference") || lower.includes("analysis")) {
    return {
      wrapper: "bg-subtle border-edge",
      titleColor: "text-ink",
      Icon: Sparkles,
      iconColor: "text-brand",
    };
  }
  return {
    wrapper: "bg-surface border-edge",
    titleColor: "text-ink",
    Icon: CheckCircle2,
    iconColor: "text-[var(--chart-positive)]",
  };
}

export function MarkdownAnswer({ content, citations, onSelectCitation }: MarkdownAnswerProps) {
  const sections = splitIntoSections(content);

  return (
    <div className="space-y-3">
      {sections.map((sec, sIdx) => {
        const style = sectionStyle(sec.heading);
        const SectionIcon = style.Icon;
        const nonEmptyLines = sec.lines.filter((l) => l.trim().length > 0);

        return (
          <div key={sIdx} className={`rounded-xl border p-4 ${style.wrapper}`}>
            {sec.heading && (
              <div
                className={`flex items-center gap-2 text-xs font-semibold uppercase tracking-wider mb-2.5 ${style.titleColor}`}
              >
                <SectionIcon className={`w-3.5 h-3.5 ${style.iconColor}`} />
                <span>{sec.heading}</span>
              </div>
            )}

            <div className="space-y-1.5 text-[13.5px] leading-relaxed text-ink">
              {nonEmptyLines.map((rawLine, lIdx) => {
                const trimmed = rawLine.trim();
                const isBullet = /^[-*]\s+/.test(trimmed);
                const cleanLine = isBullet ? trimmed.replace(/^[-*]\s+/, "") : trimmed;
                const indent = rawLine.startsWith("  -") || rawLine.startsWith("    -");

                if (isBullet) {
                  return (
                    <div
                      key={lIdx}
                      className={`flex items-start gap-2.5 ${indent ? "pl-5" : "pl-0.5"}`}
                    >
                      <span className="mt-2 w-1.5 h-1.5 rounded-full bg-ink-faint shrink-0" />
                      <div className="flex-1 min-w-0">
                        {renderInlineTokens(cleanLine, citations, onSelectCitation)}
                      </div>
                    </div>
                  );
                }

                return (
                  <p key={lIdx} className="leading-relaxed">
                    {renderInlineTokens(cleanLine, citations, onSelectCitation)}
                  </p>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
