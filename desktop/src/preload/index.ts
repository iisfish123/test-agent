import { contextBridge, ipcRenderer } from "electron";
import { electronAPI } from "@electron-toolkit/preload";

export interface FsEntry {
  name: string;
  path: string;
  isDirectory: boolean;
}

const api = {
  fs: {
    homeDir: (): Promise<string> => ipcRenderer.invoke("fs:homeDir"),
    listDir: (dirPath: string): Promise<FsEntry[]> =>
      ipcRenderer.invoke("fs:listDir", dirPath)
  },
  dialog: {
    selectDirectory: (): Promise<string | null> =>
      ipcRenderer.invoke("dialog:selectDirectory")
  }
};

export type AppApi = typeof api;

if (process.contextIsolated) {
  try {
    contextBridge.exposeInMainWorld("electron", electronAPI);
    contextBridge.exposeInMainWorld("api", api);
  } catch (error) {
    console.error(error);
  }
} else {
  // @ts-expect-error electronAPI is intentionally exposed on window in non-isolated mode.
  window.electron = electronAPI;
  // @ts-expect-error api is intentionally exposed on window in non-isolated mode.
  window.api = api;
}
