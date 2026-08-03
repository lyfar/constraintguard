import { describe, expect, it } from "vitest";
import { scenarioFromSearch } from "./useConstraintGuard";

describe("scenarioFromSearch", () => {
  it("defaults to normal", () => {
    expect(scenarioFromSearch("")).toBe("normal");
    expect(scenarioFromSearch("?foo=bar")).toBe("normal");
  });

  it("maps each QA state", () => {
    expect(scenarioFromSearch("?state=empty")).toBe("empty");
    expect(scenarioFromSearch("?state=loading")).toBe("loading");
    expect(scenarioFromSearch("?state=malformed")).toBe("malformed");
    expect(scenarioFromSearch("?wasm=fail")).toBe("wasm-fail");
  });
});
