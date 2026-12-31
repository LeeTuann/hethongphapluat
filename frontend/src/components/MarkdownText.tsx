import { Fragment, ReactNode } from 'react';

interface MarkdownTextProps {
  text: string;
  onCitationClick?: (index: number) => void;
  className?: string;
}

const INLINE_TOKEN_SOURCE =
  '(\\[Nguồn\\s+(\\d+(?:\\s*[,;]\\s*(?:Nguồn\\s*)?\\d+)*)\\]|\\[([^\\]]+)\\]\\((https?:\\/\\/[^\\s)]+)\\)|\\*\\*([^*]+)\\*\\*|\\*([^*\n]+)\\*|`([^`]+)`)';

function renderInline(
  line: string,
  keyPrefix: string,
  onCitationClick?: (index: number) => void,
  depth = 0
): ReactNode[] {
  const tokenRe = new RegExp(INLINE_TOKEN_SOURCE, 'gi');
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let tokenIdx = 0;

  let match: RegExpExecArray | null = tokenRe.exec(line);
  while (match !== null) {
    const fullMatch = match[1];
    if (!fullMatch) {
      tokenRe.lastIndex += 1;
      match = tokenRe.exec(line);
      continue;
    }

    if (match.index > lastIndex) {
      nodes.push(line.slice(lastIndex, match.index));
    }

    const citationGroup = match[2];
    const linkLabel = match[3];
    const linkUrl = match[4];
    const boldText = match[5];
    const italicText = match[6];
    const codeText = match[7];
    const key = `${keyPrefix}-${tokenIdx++}`;

    if (citationGroup !== undefined) {
      const nums = citationGroup.match(/\d+/g) ?? [];
      nums.forEach((rawNum, nIdx) => {
        const idx = Number.parseInt(rawNum, 10);
        const cKey = `${key}-c-${nIdx}`;
        if (onCitationClick && Number.isFinite(idx)) {
          nodes.push(
            <button
              key={cKey}
              type="button"
              onClick={() => onCitationClick(idx)}
              className="mx-0.5 align-super text-[11px] font-bold text-navy underline decoration-navy/40 underline-offset-2 transition hover:text-brass hover:decoration-brass"
              title={`Xem nguyên văn căn cứ [${idx}]`}
            >
              [{idx}]
            </button>
          );
        } else {
          nodes.push(
            <span
              key={cKey}
              className="mx-0.5 align-super text-[11px] font-bold text-navy underline decoration-navy/30 underline-offset-2"
            >
              [{idx}]
            </span>
          );
        }
      });
    } else if (linkLabel !== undefined && linkUrl !== undefined) {
      const isSafeHttp = linkUrl.startsWith('http://') || linkUrl.startsWith('https://');
      if (isSafeHttp) {
        nodes.push(
          <a
            key={key}
            href={linkUrl}
            target="_blank"
            rel="noreferrer"
            className="font-medium text-navy underline decoration-navy/40 underline-offset-2 hover:text-brass hover:decoration-brass"
          >
            {linkLabel}
          </a>
        );
      } else {
        nodes.push(fullMatch);
      }
    } else if (boldText !== undefined) {
      nodes.push(
        <strong key={key} className="font-semibold text-ink">
          {depth < 4
            ? renderInline(boldText, `${key}-b`, onCitationClick, depth + 1)
            : boldText}
        </strong>
      );
    } else if (italicText !== undefined) {
      nodes.push(
        <em key={key} className="italic text-ink-2">
          {depth < 4
            ? renderInline(italicText, `${key}-i`, onCitationClick, depth + 1)
            : italicText}
        </em>
      );
    } else if (codeText !== undefined) {
      nodes.push(
        <code
          key={key}
          className="rounded-sm border border-line bg-paper px-1 py-0.5 font-mono text-[12px] text-ink"
        >
          {codeText}
        </code>
      );
    } else {
      nodes.push(fullMatch);
    }

    lastIndex = match.index + fullMatch.length;
    match = tokenRe.exec(line);
  }

  if (lastIndex < line.length) {
    nodes.push(line.slice(lastIndex));
  }
  return nodes;
}

export function MarkdownText({ text, onCitationClick, className = '' }: MarkdownTextProps) {
  const lines = (text || '').replace(/\r\n/g, '\n').split('\n');
  const blocks: ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const rawLine = lines[i];
    const trimmed = rawLine.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    const headingMatch = /^(#{1,3})\s+(.+)$/.exec(trimmed);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const content = headingMatch[2].trim();
      const cls =
        level === 1
          ? 'font-serif text-base font-bold text-ink'
          : level === 2
            ? 'font-serif text-[15px] font-bold text-navy'
            : 'text-sm font-semibold text-ink';
      blocks.push(
        <div key={`h-${i}`} className={cls}>
          {renderInline(content, `h-${i}`, onCitationClick)}
        </div>
      );
      i += 1;
      continue;
    }

    if (/^[-*]\s+/.test(trimmed)) {
      const items: string[] = [];
      const start = i;
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${start}`} className="list-disc space-y-1.5 pl-5 text-ink-2">
          {items.map((item, idx) => (
            <li key={`uli-${start}-${idx}`}>
              {renderInline(item, `uli-${start}-${idx}`, onCitationClick)}
            </li>
          ))}
        </ul>
      );
      continue;
    }

    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      const start = i;
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ol key={`ol-${start}`} className="list-decimal space-y-1.5 pl-5 text-ink-2">
          {items.map((item, idx) => (
            <li key={`oli-${start}-${idx}`}>
              {renderInline(item, `oli-${start}-${idx}`, onCitationClick)}
            </li>
          ))}
        </ol>
      );
      continue;
    }

    const paraLines: string[] = [];
    const start = i;
    while (
      i < lines.length &&
      lines[i].trim() !== '' &&
      !/^(#{1,3})\s+/.test(lines[i].trim()) &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim());
      i += 1;
    }
    blocks.push(
      <p key={`p-${start}`} className="text-ink-2">
        {paraLines.map((ln, idx) => (
          <Fragment key={`pl-${start}-${idx}`}>
            {idx > 0 && <br />}
            {renderInline(ln, `pl-${start}-${idx}`, onCitationClick)}
          </Fragment>
        ))}
      </p>
    );
  }

  return (
    <div className={`space-y-2.5 text-[13.5px] leading-relaxed text-ink-2 ${className}`.trim()}>
      {blocks}
    </div>
  );
}
