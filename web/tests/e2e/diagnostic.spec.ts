import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { AxeBuilder } from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const here = dirname(fileURLToPath(import.meta.url));
const ASSETS = resolve(here, "assets");
const OPENMM_FIXTURES = resolve(here, "../../../fixtures/openmm");
const LAMMPS_FIXTURES = resolve(here, "../../../fixtures/lammps");
const SHOTS = resolve(here, "../../qa/screenshots");
const RECEIPTS = resolve(here, "../../qa");
mkdirSync(SHOTS, { recursive: true });

async function setTheme(page: Page, theme: "light" | "dark") {
  await page.evaluate((t) => {
    document.documentElement.setAttribute("data-theme", t);
    localStorage.setItem("cg-theme", t);
  }, theme);
}

async function loadDemo(page: Page, label: string) {
  await page
    .getByRole("button", { name: new RegExp(label, "i") })
    .first()
    .click();
}

test.describe("ConstraintGuard alpha flow", () => {
  test("empty landing offers demos and a file loader", async ({ page }) => {
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Preflight molecular constraints" }),
    ).toBeVisible();
    await expect(page.getByRole("button", { name: /^Valid triangle /i })).toBeVisible();
    await expect(
      page.getByRole("button", { name: /OpenMM System XML \(\+ optional PDB\)/i }),
    ).toBeVisible();
    await expect(page.getByRole("button", { name: /LAMMPS fixture/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Load graph JSON/i })).toBeVisible();
    await expect(
      page.getByText(
        "Catch impossible three-atom constraint loops before you create an OpenMM Context.",
      ),
    ).toBeVisible();
    await expect(page.getByText(/System XML is required; PDB is optional/i)).toBeVisible();
    await page.getByText("What the two checks mean").click();
    await expect(
      page.getByText(
        /A complete triangle has three atoms and all three pair distances constrained/i,
      ),
    ).toBeVisible();
    await expect(page.getByRole("link", { name: /OpenMM in five minutes/i })).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/landing.png`, fullPage: true });
  });

  test("raw OpenMM XML and PDB are imported locally and checked by WASM", async ({ page }) => {
    const colorErrors: string[] = [];
    page.on("console", (message) => {
      if (message.text().includes("color not found")) colorErrors.push(message.text());
    });
    await page.goto("/");
    await page
      .getByLabel("Load OpenMM System XML and optional PDB files")
      .setInputFiles([
        `${OPENMM_FIXTURES}/impossible-triangle.system.xml`,
        `${OPENMM_FIXTURES}/impossible-triangle.pdb`,
      ]);
    await expect(
      page.getByRole("heading", { name: /impossible-triangle\.system\.xml/ }),
    ).toBeVisible();
    await expect(page.getByText("Impossible constrained triangle")).toBeVisible();
    await expect(page.getByRole("columnheader", { name: "PDB identity" })).toBeVisible();
    await expect(page.getByText(/PDB identity uses chain:residue:atom name/i)).toBeVisible();
    await expect(page.getByText("atom 0 · A:IMP1:H1")).toBeVisible();
    await expect(page.getByText(/display-only line layout/)).toHaveCount(0);
    await page.waitForTimeout(200);
    expect(colorErrors).toEqual([]);
    await expect(page.getByText(/does not prove common topology/)).toBeVisible();
  });

  test("OpenMM issue 3603 exposes versioned provenance and the CLI hinge follow-up", async ({
    page,
  }) => {
    await page.goto("/");
    await page
      .getByLabel("Load OpenMM System XML and optional PDB files")
      .setInputFiles([
        `${OPENMM_FIXTURES}/issue-3603.system.xml`,
        `${OPENMM_FIXTURES}/issue-3603.pdb`,
      ]);
    await expect(page.getByText("OpenMM CCMA hinge motif needs numerical review")).toBeVisible();
    await expect(page.getByText(/OpenMM 8\.5\.2/)).toBeVisible();
    await expect(page.getByText("Run the pinned numerical screen")).toBeVisible();
    await expect(page.getByText(/browser found a supported four-particle/i)).toBeVisible();
    await expect(page.getByText(/constraintguard check openmm SYSTEM\.xml/)).toBeVisible();
    await expect(page.getByText(/did not establish instability/i)).toBeVisible();
  });

  test("OpenMM import rejects an ambiguous same-count PDB mapping", async ({ page }) => {
    const system = readFileSync(`${OPENMM_FIXTURES}/impossible-triangle.system.xml`);
    const pdb = readFileSync(`${OPENMM_FIXTURES}/impossible-triangle.pdb`)
      .toString()
      .replace("           H\n", "           C\n");
    await page.goto("/");
    await page.getByLabel("Load OpenMM System XML and optional PDB files").setInputFiles([
      { name: "system.xml", mimeType: "application/xml", buffer: system },
      { name: "mismatch.pdb", mimeType: "chemical/x-pdb", buffer: Buffer.from(pdb) },
    ]);
    await expect(page.getByRole("heading", { name: /input could not be loaded/i })).toBeVisible();
    await expect(page.getByText(/mass-element mapping mismatch/)).toBeVisible();
    await expect(page.getByText(/XML-only exact analysis/)).toBeVisible();
  });

  test("OpenMM XML without PDB uses an explicit display-only layout", async ({ page }) => {
    await page.goto("/");
    await page
      .getByLabel("Load OpenMM System XML and optional PDB files")
      .setInputFiles(`${OPENMM_FIXTURES}/impossible-triangle.system.xml`);
    await expect(page.getByText("Impossible constrained triangle")).toBeVisible();
    await expect(page.getByText(/display-only line layout/)).toBeVisible();
  });

  test("bounded LAMMPS fixture is imported locally", async ({ page }) => {
    await page.goto("/");
    await page
      .getByLabel("Load bounded LAMMPS constraint fixture")
      .setInputFiles(`${LAMMPS_FIXTURES}/two-bond-real.constraint.json`);
    await expect(page.getByText("No applicable checks").first()).toBeVisible();
    await expect(page.getByText(/No implemented check applied to this input/)).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "two-bond-real.constraint.json" }),
    ).toBeVisible();
  });

  test("malformed raw OpenMM XML returns a bounded parse error", async ({ page }) => {
    await page.goto("/");
    await page.getByLabel("Load OpenMM System XML and optional PDB files").setInputFiles({
      name: "broken.xml",
      mimeType: "application/xml",
      buffer: Buffer.from("<System"),
    });
    await expect(page.getByRole("heading", { name: /input could not be loaded/i })).toBeVisible();
    await expect(page.getByText(/invalid OpenMM System XML/)).toBeVisible();
  });

  test("demo: impossible triangle executes bundled WASM and renders a fail report", async ({
    page,
  }) => {
    for (const theme of ["dark", "light"] as const) {
      await page.goto("/");
      await setTheme(page, theme);
      await loadDemo(page, "Impossible triangle");
      await expect(page.getByText("Showing explicitly selected stored result")).toHaveCount(0);
      await expect(page.getByText("Impossible constrained triangle")).toBeVisible();
      await expect(page.getByText("anchored Gram matrix is positive semidefinite")).toBeVisible();
      await expect(page.getByText("[object Object]")).toHaveCount(0);
      const canvas = page.locator('[role="img"][aria-label^="3D model:"] canvas');
      const fallback = page.getByRole("img", { name: /Molecular viewer unavailable/i });
      await expect(canvas.or(fallback)).toBeVisible({ timeout: 10_000 });
      await page.screenshot({ path: `${SHOTS}/report-${theme}.png`, fullPage: true });
    }
  });

  test("3D viewer repaints when the theme changes", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.addInitScript(() => localStorage.setItem("cg-theme", "dark"));
    await page.goto("/");
    await loadDemo(page, "Impossible triangle");
    const canvas = page.locator('[role="img"][aria-label^="3D model:"] canvas');
    await expect(canvas).toBeVisible({ timeout: 10_000 });
    const dark = await canvas.screenshot();

    await page.getByRole("button", { name: "Switch to light theme" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    await expect
      .poll(
        async () => {
          try {
            return (await canvas.screenshot()).equals(dark);
          } catch {
            return true;
          }
        },
        { timeout: 5_000 },
      )
      .toBe(false);
  });

  test("demo: valid triangle reports bounded clean coverage", async ({ page }) => {
    await page.goto("/");
    await loadDemo(page, "Valid triangle");
    await expect(page.getByRole("heading", { name: "valid-triangle" })).toBeVisible();
    await expect(page.getByText("No covered violation found").first()).toBeVisible();
    await expect(page.getByText(/Examined 1 complete constraint triangles/)).toBeVisible();
  });

  test("demo: degenerate triangle warns", async ({ page }) => {
    await page.goto("/");
    await loadDemo(page, "Degenerate triangle");
    await expect(page.getByText("Degenerate constrained triangle")).toBeVisible();
    await expect(page.getByText("Warning").first()).toBeVisible();
  });

  test("file load: a demo copy executes bundled WASM without stored fallback", async ({ page }) => {
    await page.goto("/");
    await page
      .getByLabel("Load constraint graph JSON file")
      .setInputFiles(`${ASSETS}/upload-demo-copy.graph.json`);
    await expect(page.getByRole("heading", { name: "impossible-triangle" })).toBeVisible();
    await expect(page.getByText("Impossible constrained triangle")).toBeVisible();
    await expect(page.getByText("Showing explicitly selected stored result")).toHaveCount(0);
  });

  test("file load: an arbitrary valid graph executes bundled WASM", async ({ page }) => {
    await page.goto("/");
    await page
      .getByLabel("Load constraint graph JSON file")
      .setInputFiles(`${ASSETS}/arbitrary-valid.graph.json`);
    await expect(page.getByText("No applicable checks").first()).toBeVisible();
    await expect(page.getByText(/No implemented check applied to this input/)).toBeVisible();
    await expect(page.getByText("Showing explicitly selected stored result")).toHaveCount(0);
    await page.screenshot({ path: `${SHOTS}/state-arbitrary-wasm.png`, fullPage: true });
  });

  test("large clean models do not start the full 3D/table render by default", async ({ page }) => {
    const graph = {
      schema_version: "constraintguard-graph-v0",
      source: {
        name: "large-clean-model",
        format: "constraintguard-test",
        sha256: "0".repeat(64),
        engine: "OpenMM",
        engine_version: "test",
      },
      atoms: Array.from({ length: 2_001 }, (_, id) => ({
        id,
        element: "C",
        position_nm: [id, 0, 0],
      })),
      constraints: [],
    };
    await page.goto("/");
    await page.getByLabel("Load constraint graph JSON file").setInputFiles({
      name: "large-clean.graph.json",
      mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify(graph)),
    });
    await expect(page.getByText("No applicable checks").first()).toBeVisible();
    await expect(page.getByText(/No implemented check applied to this input/)).toBeVisible();
    await expect(page.getByText("Full model view paused")).toBeVisible();
    await expect(page.getByRole("button", { name: "Render full model" })).toBeVisible();
  });

  test("stored reference is used only after explicit selection", async ({ page }) => {
    await page.goto("/");
    await expect(
      page.getByRole("button", { name: "Stored result: Impossible triangle" }),
    ).toBeHidden();
    await page.getByText("Fixture reference data (advanced)").click();
    await page.getByRole("button", { name: "Stored result: Impossible triangle" }).click();
    await expect(page.getByText("Showing explicitly selected stored result")).toBeVisible();
    await expect(page.getByText("Impossible constrained triangle")).toBeVisible();
  });

  test("rejection: malformed JSON is refused with the schema path", async ({ page }) => {
    await page.goto("/");
    await page.getByLabel("Load constraint graph JSON file").setInputFiles(`${ASSETS}/broken.json`);
    await expect(page.getByRole("heading", { name: /input could not be loaded/i })).toBeVisible();
    await expect(page.getByText(/Not valid JSON/)).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/state-invalid.png`, fullPage: true });
  });

  test("export: diagnostic and reproducibility bundle download and re-validate", async ({
    page,
  }) => {
    await page.goto("/");
    await loadDemo(page, "Impossible triangle");
    await expect(page.getByText("Impossible constrained triangle")).toBeVisible();

    const diagDownload = page.waitForEvent("download");
    await page.getByRole("button", { name: "Diagnostic JSON" }).click();
    const diag = await diagDownload;
    const diagPath = resolve(RECEIPTS, "exported-diagnostic.json");
    await diag.saveAs(diagPath);
    const diagJson = JSON.parse(readFileSync(diagPath, "utf8"));
    expect(diagJson.schema_version).toBe("constraintguard-diagnostic-v0");
    expect(diagJson.summary.status).toBe("fail");
    expect(diagJson.run_id).toMatch(/^browser-/);
    expect(diagJson.created_at).not.toBe("1970-01-01T00:00:00Z");
    expect(Number.isNaN(Date.parse(diagJson.created_at))).toBe(false);

    const bundleDownload = page.waitForEvent("download");
    await page.getByRole("button", { name: "Repro bundle" }).click();
    const bundle = await bundleDownload;
    const bundlePath = resolve(RECEIPTS, "exported-bundle.json");
    await bundle.saveAs(bundlePath);
    const bundleJson = JSON.parse(readFileSync(bundlePath, "utf8"));
    expect(bundleJson.schema_version).toBe("constraintguard-repro-v0");
    expect(bundleJson.input_graph.schema_version).toBe("constraintguard-graph-v0");
    expect(bundleJson.diagnostic_result.summary.status).toBe("fail");
    expect(bundleJson.checker.source).toBe("wasm");
  });

  test("keyboard: a finding can be focused and selected without a mouse", async ({ page }) => {
    await page.goto("/");
    await loadDemo(page, "Impossible triangle");
    const focusBtn = page.getByRole("button", { name: /Focus .* in the 3D model/ }).first();
    await focusBtn.focus();
    await expect(focusBtn).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(focusBtn).toHaveAttribute("aria-pressed", "true");
  });

  test("state: worker failure", async ({ page }) => {
    await page.goto("/?wasm=fail");
    await expect(page.getByRole("heading", { name: "Checker worker failed" })).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/state-worker-error.png`, fullPage: true });
  });

  test("a11y: no serious or critical axe violations in light or dark", async ({ page }) => {
    const receipt: Record<string, unknown> = {};
    const failures: string[] = [];
    await page.emulateMedia({ reducedMotion: "reduce" });
    for (const theme of ["light", "dark"] as const) {
      await page.goto("/");
      await setTheme(page, theme);
      await loadDemo(page, "Impossible triangle");
      await expect(page.getByText("Impossible constrained triangle")).toBeVisible();
      await page.waitForTimeout(150);
      const results = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
        .analyze();
      const serious = results.violations.filter(
        (v) => v.impact === "serious" || v.impact === "critical",
      );
      receipt[theme] = {
        totalViolations: results.violations.length,
        seriousOrCritical: serious.length,
        violations: results.violations.map((v) => ({ id: v.id, impact: v.impact })),
      };
      if (serious.length > 0) failures.push(`${theme}: ${serious.map((s) => s.id).join(",")}`);
    }
    writeFileSync(`${RECEIPTS}/a11y-report.json`, JSON.stringify(receipt, null, 2));
    expect(failures, failures.join(" | ")).toHaveLength(0);
  });

  test("perf: interaction latency stays well under 200ms (INP proxy)", async ({ page }) => {
    await page.goto("/");
    await loadDemo(page, "Impossible triangle");
    const btn = page.getByRole("button", { name: /Focus .* in the 3D model/ }).first();
    await btn.waitFor();
    const latency = await page.evaluate(async () => {
      const el = document.querySelector<HTMLButtonElement>('[aria-label^="Focus"]');
      if (!el) return -1;
      const start = performance.now();
      el.click();
      await new Promise<void>((r) => requestAnimationFrame(() => requestAnimationFrame(() => r())));
      return performance.now() - start;
    });
    writeFileSync(
      `${RECEIPTS}/perf-report.json`,
      JSON.stringify({ interaction: "select-finding", latencyMs: latency, budgetMs: 200 }, null, 2),
    );
    expect(latency).toBeGreaterThanOrEqual(0);
    expect(latency).toBeLessThan(200);
  });
});
