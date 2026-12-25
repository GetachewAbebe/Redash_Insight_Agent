import splitAnswerParts from "./splitAnswerParts";

describe("splitAnswerParts", () => {
  test("keeps the first SQL keyword", () => {
    expect(splitAnswerParts('```sql\nSELECT "Date", "Views"\nFROM t;\n```')).toEqual([
      { type: "code", language: "sql", content: 'SELECT "Date", "Views"\nFROM t;' },
    ]);
  });

  test("keeps code that has no language", () => {
    const code = [{ type: "code", language: "sql", content: "SELECT 1" }];
    expect(splitAnswerParts("```\nSELECT 1\n```")).toEqual(code);
    expect(splitAnswerParts("```SELECT 1```")).toEqual(code);
  });

  test("does not reformat comparisons", () => {
    expect(splitAnswerParts("```sql\nSELECT 1 WHERE a < b\n```")[0].content).toBe("SELECT 1 WHERE a < b");
  });

  test("keeps text around several code blocks", () => {
    const parts = splitAnswerParts("First:\n```sql\nSELECT 1\n```\nThen:\n```python\nprint(1)\n```\nDone");
    expect(parts.map(part => part.content)).toEqual(["First:", "SELECT 1", "Then:", "print(1)", "Done"]);
  });

  test("returns plain text unchanged", () => {
    expect(splitAnswerParts("Hello!")).toEqual([{ type: "text", content: "Hello!" }]);
  });
});
