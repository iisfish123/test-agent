/// <reference types="vite/client" />

import type { ElectronAPI } from "@electron-toolkit/preload";

export interface FsEntry {
  name: string;
  path: string;
  isDirectory: boolean;
}

export interface SessionMeta {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  cwd?: string;
}

export interface SessionMessage {
  key: string;
  role: "user" | "ai";
  content: string;
  thoughts?: unknown[];
}

export interface AppApi {
  fs: {
    homeDir: () => Promise<string>;
    listDir: (dirPath: string) => Promise<FsEntry[]>;
  };
  dialog: {
    selectDirectory: () => Promise<string | null>;
  };
  sessions: {
    list: () => Promise<SessionMeta[]>;
    readMessages: (id: string) => Promise<SessionMessage[]>;
    saveMeta: (meta: SessionMeta) => Promise<void>;
    appendMessage: (id: string, message: SessionMessage) => Promise<void>;
    delete: (id: string) => Promise<void>;
  };
}

declare global {
  interface Window {
    electron: ElectronAPI;
    api: AppApi;
  }
}
