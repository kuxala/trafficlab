import { useEffect, useState } from "react";
import type { Loaded } from "./types";

export const RUN = new URLSearchParams(window.location.search).get("run") ?? "demo";

export function runUrl(file: string): string {
  return `/data/${RUN}/${file}`;
}

/** Loads one contract file of the current run. A missing file is a normal state, not an error. */
export function useRunFile<T>(file: string): Loaded<T> {
  const [state, setState] = useState<Loaded<T>>({ status: "loading" });
  useEffect(() => {
    let cancelled = false;
    fetch(runUrl(file))
      .then((response) => (response.ok ? (response.json() as Promise<T>) : null))
      .then((data) => {
        if (!cancelled) setState(data === null ? { status: "missing" } : { status: "ready", data });
      })
      .catch(() => {
        if (!cancelled) setState({ status: "missing" });
      });
    return () => {
      cancelled = true;
    };
  }, [file]);
  return state;
}

export function useFileExists(file: string): boolean {
  const [exists, setExists] = useState(false);
  useEffect(() => {
    fetch(runUrl(file), { method: "HEAD" })
      .then((response) => setExists(response.ok))
      .catch(() => setExists(false));
  }, [file]);
  return exists;
}

export function formatClock(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
}
