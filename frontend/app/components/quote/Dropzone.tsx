import { useId, useRef, useState, type DragEvent } from "react";

import { fileSize } from "~/lib/quote/format";

type Props = {
  maxMb: number;
  disabled?: boolean;
  onFile: (file: File) => void;
  onReject: (message: string) => void;
  /** Defaults are for Gerber ZIPs; the 3D printing page passes model settings. */
  accept?: string;
  pattern?: RegExp;
  wrongTypeMessage?: string;
  title?: string;
  hint?: string;
};

const GERBER = {
  accept: ".zip,application/zip,application/x-zip-compressed",
  pattern: /\.zip$/i,
  wrongTypeMessage: "Please choose a .zip file containing your Gerber and drill files.",
  title: "Drag and drop your Gerber ZIP here",
  hint: "KiCad, Altium, EasyEDA or Eagle exports · .zip",
};

export function checkFile(file: File, maxMb: number, pattern: RegExp = GERBER.pattern, wrongType = GERBER.wrongTypeMessage): string | null {
  if (!pattern.test(file.name)) return wrongType;
  if (file.size > maxMb * 1024 * 1024) return `That file is ${fileSize(file.size)}. The limit is ${maxMb} MB.`;
  if (file.size === 0) return "That file is empty.";
  return null;
}

export function Dropzone({
  maxMb, disabled, onFile, onReject,
  accept = GERBER.accept, pattern = GERBER.pattern, wrongTypeMessage = GERBER.wrongTypeMessage,
  title = GERBER.title, hint = GERBER.hint,
}: Props) {
  const input = useRef<HTMLInputElement>(null);
  const hintId = useId();
  const [over, setOver] = useState(false);

  function take(files: FileList | null) {
    const file = files?.[0];
    if (!file) return;
    const problem = checkFile(file, maxMb, pattern, wrongTypeMessage);
    if (problem) onReject(problem);
    else onFile(file);
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setOver(false);
    if (!disabled) take(e.dataTransfer.files);
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={onDrop}
      className={`relative flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-8 text-center transition sm:p-10 ${
        over ? "border-accent bg-accent/5" : "border-line bg-surface"
      } ${disabled ? "opacity-60" : ""}`}
    >
      <svg viewBox="0 0 48 48" className="h-12 w-12 text-accent-text" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2">
        <rect x="6" y="10" width="36" height="28" rx="3" />
        <path d="M24 32V18M18 24l6-6 6 6" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="12" cy="16" r="1.5" fill="currentColor" />
        <circle cx="36" cy="32" r="1.5" fill="currentColor" />
      </svg>
      <div>
        <p className="font-semibold">{title}</p>
        <p id={hintId} className="text-sm text-muted">
          {hint} up to {maxMb} MB
        </p>
      </div>
      <button type="button" className="btn btn-primary" disabled={disabled} onClick={() => input.current?.click()} aria-describedby={hintId}>
        Choose file
      </button>
      <input
        ref={input}
        type="file"
        accept={accept}
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
        onChange={(e) => {
          take(e.target.files);
          e.target.value = "";
        }}
      />
    </div>
  );
}
