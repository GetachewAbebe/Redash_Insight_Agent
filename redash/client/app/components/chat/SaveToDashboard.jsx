import React, { useState } from "react";
import PropTypes from "prop-types";
import { currentUser } from "@/services/auth";
import { Dashboard } from "@/services/dashboard";
import getErrorMessage from "./getErrorMessage";
import saveToDashboard from "./saveToDashboard";

const NEW_DASHBOARD = "new";

export default function SaveToDashboard({ title, sql, dataSourceId, chartOptions }) {
  const [step, setStep] = useState("closed"); // closed, choosing, saving, saved
  const [dashboards, setDashboards] = useState([]);
  const [selected, setSelected] = useState(NEW_DASHBOARD);
  const [name, setName] = useState("Chat insights");
  const [saved, setSaved] = useState(null);
  const [error, setError] = useState(null);

  const start = () => {
    setStep("choosing");
    Dashboard.query({ page_size: 100 })
      .then(({ results }) => setDashboards(results.filter(dashboard => currentUser.canEdit(dashboard))))
      .catch(() => setDashboards([]));
  };

  const save = async () => {
    setStep("saving");
    setError(null);
    const isNew = selected === NEW_DASHBOARD;
    try {
      const dashboard = await saveToDashboard({
        title,
        sql,
        dataSourceId,
        chartOptions,
        dashboardId: isNew ? null : Number(selected),
        dashboardName: name.trim(),
      });
      setSaved(dashboard);
      setStep("saved");
    } catch (e) {
      setError(getErrorMessage(e));
      setStep("choosing");
    }
  };

  if (step === "closed") {
    return (
      <button type="button" className="chat-button" onClick={start}>
        + Add to dashboard
      </button>
    );
  }
  if (step === "saved") {
    return (
      <p className="chat-saved" role="alert">
        Added to{" "}
        <a href={saved.url} target="_blank" rel="noopener noreferrer">
          {saved.name}
        </a>
      </p>
    );
  }
  return (
    <div className="chat-save">
      {/* eslint-disable-next-line jsx-a11y/no-onchange */}
      <select aria-label="Dashboard" value={selected} onChange={e => setSelected(e.target.value)}>
        <option value={NEW_DASHBOARD}>New dashboard</option>
        {dashboards.map(dashboard => (
          <option key={dashboard.id} value={dashboard.id}>
            {dashboard.name}
          </option>
        ))}
      </select>
      {selected === NEW_DASHBOARD && (
        <input aria-label="Dashboard name" value={name} maxLength={100} onChange={e => setName(e.target.value)} />
      )}
      <button
        type="button"
        className="chat-button"
        onClick={save}
        disabled={step === "saving" || (selected === NEW_DASHBOARD && !name.trim())}>
        {step === "saving" ? "Saving…" : "Save"}
      </button>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}

SaveToDashboard.propTypes = {
  title: PropTypes.string.isRequired,
  sql: PropTypes.string.isRequired,
  dataSourceId: PropTypes.number.isRequired,
  chartOptions: PropTypes.object, // eslint-disable-line react/forbid-prop-types
};

SaveToDashboard.defaultProps = {
  chartOptions: null,
};
