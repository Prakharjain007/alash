import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function AssistantReply({ text }: { text: string }) {
  return (
    <div dir="auto" className="space-y-2 leading-relaxed wrap-break-word">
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
          ul: ({ children }) => <ul className="list-disc space-y-1 ps-5">{children}</ul>,
          ol: ({ children, start }) => (
            <ol start={start} className="list-decimal space-y-1 ps-5">
              {children}
            </ol>
          ),
          h1: ({ children }) => <p className="font-bold">{children}</p>,
          h2: ({ children }) => <p className="font-bold">{children}</p>,
          h3: ({ children }) => <p className="font-bold">{children}</p>,
          pre: ({ children }) => <pre className="overflow-x-auto">{children}</pre>,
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
