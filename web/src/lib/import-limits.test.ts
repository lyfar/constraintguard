import { describe, expect, it } from "vitest";
import { IMPORT_LIMITS, oversizedFile } from "./import-limits";

describe("browser import byte limits", () => {
  it("accepts the boundary and rejects one byte over it", () => {
    expect(
      oversizedFile(
        { name: "system.xml", size: IMPORT_LIMITS.openmmXml },
        IMPORT_LIMITS.openmmXml,
        "XML",
      ),
    ).toBeUndefined();
    expect(
      oversizedFile(
        { name: "system.xml", size: IMPORT_LIMITS.openmmXml + 1 },
        IMPORT_LIMITS.openmmXml,
        "XML",
      ),
    ).toMatch(/64 MiB/);
  });
});
