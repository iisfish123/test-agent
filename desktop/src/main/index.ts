import { app, BrowserWindow, dialog, ipcMain } from "electron";
import { join } from "node:path";
import { homedir } from "node:os";
import { readdir } from "node:fs/promises";
import { electronApp, is, optimizer } from "@electron-toolkit/utils";
import { ensureDataRoot } from "./dataRoot";
import { SessionStore } from "./sessionStore";

function registerIpcHandlers(): void {
  ipcMain.handle("fs:homeDir", () => homedir());

  ipcMain.handle("fs:listDir", async (_event, dirPath: string) => {
    const entries = await readdir(dirPath, { withFileTypes: true });
    return entries
      .map((entry) => ({
        name: entry.name,
        path: join(dirPath, entry.name),
        isDirectory: entry.isDirectory()
      }))
      .sort(
        (a, b) =>
          Number(b.isDirectory) - Number(a.isDirectory) || a.name.localeCompare(b.name)
      );
  });

  ipcMain.handle("dialog:selectDirectory", async () => {
    const result = await dialog.showOpenDialog({ properties: ["openDirectory"] });
    if (result.canceled || !result.filePaths.length) return null;
    return result.filePaths[0];
  });

  const sessions = new SessionStore();

  ipcMain.handle("sessions:list", () => sessions.list());
  ipcMain.handle("sessions:readMessages", (_event, id: string) => sessions.readMessages(id));
  ipcMain.handle("sessions:saveMeta", (_event, meta) => sessions.saveMeta(meta));
  ipcMain.handle("sessions:appendMessage", (_event, id: string, message) =>
    sessions.appendMessage(id, message)
  );
  ipcMain.handle("sessions:delete", (_event, id: string) => sessions.delete(id));
}

function createWindow(): void {
  const mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    minWidth: 960,
    minHeight: 640,
    show: false,
    autoHideMenuBar: true,
    webPreferences: {
      preload: join(__dirname, "../preload/index.mjs"),
      sandbox: false
    }
  });

  mainWindow.on("ready-to-show", () => {
    mainWindow.show();
  });

  if (is.dev && process.env.ELECTRON_RENDERER_URL) {
    mainWindow.loadURL(process.env.ELECTRON_RENDERER_URL);
  } else {
    mainWindow.loadFile(join(__dirname, "../renderer/index.html"));
  }
}

app.whenReady().then(async () => {
  electronApp.setAppUserModelId("com.test-agent.desktop");

  await ensureDataRoot();
  registerIpcHandlers();

  app.on("browser-window-created", (_, window) => {
    optimizer.watchWindowShortcuts(window);
  });

  createWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});
