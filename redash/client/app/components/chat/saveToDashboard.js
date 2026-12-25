import { axios } from "@/services/axios";
import { Dashboard, urlForDashboard } from "@/services/dashboard";
import { fetchDataFromJob } from "@/services/query-result";
import Visualization from "@/services/visualization";

// Saves an answer from the chat as a Redash query with a chart, and adds it to a dashboard.
// Creates a dashboard when there is no dashboardId. Resolves to { name, url } of the dashboard.
export default async function saveToDashboard({ title, sql, dataSourceId, chartOptions, dashboardId, dashboardName }) {
  const name = title.slice(0, 200);
  const query = await axios.post("api/queries", {
    name,
    query: sql,
    data_source_id: dataSourceId,
    schedule: null,
    options: { parameters: [] },
  });
  await axios.post(`api/queries/${query.id}`, { is_draft: false, version: query.version });

  // Without a stored result, the dashboard would show an empty box.
  const execution = await axios.post(`api/queries/${query.id}/results`, { max_age: 0 });
  if (execution.job) {
    await fetchDataFromJob(execution.job.id);
  }

  const visualization = chartOptions
    ? await Visualization.save({ query_id: query.id, type: "CHART", name, description: "", options: chartOptions })
    : query.visualizations[0];

  let dashboard;
  if (dashboardId) {
    dashboard = await Dashboard.get({ id: dashboardId });
  } else {
    const created = await Dashboard.save({ name: dashboardName });
    await Dashboard.save({ id: created.id, is_draft: false, version: created.version });
    dashboard = await Dashboard.get({ id: created.id });
  }
  await dashboard.addWidget({ ...visualization, query });
  return { name: dashboard.name, url: urlForDashboard(dashboard) };
}
