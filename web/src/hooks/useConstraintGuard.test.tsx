import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { IMPORT_LIMITS } from "@/lib/import-limits";
import { useConstraintGuard } from "./useConstraintGuard";

class FakeWorker {
  static instances: FakeWorker[] = [];

  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: ((event: ErrorEvent) => void) | null = null;
  terminated = false;

  constructor() {
    FakeWorker.instances.push(this);
  }

  postMessage() {}

  terminate() {
    this.terminated = true;
  }
}

describe("useConstraintGuard worker invalidation", () => {
  beforeEach(() => {
    FakeWorker.instances = [];
    vi.stubGlobal("Worker", FakeWorker);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("terminates and invalidates a pending run before an early invalid selection", () => {
    const { result } = renderHook(() => useConstraintGuard());
    act(() => result.current.loadDemo("impossible-triangle"));
    const pending = FakeWorker.instances[0];

    act(() => result.current.loadOpenMMFiles([]));
    expect(pending.terminated).toBe(true);
    expect(result.current.state.phase).toBe("invalid");

    act(() => {
      pending.onmessage?.({
        data: { type: "result", raw: {}, elapsedMs: 1 },
      } as MessageEvent);
    });
    expect(result.current.state.phase).toBe("invalid");
  });

  it("terminates and invalidates a pending run before an oversized-file error", () => {
    const { result } = renderHook(() => useConstraintGuard());
    act(() => result.current.loadDemo("impossible-triangle"));
    const pending = FakeWorker.instances[0];
    const oversized = {
      name: "too-large.constraint.json",
      size: IMPORT_LIMITS.lammps + 1,
    } as File;

    act(() => result.current.loadLammpsFile(oversized));
    expect(pending.terminated).toBe(true);
    expect(result.current.state.phase).toBe("invalid");
  });
});
