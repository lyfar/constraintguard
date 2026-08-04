import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { basename, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

const here = dirname(fileURLToPath(import.meta.url));
const fixtures = resolve(here, "../../../fixtures/openmm");
const externalBaseURL = process.env.CONSTRAINTGUARD_E2E_BASE_URL;
const allowedOrigins = new Set([
  externalBaseURL ? new URL(externalBaseURL).origin : "http://localhost:4318",
]);

function receiptTime(): string {
  const epoch = Number(process.env.SOURCE_DATE_EPOCH);
  return Number.isFinite(epoch) ? new Date(epoch * 1000).toISOString() : new Date().toISOString();
}

test("raw OpenMM check makes no off-origin request and reruns offline", async ({
  context,
  page,
}, testInfo) => {
  const observedAllowed: string[] = [];
  const observedOffOrigin: string[] = [];
  context.on("request", (request) => {
    const url = new URL(request.url());
    if (url.protocol === "http:" || url.protocol === "https:") {
      if (allowedOrigins.has(url.origin)) {
        observedAllowed.push(`${url.origin}${url.pathname}`);
      } else {
        observedOffOrigin.push(url.toString());
      }
    }
  });

  const inputs = [
    resolve(fixtures, "impossible-triangle.system.xml"),
    resolve(fixtures, "impossible-triangle.pdb"),
  ];
  const rawInput = {
    systemXml: readFileSync(inputs[0], "utf8"),
    pdb: readFileSync(inputs[1], "utf8"),
  };
  let initialResult = "not-run";
  let offlineResult = "not-run";

  try {
    await page.goto("/");
    await page.getByLabel("Load OpenMM System XML and optional PDB files").setInputFiles(inputs);
    await expect(page.getByText("Impossible constrained triangle")).toBeVisible();
    initialResult = "pass";

    const workerUrl = observedAllowed.find((url) => url.includes("/assets/checker.worker-"));
    expect(workerUrl, "the built checker worker URL was not observed").toBeTruthy();
    const warmResult = await page.evaluate(
      async ({ url, systemXml, pdb }) => {
        const worker = new Worker(url, { type: "module" });
        (
          window as typeof window & { __constraintguardNoEgressWorker?: Worker }
        ).__constraintguardNoEgressWorker = worker;
        const send = (request: unknown, expected: string) =>
          new Promise<Record<string, unknown>>((resolveMessage, rejectMessage) => {
            const timeout = window.setTimeout(
              () => rejectMessage(new Error(`worker timed out waiting for ${expected}`)),
              5_000,
            );
            worker.onmessage = (event: MessageEvent<Record<string, unknown>>) => {
              if (event.data.type !== expected) {
                window.clearTimeout(timeout);
                rejectMessage(new Error(`worker returned ${String(event.data.type)}`));
                return;
              }
              window.clearTimeout(timeout);
              resolveMessage(event.data);
            };
            worker.onerror = (event) => rejectMessage(new Error(event.message));
            worker.postMessage(request);
          });
        const imported = await send(
          {
            type: "import_openmm",
            systemXml,
            pdb,
            systemName: "impossible-triangle.system.xml",
            pdbName: "impossible-triangle.pdb",
            engineVersion: "browser-no-egress",
          },
          "imported",
        );
        const checked = await send(
          {
            type: "check",
            graph: imported.raw,
            runId: "browser-no-egress-warm",
            createdAt: "2026-08-04T00:00:00Z",
          },
          "result",
        );
        return JSON.stringify(checked.raw);
      },
      { url: workerUrl ?? "", ...rawInput },
    );
    expect(warmResult).toContain("Impossible constrained triangle");

    await context.setOffline(true);
    const offlineResultBody = await page.evaluate(async ({ systemXml, pdb }) => {
      const worker = (window as typeof window & { __constraintguardNoEgressWorker?: Worker })
        .__constraintguardNoEgressWorker;
      if (!worker) throw new Error("preloaded no-egress worker is unavailable");
      const send = (request: unknown, expected: string) =>
        new Promise<Record<string, unknown>>((resolveMessage, rejectMessage) => {
          const timeout = window.setTimeout(
            () => rejectMessage(new Error(`offline worker timed out waiting for ${expected}`)),
            5_000,
          );
          worker.onmessage = (event: MessageEvent<Record<string, unknown>>) => {
            if (event.data.type !== expected) {
              window.clearTimeout(timeout);
              rejectMessage(new Error(`offline worker returned ${String(event.data.type)}`));
              return;
            }
            window.clearTimeout(timeout);
            resolveMessage(event.data);
          };
          worker.onerror = (event) => rejectMessage(new Error(event.message));
          worker.postMessage(request);
        });
      const imported = await send(
        {
          type: "import_openmm",
          systemXml,
          pdb,
          systemName: "impossible-triangle.system.xml",
          pdbName: "impossible-triangle.pdb",
          engineVersion: "browser-no-egress",
        },
        "imported",
      );
      const checked = await send(
        {
          type: "check",
          graph: imported.raw,
          runId: "browser-no-egress-offline",
          createdAt: "2026-08-04T00:00:01Z",
        },
        "result",
      );
      return JSON.stringify(checked.raw);
    }, rawInput);
    expect(offlineResultBody).toContain("Impossible constrained triangle");
    offlineResult = "pass";

    expect(
      observedOffOrigin,
      `off-origin requests were observed: ${observedOffOrigin.join(", ")}`,
    ).toEqual([]);
  } finally {
    const storage = await page.evaluate(async () => {
      const indexedDbNames =
        typeof indexedDB.databases === "function"
          ? (await indexedDB.databases()).map((database) => database.name ?? "")
          : [];
      const registrations =
        "serviceWorker" in navigator ? await navigator.serviceWorker.getRegistrations() : [];
      return {
        local_storage_keys: Object.keys(localStorage).sort(),
        session_storage_keys: Object.keys(sessionStorage).sort(),
        cache_names: "caches" in globalThis ? (await caches.keys()).sort() : [],
        indexed_db_names: indexedDbNames.filter(Boolean).sort(),
        service_worker_urls: registrations.map((item) => item.active?.scriptURL ?? "").sort(),
      };
    });
    const cookies = (await context.cookies()).map(({ name, domain, path }) => ({
      name,
      domain,
      path,
    }));
    const persistenceViolations = [
      ...storage.local_storage_keys
        .filter((key) => key !== "cg-theme")
        .map((key) => `unexpected localStorage key: ${key}`),
      ...storage.session_storage_keys.map((key) => `sessionStorage key: ${key}`),
      ...storage.cache_names.map((name) => `Cache Storage entry: ${name}`),
      ...storage.indexed_db_names.map((name) => `IndexedDB database: ${name}`),
      ...storage.service_worker_urls.map((url) => `service worker: ${url}`),
      ...cookies.map(({ name, domain }) => `cookie: ${domain}/${name}`),
      ...context.serviceWorkers().map((worker) => `Playwright service worker: ${worker.url()}`),
    ];
    const receipt = {
      schema_version: "constraintguard-browser-no-egress-v0",
      classification: "browser_no_egress_runtime_receipt",
      generated_at: receiptTime(),
      input_fixture_names: inputs.map((path) => basename(path)),
      raw_input_content_recorded: false,
      policy: {
        allowed_http_origins: [...allowedOrigins].sort(),
        off_origin_action: "observe_and_fail",
        note:
          "All HTTP(S) requests are observed and any URL outside the configured site origin fails this gate. " +
          "The second raw import and check run after Playwright sets the context offline.",
      },
      observed_allowed_requests: [...new Set(observedAllowed)].sort(),
      observed_off_origin_requests: [...new Set(observedOffOrigin)].sort(),
      initial_raw_import: initialResult,
      offline_rerun_in_preloaded_worker: offlineResult,
      storage: {
        ...storage,
        cookie_identifiers: cookies.sort((left, right) =>
          `${left.domain}/${left.name}`.localeCompare(`${right.domain}/${right.name}`),
        ),
        policy: {
          local_storage_allowlist: ["cg-theme"],
          all_other_persistent_surfaces: "must_be_empty",
        },
        violations: persistenceViolations,
        values_recorded: false,
      },
      service_workers_seen_by_playwright: context
        .serviceWorkers()
        .map((worker) => worker.url())
        .sort(),
    };
    const outputDirectory = process.env.CONSTRAINTGUARD_RECEIPT_DIR ?? testInfo.outputDir;
    mkdirSync(outputDirectory, { recursive: true });
    writeFileSync(
      resolve(outputDirectory, "browser-no-egress.json"),
      `${JSON.stringify(receipt, null, 2)}\n`,
    );
    expect(
      persistenceViolations,
      `undeclared browser persistence detected: ${persistenceViolations.join(", ")}`,
    ).toEqual([]);
  }
});
