"use client";

import { useState } from "react";
import { matchOriginals } from "./local-originals";

export function OriginalMatcher({ names }: { names: string[] }) {
  const [paths, setPaths] = useState<string[]>();
  const matches = paths && matchOriginals(names, paths);
  return (
    <details className="mt-3 text-sm">
      <summary className="cursor-pointer font-medium">Find picked RAW files on this computer</summary>
      <label className="mt-3 block">
        Choose a local folder to match picked filenames with RAW files. Only filenames are read.
        <input
          type="file"
          multiple
          {...{ webkitdirectory: "" }}
          className="mt-2 block"
          onChange={(event) =>
            setPaths(Array.from(event.target.files ?? [], (file) => file.webkitRelativePath || file.name))
          }
        />
      </label>
      {matches && (
        <details className="mt-2">
          <summary className="cursor-pointer">
            {matches.filter((row) => row.candidates.length === 1).length} of {names.length} picks have a
            single match
          </summary>
          <ul className="mt-2 max-h-64 overflow-auto">
            {matches.map(({ filename, candidates }, index) => (
              <li key={index} className="py-1">
                <strong>{filename}</strong> — {candidates.length > 1 && "Check these matches: "}
                {candidates.join(" · ") || "No RAW found"}
              </li>
            ))}
          </ul>
        </details>
      )}
    </details>
  );
}
