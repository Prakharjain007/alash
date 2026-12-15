import fs from "node:fs";
import ts from "typescript";

const input = new URL("../src/features/help/faq.ts", import.meta.url);
const output = new URL("../../backend/app/features/assistant/handbook.json", import.meta.url);
const ast = ts.createSourceFile(input.pathname, fs.readFileSync(input, "utf8"), ts.ScriptTarget.Latest, true);
const topics = [];
function read(node) {
  if (ts.isObjectLiteralExpression(node)) {
    const properties = new Map(
      node.properties
        .filter(ts.isPropertyAssignment)
        .filter((property) => ts.isIdentifier(property.name))
        .map((property) => [property.name.text, property.initializer]),
    );
    const question = properties.get("q");
    const answer = properties.get("a");
    if (question && answer) {
      if (!ts.isStringLiteralLike(question) || !ts.isStringLiteralLike(answer)) {
        throw new Error("Studio help questions and answers must be plain strings for export.");
      }
      topics.push({ question: question.text, answer: answer.text });
    }
  }
  ts.forEachChild(node, read);
}
read(ast);
if (!topics.length) throw new Error("No studio help articles found.");
const json = JSON.stringify(topics, null, 2) + "\n";
if (process.argv.includes("--check")) {
  if (fs.readFileSync(output, "utf8").replace(/\r\n/g, "\n") !== json) {
    throw new Error("Run node scripts/export-assistant-help.mjs after editing studio help.");
  }
} else {
  fs.writeFileSync(output, json);
}
console.log(`Assistant help corpus has ${topics.length} articles.`);
