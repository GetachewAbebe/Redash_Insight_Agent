import { every, find, includes, isNil, isNumber, isString, map, uniq, without } from "lodash";

const DATE = /^\d{4}-\d{2}(-\d{2})?([T ].*)?$/;
const DATE_PART = /(^|[ _])(year|quarter|month|week|day|hour)s?($|[ _])/i;
const PERCENT = /%|percent|share of/i;
const MAX_PIE_SLICES = 8;
const MAX_SERIES = 10;

export const CHART_TYPES = { column: "Bar", line: "Line", pie: "Pie" };

function getColumnKind(name, rows) {
  const values = map(rows, name).filter(value => !isNil(value));
  if (values.length === 0) {
    return "empty";
  }
  if (every(values, isNumber)) {
    return DATE_PART.test(name) && every(values, Number.isInteger) ? "datePart" : "number";
  }
  return every(values, value => isString(value) && DATE.test(value)) ? "date" : "text";
}

// Picks a chart that suits the result, or returns null if a table is all that makes sense.
// The result has the type of chart and its columns: x, y (one or more) and optionally series.
export default function chooseChart(columns, rows) {
  if (rows.length < 2) {
    return null;
  }
  const kinds = map(columns, name => ({ name, kind: getColumnKind(name, rows) }));
  const x = find(kinds, { kind: "date" }) || find(kinds, { kind: "datePart" }) || find(kinds, { kind: "text" });
  const y = map(kinds.filter(column => column.kind === "number"), "name");
  if (!x || y.length === 0) {
    return null;
  }

  const isTime = x.kind !== "text";
  const other = find(kinds, column => column !== x && includes(["text", "datePart"], column.kind));
  if (other) {
    const seriesCount = uniq(map(rows, other.name)).length;
    return seriesCount <= MAX_SERIES
      ? { type: isTime ? "line" : "column", x: x.name, y: [y[0]], series: other.name }
      : null;
  }
  if (!isTime && y.length === 1 && PERCENT.test(y[0]) && rows.length <= MAX_PIE_SLICES) {
    return { type: "pie", x: x.name, y };
  }
  return { type: isTime ? "line" : "column", x: x.name, y };
}

// Options for the Redash chart visualization.
export function getChartOptions(chart, columns) {
  const columnMapping = { [chart.x]: "x" };
  chart.y.forEach(name => {
    columnMapping[name] = "y";
  });
  if (chart.series) {
    columnMapping[chart.series] = "series";
  }
  without(columns, ...Object.keys(columnMapping)).forEach(name => {
    columnMapping[name] = "unused";
  });
  return {
    globalSeriesType: chart.type,
    columnMapping,
    // Keep the order of the query, such as largest first, unless this is a timeline.
    sortX: chart.type === "line",
    legend: { enabled: chart.type === "pie" || chart.y.length > 1 || !!chart.series, placement: "below" },
    showDataLabels: chart.type === "pie",
  };
}
