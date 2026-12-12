/* =========================================================
   MARKDOWN / LATEX NORMALISERS

   The model occasionally emits slightly malformed tables and LaTeX.
   These helpers clean that up without destroying the surrounding text.
========================================================= */

const TABLE_SEPARATOR =
  /^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$/;

const PRIVATE_USE = /[\uE000-\uF8FF\uF000-\uF0FF]/g;

function isPipeRow(line) {
  return typeof line === "string" && line.includes("|") && line.trim() !== "";
}

function isSeparatorRow(line) {
  return isPipeRow(line) && TABLE_SEPARATOR.test(line);
}

function splitRow(line) {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

function fitRow(cells, columnCount) {
  const fitted = cells.slice(0, columnCount);

  while (fitted.length < columnCount) {
    fitted.push("");
  }

  if (cells.length > columnCount) {
    // Preserve overflowing content in the last cell instead of dropping it.
    fitted[columnCount - 1] = cells
      .slice(columnCount - 1)
      .join(" | ");
  }

  return `| ${fitted.join(" | ")} |`;
}

export function normalizeMarkdownTables(text) {
  if (!text || !text.includes("|")) {
    return text;
  }

  const lines = text.replace(/\\\|/g, "|").split("\n");
  const output = [];

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const nextLine = lines[index + 1];

    if (isPipeRow(line) && isSeparatorRow(nextLine)) {
      const headerCells = splitRow(line);
      const columnCount = Math.max(
        headerCells.length,
        splitRow(nextLine).length,
        2,
      );

      output.push(fitRow(headerCells, columnCount));
      output.push(
        `| ${Array.from({ length: columnCount }, () => "---").join(" | ")} |`,
      );

      let rowIndex = index + 2;

      while (
        rowIndex < lines.length &&
        isPipeRow(lines[rowIndex]) &&
        !isSeparatorRow(lines[rowIndex])
      ) {
        output.push(fitRow(splitRow(lines[rowIndex]), columnCount));
        rowIndex += 1;
      }

      index = rowIndex - 1;
      continue;
    }

    output.push(line);
  }

  return output.join("\n").replace(/\n{3,}/g, "\n\n");
}

export function normalizeLatex(text) {
  if (!text) {
    return "";
  }

  let cleaned = text;

  // Remove invisible / private-use glyphs left by PDF fonts.
  cleaned = cleaned.replace(PRIVATE_USE, "");

  // Convert \( ... \) and \[ ... \] delimiters.
  cleaned = cleaned.replace(/\\\(/g, "$").replace(/\\\)/g, "$");
  cleaned = cleaned.replace(/\\\[/g, "$$").replace(/\\\]/g, "$$");

  // Escaped pipes are never wanted in Markdown output.
  cleaned = cleaned.replace(/\\\|/g, "|");

  // Broken display-math patterns such as "$$ |" or "| $$".
  cleaned = cleaned.replace(/\$\$\s*\|/g, "$$");
  cleaned = cleaned.replace(/\|\s*\$\$/g, "$$");

  // "\\text {Mode}" -> "\\text{Mode}".
  cleaned = cleaned.replace(/\\text\s*\{/g, "\\text{");

  // Stray escaped stars around formulas.
  cleaned = cleaned.replace(/\\\*/g, "*");
  cleaned = cleaned.replace(/\*\*\s*\$([^$\n]+)\$\s*\*\*/g, "$$$1$$");

  // A line that only contains a pipe is noise.
  cleaned = cleaned.replace(/^\s*\|\s*$/gm, "");

  // Balance unclosed display-math delimiters.
  const displayMarkers = (cleaned.match(/\$\$/g) || []).length;

  if (displayMarkers % 2 !== 0) {
    cleaned = `${cleaned.trimEnd()}\n$$`;
  }

  return cleaned.replace(/\n{3,}/g, "\n\n").trim();
}

export function prepareMarkdown(text) {
  return normalizeLatex(normalizeMarkdownTables(text || ""));
}
