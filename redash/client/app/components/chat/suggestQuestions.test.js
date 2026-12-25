import suggestQuestions from "./suggestQuestions";

const table = (name, columns) => ({
  name,
  columns: Object.entries(columns).map(([column, type]) => ({ name: column, type })),
});

describe("suggestQuestions", () => {
  test("suggests questions that fit the tables", () => {
    const schema = [
      table("device_type_chart_data", { Date: "text", "Device type": "text", Views: "bigint" }),
      table("device_type_table_data", { "Average view duration": "text", "Device type": "text", Views: "bigint" }),
      table("customers", { id: "integer", country: "varchar", balance: "numeric" }),
    ];
    expect(suggestQuestions(schema)).toEqual([
      "Show views per month",
      "Top 5 device type by views",
      "Top 5 country by balance",
    ]);
  });

  test("copes with tables it does not understand", () => {
    expect(suggestQuestions([])).toEqual([]);
    expect(suggestQuestions([table("t", { a: null }), table("u", { id: "integer", name: "text" })])).toEqual([]);
  });
});
