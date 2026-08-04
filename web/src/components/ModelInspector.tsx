import { WarningIcon } from "@phosphor-icons/react";
import { cn } from "@/lib/cn";
import type { Atom, Constraint } from "@/lib/diagnostic-schema";

function FlagCell({ flagged }: { flagged: boolean }) {
  if (!flagged) return <span className="text-ink-faint">·</span>;
  return (
    <span className="inline-flex items-center gap-1 text-sev-error" title="In flagged cluster">
      <WarningIcon weight="bold" className="size-3.5" aria-hidden />
      <span className="sr-only">flagged</span>
    </span>
  );
}

export function ModelInspector({
  atoms,
  constraints,
  badAtomIds,
  badConstraintIds,
}: {
  atoms: Atom[];
  constraints: Constraint[];
  badAtomIds: Set<number>;
  badConstraintIds: Set<string>;
}) {
  return (
    <div className="space-y-5">
      <section aria-label="Atoms">
        <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
          Atoms · {atoms.length}
        </h4>
        <p className="mb-2 text-[12px] text-ink-faint">
          PDB identity uses chain:residue:atom name when available.
        </p>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-[12.5px]">
            <thead>
              <tr className="border-b border-border text-left text-ink-faint">
                <th className="py-1.5 pr-3 font-medium">#</th>
                <th className="py-1.5 pr-3 font-medium">PDB identity</th>
                <th className="py-1.5 pr-3 font-medium">El</th>
                <th className="py-1.5 pr-3 font-medium">Position (nm)</th>
                <th className="py-1.5 font-medium">Flag</th>
              </tr>
            </thead>
            <tbody className="font-mono">
              {atoms.map((a) => {
                const flagged = badAtomIds.has(a.id);
                return (
                  <tr
                    key={a.id}
                    className={cn("border-b border-border/50", flagged && "bg-sev-error-soft/40")}
                  >
                    <td className="tnum py-1.5 pr-3 text-ink-muted">{a.id}</td>
                    <td className="py-1.5 pr-3 text-ink">{a.label ?? "—"}</td>
                    <td className="py-1.5 pr-3 text-ink-muted">{a.element}</td>
                    <td className="tnum py-1.5 pr-3 text-ink-muted">
                      {a.position.map((n) => n.toFixed(2)).join("  ")}
                    </td>
                    <td className="py-1.5">
                      <FlagCell flagged={flagged} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-label="Constraints">
        <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-faint">
          Constraints · {constraints.length}
        </h4>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-[12.5px]">
            <thead>
              <tr className="border-b border-border text-left text-ink-faint">
                <th className="py-1.5 pr-3 font-medium">ID</th>
                <th className="py-1.5 pr-3 font-medium">Atoms</th>
                <th className="py-1.5 pr-3 font-medium">Target</th>
                <th className="py-1.5 font-medium">Flag</th>
              </tr>
            </thead>
            <tbody className="font-mono">
              {constraints.map((c) => {
                const flagged = badConstraintIds.has(c.id);
                return (
                  <tr
                    key={c.id}
                    className={cn("border-b border-border/50", flagged && "bg-sev-error-soft/40")}
                  >
                    <td className="py-1.5 pr-3 text-ink">{c.id}</td>
                    <td className="tnum py-1.5 pr-3 text-ink-muted">{c.atom_ids.join("–")}</td>
                    <td className="tnum py-1.5 pr-3 text-ink-muted">
                      {c.target_distance} {c.unit ?? "nm"}
                    </td>
                    <td className="py-1.5">
                      <FlagCell flagged={flagged} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
