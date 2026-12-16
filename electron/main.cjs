'use strict';

const { app, BrowserWindow, dialog } = require('electron');
const path = require('node:path');
const fs = require('node:fs');

app.setName('SharriCore ERP 2026');

let backend = null;

app.whenReady().then(async () => {
  process.env.SHARRICORE_DATA_DIR = path.join(app.getPath('userData'), 'data');
  fs.mkdirSync(process.env.SHARRICORE_DATA_DIR, { recursive: true });

  // The embedded API binds loopback only. The browser UI has no Node privileges.
  backend = require('../src/server.js');
  const { server } = backend;
  server.once('error', async error => {
    await dialog.showMessageBox({ type: 'error', title: 'SharriCore did not start', message: 'Could not start the local application service.', detail: error.message });
    app.quit();
  });
  server.listen(0, '127.0.0.1', () => {
    const address = server.address();
    const origin = `http://127.0.0.1:${address.port}`;
    const win = new BrowserWindow({
      width: 1440,
      height: 920,
      minWidth: 360,
      minHeight: 600,
      show: false,
      title: 'SharriCore ERP 2026',
      backgroundColor: '#f3f5f8',
      autoHideMenuBar: true,
      webPreferences: {
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
        webSecurity: true
      }
    });
    win.once('ready-to-show', () => win.show());
    win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    win.webContents.on('will-navigate', (event, targetUrl) => {
      if (!targetUrl.startsWith(origin + '/') && targetUrl !== origin) event.preventDefault();
    });
    win.loadURL(`${origin}/`).catch(async error => {
      await dialog.showMessageBox({ type: 'error', title: 'SharriCore did not load', message: 'The local application interface could not be opened.', detail: error.message });
      app.quit();
    });
  });

  app.on('activate', () => {
    const windows = BrowserWindow.getAllWindows();
    if (windows.length === 0) app.quit();
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('before-quit', () => {
  if (!backend) return;
  try { backend.server.close(); } catch {}
  try { backend.db.close(); } catch {}
});
