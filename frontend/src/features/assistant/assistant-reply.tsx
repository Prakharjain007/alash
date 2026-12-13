import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function AssistantReply({ text }: { text: string }) {
  return (
    <div dir="auto" className="text-ink space-y-3 leading-7 text-pretty wrap-break-word">
      <Markdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        allowedElements={[
          "p",
          "strong",
          "em",
          "del",
          "code",
          "pre",
          "blockquote",
          "ul",
          "ol",
          "li",
          "h1",
          "h2",
          "h3",
          "h4",
          "h5",
          "h6",
          "br",
          "hr",
          "table",
          "thead",
          "tbody",
          "tr",
          "th",
          "td",
        ]}
        unwrapDisallowed
        components={{
          ul: ({ children }) => <ul className="marker:text-rani list-disc space-y-1.5 ps-5">{children}</ul>,
          ol: ({ children, start }) => (
            <ol
              start={start}
              className="marker:text-ink-muted list-decimal space-y-1.5 ps-5 marker:tabular-nums"
            >
              {children}
            </ol>
          ),
          h1: ({ children }) => <p className="text-subsection pt-1 font-semibold">{children}</p>,
          h2: ({ children }) => <p className="text-subsection pt-1 font-semibold">{children}</p>,
          h3: ({ children }) => <p className="pt-1 font-semibold">{children}</p>,
          strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
          code: ({ children }) => (
            <code className="bg-surface-sunken rounded px-1 py-0.5 font-mono text-xs">{children}</code>
          ),
          pre: ({ children }) => (
            <pre className="bg-surface-sunken overflow-x-auto rounded-lg p-3 leading-6">{children}</pre>
          ),
          blockquote: ({ children }) => (
            <blockquote className="border-rani/40 text-ink-soft border-s-2 ps-3">{children}</blockquote>
          ),
          table: ({ children }) => (
            <div
              role="region"
              aria-label="Reply table"
              tabIndex={0}
              className="border-line overflow-x-auto rounded-lg border focus-visible:ring-2"
            >
              <table className="w-full min-w-max text-start text-xs">{children}</table>
            </div>
          ),
          th: ({ children }) => (
            <th scope="col" className="bg-surface-sunken px-2.5 py-2 text-start font-semibold">
              {children}
            </th>
          ),
          td: ({ children }) => <td className="border-line border-t px-2.5 py-2">{children}</td>,
        }}
      >
        {text}
      </Markdown>
    </div>
  );
}
