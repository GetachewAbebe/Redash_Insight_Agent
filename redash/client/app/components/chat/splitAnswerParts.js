// The language is optional and is only read from the opening ``` line,
// so the first word of the code itself is never mistaken for it.
const CODE_BLOCK = /```(?:([\w+#-]*)[ \t]*\r?\n)?([\s\S]*?)```/g;

// Splits a chat answer into text and code parts, in order.
export default function splitAnswerParts(answer) {
  const parts = [];
  let lastIndex = 0;

  const addText = text => {
    const content = text.trim();
    if (content) {
      parts.push({ type: "text", content });
    }
  };

  Array.from(answer.matchAll(CODE_BLOCK)).forEach(match => {
    addText(answer.substring(lastIndex, match.index));
    parts.push({ type: "code", language: match[1] || "sql", content: match[2].trim() });
    lastIndex = match.index + match[0].length;
  });
  addText(answer.substring(lastIndex));

  return parts;
}
