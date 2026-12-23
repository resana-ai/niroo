"use client";

import { createContext, type ReactNode, useContext } from "react";

const ReadOnlyContext = createContext(false);

export function ReadOnlyProvider({ value, children }: { value: boolean; children: ReactNode }) {
  return <ReadOnlyContext value={value}>{children}</ReadOnlyContext>;
}

export function useReadOnly(): boolean {
  return useContext(ReadOnlyContext);
}

export function Editable({ children, fallback }: { children: ReactNode; fallback?: ReactNode }) {
  return useReadOnly() ? (fallback ?? null) : children;
}
