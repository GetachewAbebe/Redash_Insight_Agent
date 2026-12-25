import { find, includes, isNil, startsWith, uniq } from "lodash";

const NUMBER_TYPE = /int|double|numeric|decimal|real|float|money/i;
const TEXT_TYPE = /char|text|string/i;
const LABEL_NAME = /name|title|type|category|status|country|city/i;
const DATE_NAME = /^(date|day)$/i;
const MAX_SUGGESTIONS = 4;

const normalize = name => name.toLowerCase().replace(/_/g, " ");

function getSuggestion(table) {
  const columns = table.columns.filter(column => !isNil(column.type));
  // Skip numbers like "Views (%)" and ids, which read badly in a question.
  const number = find(columns, ({ name, type }) => NUMBER_TYPE.test(type) && !/%|(^|_| )id$/i.test(name));
  if (!number) {
    return null;
  }
  const value = normalize(number.name);
  if (columns.some(column => DATE_NAME.test(column.name))) {
    return { kind: "time", text: `Show ${value} per month` };
  }
  const labels = columns.filter(column => TEXT_TYPE.test(column.type));
  const label =
    find(labels, column => startsWith(normalize(table.name), normalize(column.name))) ||
    find(labels, column => LABEL_NAME.test(column.name));
  return label ? { kind: "top", text: `Top 5 ${normalize(label.name)} by ${value}` } : null;
}

// Builds example questions from the tables of a data source.
export default function suggestQuestions(schema) {
  const suggestions = schema.map(getSuggestion).filter(suggestion => suggestion !== null);
  const time = uniq(suggestions.filter(({ kind }) => kind === "time").map(({ text }) => text));
  const top = uniq(suggestions.filter(({ kind }) => kind === "top").map(({ text }) => text));
  const first = time.slice(0, 1);
  return [...first, ...top.filter(text => !includes(first, text))].slice(0, MAX_SUGGESTIONS);
}
