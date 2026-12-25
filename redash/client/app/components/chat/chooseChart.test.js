import chooseChart, { getChartOptions } from "./chooseChart";

const views = [
  { City: "Addis Ababa", Views: 1252 },
  { City: "Manchester", Views: 23 },
];

describe("chooseChart", () => {
  test("uses bars for categories", () => {
    expect(chooseChart(["City", "Views"], views)).toEqual({ type: "column", x: "City", y: ["Views"] });
  });

  test("uses a line for dates and months", () => {
    ["2022-01", "2022-01-05", "2022-01-05T00:00:00"].forEach(date => {
      const rows = [{ views: 1, day: date }, { views: 2, day: date }];
      expect(chooseChart(["views", "day"], rows)).toEqual({ type: "line", x: "day", y: ["views"] });
    });
  });

  test("treats a numeric year as time", () => {
    const rows = [{ year: 2021, views: 5 }, { year: 2022, views: 9 }];
    expect(chooseChart(["year", "views"], rows)).toEqual({ type: "line", x: "year", y: ["views"] });
  });

  test("uses a pie for a few percentages", () => {
    const rows = [{ Gender: "Female", "Views (%)": 20.16 }, { Gender: "Male", "Views (%)": 79.84 }];
    expect(chooseChart(["Gender", "Views (%)"], rows).type).toBe("pie");
  });

  test("splits a timeline into series", () => {
    const rows = [{ day: "2022-01-01", device: "TV", views: 1 }, { day: "2022-01-01", device: "PC", views: 2 }];
    expect(chooseChart(["day", "device", "views"], rows)).toEqual({
      type: "line",
      x: "day",
      y: ["views"],
      series: "device",
    });
  });

  test("leaves other results as a table", () => {
    expect(chooseChart(["City", "Views"], views.slice(0, 1))).toBeNull();
    expect(chooseChart(["City"], [{ City: "a" }, { City: "b" }])).toBeNull();
    expect(chooseChart(["Views"], [{ Views: 1 }, { Views: 2 }])).toBeNull();
    expect(chooseChart(["City", "Views"], [{ City: "a", Views: null }, { City: "b", Views: null }])).toBeNull();
  });
});

describe("getChartOptions", () => {
  test("maps the columns and keeps the query order for bars", () => {
    const options = getChartOptions({ type: "column", x: "City", y: ["Views"] }, ["City", "Views", "Id"]);
    expect(options.columnMapping).toEqual({ City: "x", Views: "y", Id: "unused" });
    expect(options.sortX).toBe(false);
  });
});
