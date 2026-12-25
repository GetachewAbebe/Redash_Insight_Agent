import React from "react";
import PropTypes from "prop-types";

const MAX_VISIBLE_ROWS = 50;

export default function ResultTable({ columns, rows, rowCount }) {
  const visibleRows = rows.slice(0, MAX_VISIBLE_ROWS);
  return (
    <div className="chat-result">
      <table>
        <thead>
          <tr>
            {columns.map(column => (
              <th key={column}>{column}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {visibleRows.map((row, index) => (
            <tr key={index}>
              {columns.map(column => (
                <td key={column}>{row[column] === null ? "" : String(row[column])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rowCount > visibleRows.length && (
        <p>
          Showing {visibleRows.length} of {rowCount} rows
        </p>
      )}
    </div>
  );
}

ResultTable.propTypes = {
  columns: PropTypes.arrayOf(PropTypes.string).isRequired,
  rows: PropTypes.arrayOf(PropTypes.object).isRequired,
  rowCount: PropTypes.number.isRequired,
};
