const MIB = 1024 * 1024;

export const IMPORT_LIMITS = {
  graph: 16 * MIB,
  openmmXml: 64 * MIB,
  pdb: 128 * MIB,
  lammps: 16 * MIB,
} as const;

export function oversizedFile(
  file: Pick<File, "name" | "size">,
  maximum: number,
  label: string,
): string | undefined {
  if (file.size <= maximum) return undefined;
  return `${label} "${file.name}" is ${(file.size / MIB).toFixed(1)} MiB; the browser limit is ${
    maximum / MIB
  } MiB`;
}
