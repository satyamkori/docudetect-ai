import React, { createContext, useContext, useState } from "react";

interface PendingUploadContextValue {
  pendingFile: File | null;
  setPendingFile: (file: File | null) => void;
}

const PendingUploadContext = createContext<PendingUploadContextValue | undefined>(undefined);

export function PendingUploadProvider({ children }: { children: React.ReactNode }) {
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  return (
    <PendingUploadContext.Provider value={{ pendingFile, setPendingFile }}>
      {children}
    </PendingUploadContext.Provider>
  );
}

export function usePendingUpload() {
  const ctx = useContext(PendingUploadContext);
  if (!ctx) throw new Error("usePendingUpload must be used inside PendingUploadProvider");
  return ctx;
}
