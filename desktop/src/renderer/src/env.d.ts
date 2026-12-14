/// <reference types="vite/client" />

import type { ElectronAPI } from "@electron-toolkit/preload";

export interface FsEntry {
  name: string;
  path: string;
  isDirectory: boolean;
}

export interface AppApi {
  fs: {
    homeDir: () => Promise<string>;
    listDir: (dirPath: string) => Promise<FsEntry[]>;
  };
  dialog: {
    selectDirectory: () => Promise<string | null>;
  };
}

declare global {
  interface Window {
    electron: ElectronAPI;
    api: AppApi;
  }
}
