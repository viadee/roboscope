// Side panel — opens instantly on icon click (persistent setting)
chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true })
  .catch(err => console.warn('setPanelBehavior:', err));

// Background message handler (record, stop, scan, etc.)
import './background.js';

// RoboScope browser sessions: attach a tab, execute the server's commands in it
import { install as installBrowserSessions } from './browser-session.js';
installBrowserSessions();

// Context menus
import { createContextMenus, handleContextMenuClick } from './context-menu.js';

// Recreate menus on install and every SW start (they can vanish)
chrome.runtime.onInstalled.addListener(() => createContextMenus());
createContextMenus();
chrome.contextMenus.onClicked.addListener(handleContextMenuClick);
