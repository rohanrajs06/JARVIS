const { app, BrowserWindow, Menu, Tray, ipcMain, nativeImage } = require("electron");
const { spawn } = require("child_process");
const http = require("http");
const path = require("path");
const fs = require("fs");

const ROOT_DIR = path.resolve(__dirname, "..");
let mainWindow = null;
let backendProcess = null;
let tray = null;

ipcMain.handle("jarvis:get-version", () => app.getVersion());
ipcMain.handle("jarvis:get-platform", () => process.platform);

function startBackend() {
  const venvPython = path.join(ROOT_DIR, ".venv", "Scripts", "python.exe");
  const pythonCmd = fs.existsSync(venvPython) ? venvPython : "python";
  backendProcess = spawn(
    pythonCmd,
    ["-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"],
    { cwd: ROOT_DIR, stdio: "ignore", windowsHide: true },
  );
}

function waitForBackend(retries = 20) {
  return new Promise((resolve) => {
    const attempt = (remaining) => {
      const req = http.get("http://127.0.0.1:8000/api/health", (res) => {
        res.resume();
        resolve(res.statusCode === 200);
      });
      req.on("error", () => {
        if (remaining <= 0) {
          resolve(false);
          return;
        }
        setTimeout(() => attempt(remaining - 1), 250);
      });
      req.setTimeout(500, () => {
        req.destroy();
      });
    };
    attempt(retries);
  });
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1360,
    height: 860,
    minWidth: 960,
    minHeight: 680,
    backgroundColor: "#020711",
    title: "JARVIS Personal AI OS",
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      preload: path.join(__dirname, "preload.cjs"),
    },
  });

  mainWindow.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  mainWindow.webContents.on("will-navigate", (event, url) => {
    if (!url.startsWith("http://127.0.0.1:5173") && !url.startsWith("file://")) {
      event.preventDefault();
    }
  });

  const devUrl = process.env.JARVIS_DEV_URL;
  const distIndex = path.join(ROOT_DIR, "frontend", "dist", "index.html");

  if (devUrl) {
    mainWindow.loadURL(devUrl);
  } else if (fs.existsSync(distIndex)) {
    mainWindow.loadFile(distIndex);
  } else {
    mainWindow.loadURL("http://127.0.0.1:5173");
  }

  mainWindow.on("close", (event) => {
    if (!app.isQuitting && tray) {
      event.preventDefault();
      mainWindow.hide();
    }
  });
}

function createTray() {
  const icon = nativeImage.createEmpty();
  tray = new Tray(icon);
  const contextMenu = Menu.buildFromTemplate([
    { label: "Open JARVIS", click: () => mainWindow?.show() },
    {
      label: "Quit JARVIS",
      click: () => {
        app.isQuitting = true;
        app.quit();
      },
    },
  ]);
  tray.setToolTip("JARVIS Personal AI OS");
  tray.setContextMenu(contextMenu);
  tray.on("double-click", () => mainWindow?.show());
}

app.whenReady().then(async () => {
  startBackend();
  await waitForBackend();
  createWindow();
  createTray();
});

app.on("before-quit", () => {
  if (backendProcess) {
    backendProcess.kill();
    backendProcess = null;
  }
});
