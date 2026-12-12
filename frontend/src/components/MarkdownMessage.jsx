import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";

import { prepareMarkdown } from "../lib/markdown";

function Anchor({ node, ...props }) {
  // `node` is part of react-markdown's component contract, not a DOM prop.
  void node;

  return <a {...props} target="_blank" rel="noreferrer noopener" />;
}

function Table({ node, ...props }) {
  void node;

  return (
    <div className="table-scroll">
      <table {...props} />
    </div>
  );
}

export default function MarkdownMessage({ content }) {
  return (
    <div className="markdown-body">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={{ a: Anchor, table: Table }}
      >
        {prepareMarkdown(content)}
      </ReactMarkdown>
    </div>
  );
}
