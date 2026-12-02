# RoboScope Recorder

> A Chrome browser extension that records user interactions and generates [Robot Framework](http://robotframework.org/) test scripts — with optional RoboScope integration for seamless test management.

**Based on [robotframework-recorder](https://github.com/viadee/robotframework-recorder)** (feature/ui-redesign branch), originally forked from [Robotcorder](https://github.com/sohwendy/Robotcorder) by @sohwendy.

## License

This extension is licensed under **GPL-3.0** (see [LICENSE](./LICENSE)).  
The RoboScope core application (backend/frontend) is licensed under Apache-2.0.  
See [NOTICE](./NOTICE) for full attribution details.

## Features

### Core Recording
- Record user actions (clicks, form inputs, selections) and generate `.robot` files
- Scan HTML pages for interactive elements
- Validate XPath selectors with visual highlights
- Choose between **SeleniumLibrary** or **Browser** (Playwright) keyword output
- Choose between **RPA** (Task) or **Testing** (Test Case) syntax
- Smart locator generation with configurable strategies (id, name, class, href, etc.)

### UI (Side Panel)
- Chrome Side Panel integration for non-intrusive recording
- Live preview of recorded actions during capture
- Structured keyword editor with named parameters
- Context menu for assertions, control structures, and keyword extraction
- Resource file export for reusable keywords

### RoboScope Integration
- Connect to a RoboScope server instance via API token (Options page)
- Select target project from the extension (Options page project dropdown)
- Stream recorded events to RoboScope backend in real-time (`POST /recordings/{id}/event`)
- Connection status indicator in popup (green = connected, grey = disconnected)
- Dual mode: works standalone (local .robot generation) or connected to RoboScope
- **Browser sessions** (RoboScope assistant, `docs/browser-session-protocol.md`): when the
  assistant runs a session in your own browser, the side panel's "RoboScope sessions" lists
  it. Open the target in a tab and click *Attach this tab* (offered only when the tab shows
  one of the target's addresses). The attached tab shows an orange frame and label and an
  `RS` badge on the extension icon; the assistant's steps (Go To, Click, Fill Text, Type Text,
  Press Keys, Select Options By, Check Checkbox, Hover, Get Text, Get Attribute, Wait For
  Elements State) and observations run in it. Click *Detach*, close the tab, or end the
  session in the chat to stop. The extension acts only on that tab, only within the target's
  addresses, only on commands from the configured server, and never runs code it receives.
- *Planned:* AI-enhanced keyword selection using rf-mcp keyword knowledge
- *Planned:* Save generated `.robot` files directly into RoboScope project repositories

## Development Setup

```bash
# Install dependencies
npm install

# Run linter
npm run lint

# Run unit tests
npm run test-local

# Run tests with coverage
npm run test-coverage

# Run E2E tests (requires Playwright browsers)
npm run test-e2e
```

### Load as unpacked extension

1. Go to `chrome://extensions`
2. Enable "Developer mode"
3. Click "Load unpacked" and select this `extension/` directory

## Architecture

```
extension/
├── manifest.json              # Chrome Extension Manifest v3 (side panel, context menus)
├── src/
│   ├── service-worker.js      # Background service worker entry (ES module)
│   ├── background.js          # Message hub, state management, script generation
│   ├── content.js             # DOM event listeners (click, change)
│   ├── context-menu.js        # Right-click context menu actions
│   ├── keyword-spec.js        # Structured keyword parameter definitions
│   ├── popup.html/js          # Side panel UI (recording, preview, settings)
│   ├── roboscope-client.js     # RoboScope API client (connection, recordings, events)
│   ├── browser-session.js     # Browser sessions: attach, command stream, results (service worker)
│   ├── session-executor.js    # Browser sessions: the keywords and observation in the page
│   ├── sessions-panel.js      # Browser sessions: the side panel's list, attach and detach
│   ├── options.html/js        # Settings page (locators + RoboScope connection)
│   ├── actions-view.html/js   # Recorded actions viewer/editor
│   ├── locator/               # Locator generation engine
│   │   ├── classifier.js      # Element type classification
│   │   ├── scanner.js         # DOM traversal
│   │   ├── tree-builder.js    # DOM path construction
│   │   └── xpath-locator.js   # XPath expression builder
│   └── translator/
│       └── robot-translator.js  # Action -> Robot Framework keyword mapping
├── assets/                    # Icons, CSS, theme
├── test/                      # Unit tests (Mocha/Chai) + E2E tests (Playwright)
└── vendors/                   # Third-party vendored code
```

## Original Authors

- [@sohwendy](https://github.com/sohwendy) (Robotcorder)
- [@xylix](https://github.com/xylix) (robotframework-recorder)
- [viadee Unternehmensberatung AG](https://www.viadee.de/)
