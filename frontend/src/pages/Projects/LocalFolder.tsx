import { useRef, useState } from "react";
import type { Schemas } from "../../api/client";

type Entry = { file: File; path: string };
type Props = {
  disabled: boolean;
  onImport: (name: string, files: Schemas["LocalFile"][]) => Promise<void>;
};

const excluded =
  /^(node_modules|vendor|build|dist|venv|env|__pycache__|coverage|target|site-packages)$/i;
const maxBytes = 256 * 1024;
const field =
  "block mt-1 w-full rounded-md border border-slate-300 bg-white p-2 text-sm text-slate-900 focus:outline-blue-600";

function candidate(file: File): Entry[] {
  const [, ...parts] = file.webkitRelativePath.split("/");
  const path = parts.join("/");
  if (
    !/\.(py|js|ts|tsx|jsx|java|go|rb|php)$/.test(path) ||
    file.size > 65536 ||
    path.length > 240
  )
    return [];
  if (
    parts.some(
      (p) =>
        excluded.test(p) ||
        /^[. -]|[. ]$/.test(p) ||
        !/^[\p{L}\p{N}_ .()+@-]+$/u.test(p) ||
        /^(con|prn|aux|nul|com\d|lpt\d)(\.|$)/i.test(p),
    )
  )
    return [];
  return [{ path, file }];
}

