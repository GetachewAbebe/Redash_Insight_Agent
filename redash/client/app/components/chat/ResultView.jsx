import React, { useMemo, useState } from "react";
import PropTypes from "prop-types";
import { Renderer } from "@/components/visualizations/visualizationComponents";
import ResultTable from "./ResultTable";
import SaveToDashboard from "./SaveToDashboard";
import chooseChart, { CHART_TYPES, getChartOptions } from "./chooseChart";

const TABLE = "table";

export default function ResultView({ question, sql, dataSourceId, columns, rows, rowCount }) {
  const chart = useMemo(() => chooseChart(columns, rows), [columns, rows]);
  const [view, setView] = useState(chart ? chart.type : TABLE);

  const chartOptions = useMemo(() => (view === TABLE ? null : getChartOptions({ ...chart, type: view }, columns)), [
    chart,
    view,
    columns,
  ]);
  const data = useMemo(() => ({ columns: columns.map(name => ({ name })), rows }), [columns, rows]);

  return (
    <div>
      {chart && (
        <div className="chat-views">
          {Object.entries({ ...CHART_TYPES, [TABLE]: "Table" }).map(([type, label]) => (
            <button
              key={type}
              type="button"
              className="chat-button"
              aria-pressed={view === type}
              onClick={() => setView(type)}>
              {label}
            </button>
          ))}
        </div>
      )}
      {chartOptions ? (
        <div className="chat-chart">
          <Renderer key={view} type="CHART" options={chartOptions} data={data} visualizationName={question} />
        </div>
      ) : (
        <ResultTable columns={columns} rows={rows} rowCount={rowCount} />
      )}
      <SaveToDashboard title={question} sql={sql} dataSourceId={dataSourceId} chartOptions={chartOptions} />
    </div>
  );
}

ResultView.propTypes = {
  question: PropTypes.string.isRequired,
  sql: PropTypes.string.isRequired,
  dataSourceId: PropTypes.number.isRequired,
  columns: PropTypes.arrayOf(PropTypes.string).isRequired,
  rows: PropTypes.arrayOf(PropTypes.object).isRequired,
  rowCount: PropTypes.number.isRequired,
};
