import getErrorMessage from "./getErrorMessage";

describe("getErrorMessage", () => {
  test("uses messages meant for the user", () => {
    expect(getErrorMessage("Try again.")).toBe("Try again.");
    expect(getErrorMessage({ response: { data: { message: "Paused." } } })).toBe("Paused.");
  });

  test("hides tracebacks and unknown errors", () => {
    const fallback = "Something went wrong. Please try again.";
    expect(getErrorMessage("Traceback (most recent call last): ...")).toBe(fallback);
    expect(getErrorMessage(new Error("Network Error"))).toBe(fallback);
    expect(getErrorMessage(undefined)).toBe(fallback);
  });
});
