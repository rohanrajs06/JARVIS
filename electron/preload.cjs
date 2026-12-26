const { contextBridge, ipcRenderer } = require("electron");

const ALLOWED_CHANNELS = new Set(["jarvis:get-version", "jarvis:get-platform"]);

contextBridge.exposeInMainWorld("jarvisDesktop", {
  getVersion: () => {
    if (!ALLOWED_CHANNELS.has("jarvis:get-version")) return null;
    return ipcRenderer.invoke("jarvis:get-version");
  },
  getPlatform: () => {
    if (!ALLOWED_CHANNELS.has("jarvis:get-platform")) return null;
    return ipcRenderer.invoke("jarvis:get-platform");
  },
});
