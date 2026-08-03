import { FileArrowUpIcon } from "@phosphor-icons/react";
import { type DragEvent, useCallback, useRef, useState } from "react";

/*
  Whole-window drag & drop for supported source files. The overlay is decorative feedback;
  the accessible path to load a file is the file-picker button, so the drop
  target itself needs no keyboard handler.
*/
export function useFileDrop(onFiles: (files: File[]) => void) {
  const [dragging, setDragging] = useState(false);
  const depth = useRef(0);

  const onDragEnter = useCallback((e: DragEvent) => {
    if (!Array.from(e.dataTransfer.types).includes("Files")) return;
    e.preventDefault();
    depth.current += 1;
    setDragging(true);
  }, []);

  const onDragOver = useCallback((e: DragEvent) => {
    if (Array.from(e.dataTransfer.types).includes("Files")) e.preventDefault();
  }, []);

  const onDragLeave = useCallback((e: DragEvent) => {
    e.preventDefault();
    depth.current -= 1;
    if (depth.current <= 0) {
      depth.current = 0;
      setDragging(false);
    }
  }, []);

  const onDrop = useCallback(
    (e: DragEvent) => {
      e.preventDefault();
      depth.current = 0;
      setDragging(false);
      const files = Array.from(e.dataTransfer.files ?? []);
      if (files.length > 0) onFiles(files);
    },
    [onFiles],
  );

  return { dragging, handlers: { onDragEnter, onDragOver, onDragLeave, onDrop } };
}

export function DropOverlay({ visible }: { visible: boolean }) {
  if (!visible) return null;
  return (
    <div
      aria-hidden
      className="fixed inset-3 z-50 flex items-center justify-center rounded-lg border-2 border-dashed border-accent bg-bg/80 backdrop-blur-sm"
    >
      <div className="flex flex-col items-center gap-2 text-accent-ink">
        <FileArrowUpIcon weight="bold" className="size-8" />
        <p className="font-medium text-ink">
          Drop XML + optional PDB, LAMMPS fixture, or graph JSON
        </p>
      </div>
    </div>
  );
}
