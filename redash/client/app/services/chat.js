import { axios } from "@/services/axios";
import { fetchDataFromJob } from "@/services/query-result";

const Chat = {
  // Resolves to { answer, sql, columns, rows, row_count }. Only "answer" is always present.
  // History has earlier { question, sql } pairs, so that follow-up questions make sense.
  ask: (question, dataSourceId, history = []) =>
    axios
      .post("api/chat", { question, data_source_id: dataSourceId, history })
      .then(data => fetchDataFromJob(data.job.id)),
};

export default Chat;
