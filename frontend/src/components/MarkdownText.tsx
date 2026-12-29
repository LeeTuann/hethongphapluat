import { Fragment, ReactNode } from 'react';

interface MarkdownTextProps {
  text: string;
  onCitationClick?: (index: number) => void;
  className?: string;
}

const INLINE_TOKEN_RE =
  /(\[Nguồn\s+(\d+)\]|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|\*\*([^*]+)\*\*|`([^`]+)`)/gi;

function renderInline(
  line: string,
  keyPrefix: string,
  onCitationClick?: (index: number) => void
): ReactNode[] {
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let tokenIdx = 0;

  INLINE_TOKEN_RE.lastIndex = 0;
  let match: RegExpExecArray | null = INLINE_TOKEN_RE.exec(line);
  while (match !== null) {
    if (match.index > lastIndex) {
      nodes.push(line.slice(lastIndex, match.index));
    }

    const fullMatch = match[1];
    const citationNum = match[2];
    const linkLabel = match[3];
    const linkUrl = match[4];
    const boldText = match[5];
    const codeText = match[6];
    const key = `${keyPrefix}-${tokenIdx++}`;

    if (citationNum !== undefined) {
      const idx = Number.parseInt(citationNum, 10);
      if (onCitationClick && Number.isFinite(idx)) {
        nodes.push(
          <button
            key={key}
            type="button"
            onClick={() => onCitationClick(idx)}
            className="mx-0.5 inline-flex items-center rounded bg-blue-100 px-1.5 py-0.5 text-[11px] font-semibold text-blue-800 transition hover:bg-blue-200"
          >
            [Nguồn {idx}]
          </button>
        );
      } else {
        nodes.push(
          <span
            key={key}
            className="mx-0.5 inline-flex items-center rounded bg-blue-50 px-1.5 py-0.5 text-[11px] font-semibold text-blue-800"
          >
            [Nguồn {idx}]
          </span>
        );
      }
    } else if (linkLabel !== undefined && linkUrl !== undefined) {
      const isSafeHttp = linkUrl.startsWith('http://') || linkUrl.startsWith('https://');
      if (isSafeHttp) {
        nodes.push(
          <a
            key={key}
            href={linkUrl}
            target="_blank"
            rel="noreferrer"
            className="font-medium text-blue-700 underline decoration-blue-300 underline-offset-2 hover:text-blue-900"
          >
            {linkLabel}
          </a>
        );
      } else {
        nodes.push(fullMatch);
      }
    } else if (boldText !== undefined) {
      nodes.push(
        <strong key={key} className="font-semibold text-slate-900">
          {renderInline(boldText, `${key}-b`, onCitationClick)}
        </strong>
      );
    } else if (codeText !== undefined) {
      nodes.push(
        <code
          key={key}
          className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[12px] text-slate-800"
        >
          {codeText}
        </code>
      );
    } else {
      nodes.push(fullMatch);
    }

    lastIndex = match.index + fullMatch.length;
    match = INLINE_TOKEN_RE.exec(line);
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
          ? 'text-base font-bold text-slate-900'
          : level === 2
            ? 'text-sm font-bold text-slate-900'
            : 'text-sm font-semibold text-slate-800';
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
        <ul key={`ul-${start}`} className="list-disc space-y-1 pl-5">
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
        <ol key={`ol-${start}`} className="list-decimal space-y-1 pl-5">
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
      <p key={`p-${start}`}>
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
    <div className={`space-y-2 text-sm leading-relaxed text-slate-800 ${className}`.trim()}>
      {blocks}
    </div>
  );
}