export default function LocalFolder({ disabled, onImport }: Props) {
  const picker = useRef<HTMLInputElement>(null);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [name, setName] = useState("");
  const [total, setTotal] = useState(0);
  const [chosen, setChosen] = useState(new Set<string>());
  const [search, setSearch] = useState("");
  const [reading, setReading] = useState(false);
  const [error, setError] = useState("");
  const busy = reading || disabled;
  function selectFolder(files: File[]) {
    if (!files.length) return;
    const valid = files
      .flatMap(candidate)
      .sort((a, b) => a.path.localeCompare(b.path));
    const fits =
      valid.length <= 64 &&
      valid.reduce((sum, f) => sum + f.file.size, 0) <= maxBytes;
    setName(files[0].webkitRelativePath.split("/")[0].slice(0, 150));
    setEntries(valid);
    setTotal(files.length);
    setChosen(new Set(fits ? valid.map((entry) => entry.path) : []));
    setSearch("");
    setError(
      valid.length
        ? ""
        : "No eligible source files. Choose a folder containing supported files up to 64 KiB each.",
    );
  }
  const selected = entries.filter((entry) => chosen.has(entry.path));
  const bytes = selected.reduce((sum, entry) => sum + entry.file.size, 0);
  const over = bytes > maxBytes || selected.length > 64;
  const visible = entries.filter((entry) =>
    entry.path.toLowerCase().includes(search.toLowerCase()),
  );
  async function submit() {
    if (!selected.length || over || !name.trim() || busy) return;
    setReading(true);
    setError("");
    try {
      const files = await Promise.all(
        selected.map(async ({ file, path }) => {
          try {
            const content = new TextDecoder("utf-8", { fatal: true }).decode(
              await file.arrayBuffer(),
            );
            if (content.includes("\0")) throw Error();
            if (
              /(?:-----BEGIN [\w ]*PRIVATE KEY-----|\bgh[pousr]_[\w]{20,}|\b(?:password|api[_-]?key|access[_-]?token|client_secret)\s*[:=]\s*["'][^"']+["'])/i.test(
                content,
              )
            ) {
              throw new Error("sensitive");
            }
            return { path, content };
          } catch (e) {
            throw new Error(
              (e instanceof Error && e.message === "sensitive"
                ? "Possible secret. Exclude "
                : "Cannot read UTF-8 source. Check or exclude ") + path,
            );
          }
        }),
      );
      await onImport(name.trim(), files);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Folder import failed.");
    } finally {
      setReading(false);
    }
  }
  return (
    <section className="rounded-lg border border-blue-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="rounded-lg bg-sky-50 p-2.5 text-blue-700">
            <svg
              aria-hidden="true"
              width="24"
              height="24"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinejoin="round"
            >
              <path d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
              <path d="M3 10h18" />
            </svg>
          </span>
          <div>
            <h2 className="font-semibold text-slate-900">Local folder</h2>
            <p className="text-sm text-slate-500">
              Import source files from this computer.
            </p>
          </div>
        </div>
        <input
          hidden
          ref={(el) => {
            picker.current = el;
            el?.setAttribute("webkitdirectory", "");
          }}
          type="file"
          multiple
          aria-label="Select local folder"
          onChange={(event) => {
            selectFolder(Array.from(event.target.files ?? []));
            event.target.value = "";
          }}
        />
        <button
          type="button"
          disabled={busy}
          onClick={() => picker.current?.click()}
          className="rounded-md bg-blue-primary px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
        >
          {total ? "Change folder" : "Browse folders"}
        </button>
      </div>
      <p className="mt-3 text-xs leading-5 text-slate-500">
        Python, JavaScript, TypeScript, Java, Go, Ruby and PHP. Hidden files,
        dependencies and build folders are excluded.
      </p>
      {total > 0 && (
        <p className="mt-2 text-xs font-medium text-slate-600">
          {entries.length} eligible · {total - entries.length} excluded · 64 KiB
          per file
        </p>
      )}
      {entries.length > 0 && (
        <fieldset
          disabled={busy}
          className="mt-4 space-y-3 border-t border-slate-200 pt-3"
        >
          <label className="block text-sm font-medium text-slate-700">
            Project name
            <input
              className={field}
              value={name}
              maxLength={150}
              onChange={(e) => setName(e.target.value)}
            />
          </label>
          <div className="flex items-center justify-between gap-2 text-xs">
            <strong className={over ? "text-red-700" : "text-slate-700"}>
              {selected.length} / 64 files · {(bytes / 1024).toFixed(1)} / 256
              KiB
            </strong>
            <button
              className="text-blue-700 underline"
              onClick={() => setChosen(new Set())}
              type="button"
            >
              Clear selection
            </button>
          </div>
          {entries.length > 8 && (
            <input
              aria-label="Filter files"
              className={field}
              placeholder="Filter by file or folder…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          )}
          <div className="max-h-48 overflow-y-auto rounded-md border border-slate-200">
            {visible.slice(0, 300).map(({ path, file }) => (
              <label
                className="flex cursor-pointer items-center gap-3 border-b border-slate-100 px-3 py-2 text-xs hover:bg-sky-50"
                key={path}
              >
                <input
                  type="checkbox"
                  checked={chosen.has(path)}
                  onChange={() => {
                    const next = new Set(chosen);
                    if (next.has(path)) next.delete(path);
                    else next.add(path);
                    setChosen(next);
                    setError("");
                  }}
                />
                <span className="min-w-0 flex-1 break-all font-mono text-slate-700">
                  {path}
                </span>
                <span className="text-slate-500">
                  {(file.size / 1024).toFixed(1)} KiB
                </span>
              </label>
            ))}
            {visible.length > 300 && (
              <p className="p-2 text-xs text-slate-600">
                Showing 300 files. Narrow your filter to see the rest.
              </p>
            )}
            {!visible.length && (
              <p className="p-2 text-sm text-slate-600">No matches.</p>
            )}
          </div>
          {(!chosen.size || over) && (
            <p className="text-xs text-amber-800">
              Select up to 64 files totalling at most 256 KiB.
            </p>
          )}
          <p className="text-xs leading-5 text-slate-600">
            Only checked files are sent to your DevMind server when you import.
            They are saved as a snapshot. Exclude any private keys or
            credentials. Changes on disk are not synced.
          </p>
          <button
            type="button"
            disabled={!name.trim() || over || !selected.length || busy}
            onClick={() => void submit()}
            className="rounded-md bg-blue-primary px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            {reading ? "Importing…" : "Import project"}
          </button>
        </fieldset>
      )}
      {error && (
        <p
          className="mt-3 break-words rounded bg-red-50 p-3 text-sm text-red-700"
          role="alert"
        >
          {error}
        </p>
      )}
    </section>
  );
}
