import { get, includes, isString } from "lodash";

const DEFAULT_MESSAGE = "Something went wrong. Please try again.";

// Requests fail with a response, while background jobs fail with a plain message or a Python traceback.
export default function getErrorMessage(error) {
  const message = isString(error) ? error : get(error, "response.data.message");
  return isString(message) && message && !includes(message, "Traceback") ? message : DEFAULT_MESSAGE;
}
