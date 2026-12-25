import { Upload } from "lucide-react";
import { useState } from "react";

// The dashed box for choosing a file. It uploads as soon as a file is chosen. The real
// file input covers the box but is invisible, so the keyboard, screen readers and
// dropping a file on it all work as usual.

const MAX_MB = 10; // the API refuses larger files too; asking here saves sending it first

type Props = {
  label: string;
  hint: string;
  accept: string; // the file types the picker offers; the API checks them again
  onFile: (file: File) => Promise<void>;
};

export function FileUpload({ label, hint, accept, onFile }: Props) {
  const [busy, setBusy] = useState(false);
  const [tooBig, setTooBig] = useState(false);

  async function choose(input: HTMLInputElement) {
    const file = input.files?.[0];
    if (!file) return;
    const big = file.size > MAX_MB * 1024 * 1024;
    setTooBig(big);
    if (!big) {
      setBusy(true);
      await onFile(file);
      setBusy(false);
    }
    input.value = ""; // so choosing the same file again counts as a new choice
  }

  return (
    <div className="upload">
      <span className="empty-icon"><Upload aria-hidden="true" /></span>
      <span className="upload-text">
        <b>{label}</b>
        {tooBig
          ? <small role="alert">This file is over {MAX_MB} MB. Choose a smaller one.</small>
          : <small>{hint}</small>}
      </span>
      <span className="btn btn-secondary btn-md" aria-hidden="true">{busy ? "Uploading…" : "Choose a file"}</span>
      <input type="file" aria-label={label} accept={accept} disabled={busy}
             onChange={(e) => choose(e.target)} />
    </div>
  );
}
