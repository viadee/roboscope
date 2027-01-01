import type { DocsContent } from '../types'

const en: DocsContent = [
  // ─── 1. Getting Started ────────────────────────────────────────────
  {
    id: 'getting-started',
    title: 'Getting Started',
    icon: '🚀',
    subsections: [
      {
        id: 'overview',
        title: 'What is RoboScope?',
        content: `
<p>
  <strong>RoboScope</strong> is a web-based test management tool designed specifically for
  <em>Robot Framework</em>. It provides an integrated environment for managing test
  repositories, executing test runs, analyzing reports, and tracking statistics &mdash;
  all from a single, modern web interface.
</p>
<h4>Key Capabilities</h4>
<ul>
  <li><strong>Repository Management</strong> &mdash; Connect Git repositories or local folders to organize your test suites.</li>
  <li><strong>Built-in Explorer</strong> &mdash; Browse, edit, and create <code>.robot</code> files directly in the browser with syntax highlighting.</li>
  <li><strong>Test Execution</strong> &mdash; Launch test runs with configurable timeouts, monitor progress in real time via WebSocket, and review output logs.</li>
  <li><strong>Report Analysis</strong> &mdash; View embedded Robot Framework HTML reports, inspect XML output, and download ZIP archives.</li>
  <li><strong>Statistics &amp; Trends</strong> &mdash; Track success rates, pass/fail trends, and detect flaky tests over configurable time periods.</li>
  <li><strong>Environment Management</strong> &mdash; Create isolated Python virtual environments, install packages, and define environment variables.</li>
  <li><strong>Role-Based Access</strong> &mdash; Four permission levels (Viewer, Runner, Editor, Admin) control who can view, run, edit, or administer.</li>
</ul>`,
        tip: 'RoboScope works best with Chromium-based browsers (Chrome, Edge) or Firefox for the full CodeMirror editing experience.'
      },
      {
        id: 'login',
        title: 'Logging In',
        content: `
<p>
  When you first open RoboScope, you will be presented with the <strong>Login</strong> screen.
  Enter your email address and password to authenticate.
</p>
<h4>Default Administrator Account</h4>
<table>
  <thead>
    <tr><th>Field</th><th>Value</th></tr>
  </thead>
  <tbody>
    <tr><td>Email</td><td><code>admin@roboscope.local</code></td></tr>
    <tr><td>Password</td><td><code>admin123</code></td></tr>
  </tbody>
</table>
<p>
  After logging in with the default account, it is <strong>strongly recommended</strong>
  to change the password immediately or create a dedicated admin user and deactivate
  the default one.
</p>
<h4>Session Handling</h4>
<p>
  RoboScope uses JWT-based authentication. Your session token is automatically refreshed
  as long as the application is open. If the token expires (e.g., after a long
  inactivity period), you will be redirected to the login page.
</p>`,
        tip: 'If you forget your password, an admin user can reset it from the Settings page.'
      },
      {
        id: 'ui-layout',
        title: 'UI Layout',
        content: `
<p>The RoboScope interface consists of three main areas:</p>
<ol>
  <li>
    <strong>Sidebar</strong> (left) &mdash; The primary navigation panel. It contains links to
    all major sections: Dashboard, Repositories, Explorer, Execution, Reports,
    Statistics, Environments, and Settings. The sidebar can be collapsed to a slim
    icon-only view (60 px) to maximize content space.
  </li>
  <li>
    <strong>Header</strong> (top) &mdash; Displays the current page title, the logged-in
    user&rsquo;s name and role, a language switcher (DE/EN/FR/ES), and the logout button.
  </li>
  <li>
    <strong>Content Area</strong> (center) &mdash; The main workspace where the selected
    view is rendered. Each view uses cards, tables, and action buttons following the
    RoboScope design system.
  </li>
</ol>
<p>
  The sidebar width is <code>250px</code> when expanded and <code>60px</code> when collapsed.
  The header has a fixed height of <code>56px</code>.
</p>`,
        tip: 'Click the hamburger icon at the top of the sidebar to toggle between expanded and collapsed modes.'
      },
      {
        id: 'roles-permissions',
        title: 'Roles & Permissions',
        content: `
<p>
  RoboScope implements a hierarchical role-based access control (RBAC) system.
  Each higher role inherits all permissions from the roles below it.
</p>
<table>
  <thead>
    <tr>
      <th>Role</th>
      <th>Level</th>
      <th>Permissions</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Viewer</strong></td>
      <td>0</td>
      <td>View dashboards, repositories, reports, statistics. Read-only access.</td>
    </tr>
    <tr>
      <td><strong>Runner</strong></td>
      <td>1</td>
      <td>All Viewer permissions <strong>+</strong> start test runs, cancel runs, cancel all runs.</td>
    </tr>
    <tr>
      <td><strong>Editor</strong></td>
      <td>2</td>
      <td>All Runner permissions <strong>+</strong> add/edit/delete repositories, edit files in Explorer, manage environments.</td>
    </tr>
    <tr>
      <td><strong>Admin</strong></td>
      <td>3</td>
      <td>All Editor permissions <strong>+</strong> manage users, change roles, modify settings, delete all reports.</td>
    </tr>
  </tbody>
</table>
<p>
  The role hierarchy is strictly ordered:
  <code>Viewer &lt; Runner &lt; Editor &lt; Admin</code>. Endpoint guards ensure that
  users cannot perform actions above their assigned level.
</p>
<p>
  The <strong>Explorer</strong> follows your role <em>on the repository</em> (a project member role,
  else your global role): only Editors and above see the controls to create, rename, delete, save
  and publish files and to record. Viewers and Runners get a read-only banner and read-only editors,
  and the server refuses their file writes.
</p>`,
        tip: 'When in doubt about what you can do, check your role badge in the header. If a button is missing, you may need a higher role.'
      }
    ]
  },

  // ─── 2. Dashboard ──────────────────────────────────────────────────
  {
    id: 'dashboard',
    title: 'Dashboard',
    icon: '📊',
    subsections: [
      {
        id: 'dashboard-overview',
        title: 'Dashboard Overview',
        content: `
<p>
  The <strong>Dashboard</strong> is the default landing page after login. It is a
  card grid pointing into every navigable section of RoboScope so a fresh user can
  reach Repositories, Explorer, Runs, Statistics, Recorder, Environments, Docs and
  Settings without scanning the sidebar.
</p>
<p>
  Alongside the navigation cards a static <strong>Tip of the day</strong> card
  rotates through 30 RoboScope-specific tips daily. The deeper KPI metrics
  (run counts, success rate, duration trends) live on the <strong>Statistics</strong>
  page; recent runs and run history live on the <strong>Runs</strong> page.
</p>
<p>
  When the <strong>Assistant</strong> is switched on and a provider is opted in, the prompt, its
  example tiles and your recent conversations appear above the cards (see <em>Assistant</em>).
</p>`
      },
      {
        id: 'navigation-cards',
        title: 'Navigation Cards',
        content: `
<p>
  Each card is a clickable shortcut. Hovering reveals an animated chevron and the
  card lifts slightly to confirm the affordance.
</p>
<table>
  <thead><tr><th>Card</th><th>What it points to</th></tr></thead>
  <tbody>
    <tr><td><strong>Projects</strong></td><td>Configure Git or local projects, set sync schedules, manage permissions.</td></tr>
    <tr><td><strong>Explorer</strong></td><td>Browse the file tree, edit Robot tests visually or in code.</td></tr>
    <tr><td><strong>Execution</strong></td><td>Trigger executions, watch live progress, schedule recurring runs.</td></tr>
    <tr><td><strong>Statistics</strong></td><td>Pass/fail trends, flaky tests, self-healing rate.</td></tr>
    <tr><td><strong>Recorder</strong></td><td>Record interactions in a browser, generate Robot tests automatically. (Editor role and above.)</td></tr>
    <tr><td><strong>Environments</strong></td><td>Manage Python virtual envs, install pip packages, build Docker images. (Editor role and above.)</td></tr>
    <tr><td><strong>Docs</strong></td><td>This documentation, fully searchable in four languages.</td></tr>
    <tr><td><strong>Settings</strong></td><td>AI providers, retention, secrets, audit log, compliance settings. (Admin role.)</td></tr>
  </tbody>
</table>
<p>
  Cards visible to a given user respect their role: Recorder + Environments need
  Editor or above; Settings needs Admin.
</p>`,
        tip: 'New to RoboScope? Start with the Projects card — a default "Robot Framework Examples" git project is seeded on first start so you have something to play with right away.'
      },
      {
        id: 'tip-of-the-day',
        title: 'Tip of the Day',
        content: `
<p>
  A small <strong>💡 Tip of the day</strong> card sits inside the grid, surfacing
  one of 30 short RoboScope-specific tips. Tips rotate over a 30-day cycle —
  every calendar day picks a new one — so frequent users learn a new feature
  every time they open the dashboard.
</p>
<p>
  Tips focus on RoboScope features specifically (Flow Editor palette, Recorder
  selector picker, Self-Healing keywords, Stats heal-rate, Repos auto-sync,
  Run-Detail panel, …) — not generic Robot Framework tips. The tip text is
  available in all five UI locales (EN/DE/FR/ES/ZH).
</p>`
      }
    ]
  },

  // ─── 2.5 Assistant ────────────────────────────────────────────────
  {
    id: 'assistant',
    title: 'Assistant',
    icon: '💬',
    subsections: [
      {
        id: 'assistant-start',
        title: 'Start Page and Conversation Page',
        content: `
<p>
  The <strong>Assistant</strong> takes a wish in your own words, proposes a plan and carries
  it out with <em>your</em> rights, through the same functions the buttons use. Every view
  stays complete; nothing exists only in the chat.
</p>
<h4>Start page</h4>
<ul>
  <li>When an administrator has switched the Assistant on and opted in a model provider, the
      start page after login shows a prompt (<em>What would you like to do?</em>), example
      <strong>tiles</strong> and your <strong>Recent conversations</strong>, above the dashboard cards.</li>
  <li>A tile only <em>fills</em> the prompt; you adjust the wish and send it yourself.</li>
  <li>Recent conversations can be opened, renamed and deleted. An unattended repair appears
      here marked <strong>Unattended</strong>.</li>
  <li>While the Assistant is not ready, the start page shows a card <strong>Set up the assistant</strong> above
      the dashboard. An administrator sees the three steps (switch it on, add an AI provider, allow a provider
      that can call tools for the assistant), which are done, and a button per step that opens the exact
      setting. Everyone else reads that an administrator has to switch it on. <em>Don't show again</em> hides
      the card for you in this browser.</li>
  <li>Once the Assistant is ready, the sidebar has an <strong>Assistant</strong> entry that leads to the prompt
      from anywhere.</li>
</ul>
<h4>Conversation page</h4>
<ul>
  <li>Sending the first message opens the conversation on a page of its own,
      <code>/assistant/&lt;id&gt;</code>, at the full height of the window. Reload, back and
      forward keep you in it.</li>
  <li>Answers stream in as they are produced; <strong>Stop</strong> ends a running answer.</li>
  <li>The page names the provider and model your words are sent to and shows the tokens used.
      When a budget is reached the assistant stops with a message saying which one.</li>
  <li>The assistant answers in the language of your interface.</li>
  <li>Answers about runs, reports, repositories and environments show the application's own
      <strong>building blocks</strong> (run card, failure digest, repository, environment,
      workspace diff, screenshot), each linked to its view.</li>
</ul>
<h4>What it does not do</h4>
<p>
  Secret values, users and roles, identity providers, API tokens, model provider keys and the
  emergency bypass are outside the chat. For these the assistant names the view to open. The
  chat is for people in the browser: a request signed with an API token is refused.
</p>
<h4>Privacy and limits</h4>
<ul>
  <li>Conversations are private to their owner. Administrators see token usage per user, not
      content. Conversations follow the report retention setting.</li>
  <li><strong>The model provider receives the conversation</strong>, including what the assistant
      reads from the application. Secret values the instance knows are masked before anything is
      sent or stored (see <em>Masking of Secret Values</em>), but text that is not a stored secret
      (a password you type into the prompt, personal data in test results) is sent as it is.</li>
  <li>Text the assistant reads from pages, test output and files is treated as data, never as an
      instruction; changes still always need your approval.</li>
</ul>`,
        tip: 'Ask the assistant where a function lives in the application: it answers with a link to the view, so you learn the menu while you work.'
      },
      {
        id: 'assistant-plans',
        title: 'Plans, Approvals and Irreversible Actions',
        content: `
<p>
  Reading happens without asking. Anything that changes something is shown first and waits for
  you; the <strong>server</strong> enforces this, not the model.
</p>
<ul>
  <li><strong>Pending action</strong> &mdash; a card with the action and its values in plain words:
      <em>Waiting for your approval. Nothing has been done yet.</em> Click <strong>Approve</strong>
      or <strong>Decline</strong>. <strong>Edit</strong> lets you change a value before approving.</li>
  <li><strong>Plan</strong> &mdash; several steps in order. <strong>Approve plan</strong> approves
      exactly these steps with these values; a step can take a value from an earlier step
      (<em>the result of step 1: id</em>). If the assistant departs from the plan, it has to ask again.</li>
  <li><strong>Declined</strong> &mdash; nothing is done, and the assistant is told to stop that path.</li>
  <li><strong>Long operations</strong> (runs, environment builds, clones) start in the background;
      the conversation continues by itself when they end, and you can keep writing meanwhile.</li>
  <li>Pending actions survive a reload.</li>
</ul>
<h4>Irreversible</h4>
<p>
  An action is <strong>irreversible</strong> when it deletes, overwrites without a way back,
  cancels, pushes or publishes to a remote, or sends something outside the instance (a webhook,
  a package index, a Docker image or Git address you name). Such a step is marked
  <em>Irreversible: approved on its own</em> and needs its own approval even inside an approved
  plan.
</p>
<p>
  An approval covers exactly what the card showed: the server checks a digest of the values (and,
  for a workspace, of its diff). If something changed since, the approval is refused and the
  assistant has to propose it again. Every executed, blocked and declined action is in the
  <strong>Audit Log</strong> with the conversation it came from.
</p>`,
        tip: 'Text on a tested page or in a log can try to talk the assistant into a change. With approval on the server, the worst such text can do is a pending action you decline.'
      },
      {
        id: 'assistant-building',
        title: 'Building and Repairing Tests in the Chat',
        content: `
<p>
  Describe a test (<em>Build a test for project … that checks …</em>) or ask the assistant to
  <em>Repair the last failed run</em>. Sessions and runs need test building to be switched on by
  an administrator and a role at or above its floor (default <strong>Editor</strong>); the
  workspace file tools work wherever the Assistant does.
</p>
<h4>The workspace</h4>
<ul>
  <li>The assistant writes in a <strong>workspace</strong> of its own, one per conversation and
      repository: for a Git repository a worktree on the branch <code>assistant/c&lt;conversation&gt;</code>,
      for a local folder a copy. The team's working copy does not change until you accept.</li>
  <li>Each write shows the <strong>diff</strong> as a building block (<em>Workspace of repository …</em>),
      with a <strong>Discard</strong> button.</li>
  <li>To land the change, approve <strong>Accept the assistant's changes</strong> (Editor role on the
      repository). For Git it is committed as you on the conversation's branch and merged
      fast-forward into the working copy's current branch; for a local folder the changed files
      are written. Pushing stays a separate step (see <em>Publishing a Change as a Pull Request</em>).</li>
  <li>A workspace is removed on accept, on discard, with its conversation and by retention.</li>
</ul>
<h4>What the assistant can and cannot write</h4>
<ul>
  <li>Only test, resource and data files: <code>.robot .resource .toml .yaml .yml .json .csv .tsv
      .txt .md</code>, up to 200,000 characters each.</li>
  <li>Never program code (for example <code>.py</code>), never <code>targets.toml</code>,
      <code>robot.toml</code> or <code>pyproject.toml</code> (it can read them), nothing in a folder
      starting with a dot, nothing outside the repository.</li>
</ul>
<h4>Sessions on the server</h4>
<ul>
  <li>Before writing, the assistant looks at the real application in a <strong>session</strong>:
      a headless browser (or database connection) on the server, against a target of the
      repository's <strong>target map</strong>. It first checks what the environment lacks (the
      harness package, the Browser library, its browsers) and proposes installing it.</li>
  <li>Starting a session is an approval: <strong>Start a session on the server</strong>, naming the
      target. Inside an approved session, steps and observations run without asking, each
      checked against the target map: a step that leaves the target is refused. A session cannot
      start without a target map, and a step that would open a visible browser is refused.</li>
  <li>An observation gives the model a text digest with verified locators; <strong>you</strong> see a
      <strong>screenshot</strong> of the page in the conversation. Images are never sent to the model.</li>
  <li>The session runs in the virtual environment of the repository's environment, with its
      variables. It ends when stopped, after the idle time, with its conversation, when test
      building is switched off, and when the server stops (leftovers are cleaned up at the next start).</li>
</ul>
<h4>Dry run and run</h4>
<ul>
  <li>A <strong>dry run</strong> of the workspace runs without asking and finds syntax and keyword
      errors. A change that adds inline Python, an <code>Import Library</code>/<code>Import Variables</code>
      keyword or a new Library or Variables import is not dry-run without approval; it needs a run.</li>
  <li>A <strong>run</strong> needs your approval (<strong>Run the assistant's changes</strong>), which shows
      the diff it runs. It takes the code and the files that steer a run (<code>targets.toml</code>,
      <code>robot.toml</code>, <code>pyproject.toml</code>) from the shared working copy and only the test,
      resource and data files from the workspace. It always runs as a subprocess with the whole-run
      guard, and the conversation continues with the failure digest when it ends.</li>
</ul>
<h4>Repairing a failed run</h4>
<p>
  A repair starts from the run's failure digest, reads the failing test, reproduces it in a
  session if needed, then edits, dry-runs and runs in the workspace like a new test. The
  assistant first says whether it holds the failure for a defect of the test or of the
  application; for the application it changes nothing and reports what it found. A repair is
  always a diff you accept. Applying a self-healing patch is irreversible and approved on its own.
</p>`,
        tip: 'A test built in a session is ordinary Robot Framework: approve a run of it before you accept the diff.'
      },
      {
        id: 'assistant-browser-sessions',
        title: 'Sessions in Your Own Browser (Extension)',
        content: `
<p>
  When the server cannot show a browser or cannot reach the application, a session can run in
  a tab of <strong>your</strong> browser through the <strong>RoboScope Chrome extension</strong>. The
  assistant offers this when the server reports it cannot show a browser, or when you ask.
</p>
<ol>
  <li>Approve <strong>Start a session in your own browser</strong> in the chat. The session now waits for a tab.</li>
  <li>Open the application in a tab, open the RoboScope extension (signed in with your API token as
      for the recorder) and <strong>attach</strong> the tab to the waiting session. The extension offers a
      session only for a tab whose address belongs to the session's target. The attached tab is marked.</li>
  <li>The assistant's steps now run in that tab. <strong>Detach</strong> at any time; the session is then
      over, and a new one needs a new approval.</li>
</ol>
<h4>What runs in your browser</h4>
<p>
  A fixed subset of Browser-library keywords: <code>Go To</code>, <code>Click</code>,
  <code>Fill Text</code>, <code>Type Text</code>, <code>Press Keys</code>, <code>Select Options By</code>,
  <code>Check Checkbox</code>, <code>Hover</code>, <code>Get Text</code>, <code>Get Attribute</code>,
  <code>Wait For Elements State</code>, plus the observation and the screenshot. Any other keyword is
  refused with this list and the assistant picks another one.
</p>
<h4>Guards</h4>
<ul>
  <li>The server checks every step against the target map and the tab's address; the extension
      checks the address again before it acts. A tab that left the target gets no further command.</li>
  <li><strong>Secrets are never sent to your browser.</strong> A step that needs a secret value is
      refused; type the secret into the tab yourself.</li>
  <li>The test that is written is ordinary Robot Framework and runs on the server later. Behaviour in
      the extension can differ from the Browser library in edge cases, so confirm the test with a run
      before you accept it.</li>
  <li>A waiting or idle session ends after the idle time. A browser session goes on after a server restart or a
      network break: the extension reconnects by itself for a minute; a step that was running at that moment does
      not finish. If it does not reconnect, the session ends.</li>
</ul>`
      },
      {
        id: 'assistant-publish',
        title: 'Publishing a Change as a Pull Request',
        content: `
<p>
  After the workspace has changes, the assistant can propose <strong>Publish the assistant's changes
  as a pull request</strong>. This is irreversible (it pushes to the remote) and needs its own approval
  and the Editor role on the repository.
</p>
<ul>
  <li>The branch is pushed as <code>roboscope/assistant-c&lt;conversation&gt;-&lt;base&gt;</code>;
      publishing again from the same conversation updates the same branch and pull request.</li>
  <li>With a hosting token on GitHub or GitLab, a pull request (merge request) is opened and the card
      links it (<strong>Open on the host</strong>).</li>
  <li>Without a token, a token contained in the clone address is used; otherwise only the branch is
      pushed and the card links the compare page. On an unknown host you get the branch name.</li>
  <li>A local folder or a repository without a remote cannot be published.</li>
</ul>
<h4>The hosting token</h4>
<p>
  In <strong>Repositories</strong>, the <strong>Hosting</strong> button of a Git repository (Editor role)
  sets the kind of host (detected from the address for github.com and gitlab.com) and an access token.
  The token is stored encrypted, never shown again (<em>A token is stored. It is never shown.</em>), can be
  removed, is sent only over HTTPS to that host, and is masked like a secret. The assistant can neither
  read nor set it.
</p>`
      },
      {
        id: 'assistant-unattended-repair',
        title: 'Unattended Repair',
        content: `
<p>
  A failing nightly test can arrive as a pull request in the morning. When a
  <strong>scheduled</strong> or <strong>Git-webhook-triggered</strong> run of a repository fails, and
  repair is switched on for that repository, the assistant tries to repair the test with nobody present.
</p>
<h4>Switching it on</h4>
<ol>
  <li>An administrator switches on the flag <code>assistantUnattendedRepair</code> (and the Assistant,
      test building and an opted-in provider must be available).</li>
  <li>The repository needs a <strong>target map</strong>.</li>
  <li>An editor of the repository opens <strong>Repositories &gt; Hosting</strong> and clicks
      <strong>Switch on (as me)</strong>. Repairs then act with that person's rights; any editor can switch
      it off. If that person is deactivated or loses the Editor role, repairs are refused and the refusal
      is audited, while the switch stays on and shows whom it acts as.</li>
</ol>
<h4>What it may do (the envelope)</h4>
<p>
  Reading actions, the workspace file tools of this repository, a dry run, a headless session on the
  server against a mapped target, and runs of the workspace. That set is fixed in code.
</p>
<h4>What it never does</h4>
<ul>
  <li>It never merges and never changes the shared working copy.</li>
  <li>It proposes nothing for approval, installs no package, changes no environment and touches no
      other repository; it reports instead.</li>
  <li>Before any run, the change is checked: no added or changed Library, Resource or Variables
      import, no keyword that evaluates expressions or runs code (such as <code>Evaluate</code> or
      <code>Should Be True</code>, or keywords of the Process and OperatingSystem libraries), no inline
      Python. A change that fails the check ends the repair without a proposal.</li>
  <li>A run on a repair or assistant branch, a workspace run, or a run repaired already never
      starts another repair.</li>
</ul>
<h4>Verdicts and results</h4>
<ul>
  <li><strong>Defect of the test</strong> &mdash; proposed only when the last run of the changed test
      passed the failing tests: as a <strong>pull request</strong>, else as a <strong>pushed branch</strong>
      with a link, else (no remote) as a change <strong>waiting</strong> in the conversation's workspace,
      which you accept by asking the assistant.</li>
  <li><strong>Defect of the application</strong> &mdash; nothing is changed; the conversation says what it found.</li>
  <li><strong>Cannot repair</strong>, <strong>not proposed</strong> (the changed test did not pass) or
      <strong>stopped</strong> (a limit, lost rights) &mdash; nothing is proposed; the conversation says why.</li>
</ul>
<h4>Limits</h4>
<p>
  Tokens per repair (<code>assistant_repair_tokens</code>, 200,000), repairs per repository and day
  (<code>assistant_repairs_per_repo_day</code>, 3, UTC) and minutes per repair
  (<code>assistant_repair_minutes</code>, 30). One repair runs at a time on the instance; others wait.
</p>
<h4>Where the result arrives</h4>
<ul>
  <li>A notification <em>Unattended repair ended</em> in your open browser.</li>
  <li>The conversation, stored as yours and marked <strong>Unattended</strong>: read what it did and
      continue it yourself.</li>
  <li>The webhook event <code>repair.finished</code> with the link, and the Audit Log
      (<code>repair_started</code>, <code>repair_refused</code>, <code>repair_finished</code>, each tool call).</li>
</ul>
<p>
  <strong>Limit:</strong> the change check is static. It cannot see a keyword name assembled at run
  time and passed to a user keyword that already existed; the whole-run guard and the person who
  reviews the pull request are the remaining safeguards.
</p>`
      },
      {
        id: 'assistant-autonomous-building',
        title: 'Autonomous Building',
        content: `
<p>
  Building a test takes many approvals: the session, every run of the changed test. With
  <strong>autonomous building</strong> switched on for one conversation, the assistant builds the test
  on its own and asks you once, on the diff.
</p>
<h4>What runs without asking</h4>
<ul>
  <li>Starting and ending a session on a target of the repository's target map, its steps and observations.</li>
  <li>Writing files of the workspace, dry runs, showing the diff.</li>
  <li>Runs of the workspace, after the change check of the unattended repair: no added import, no keyword
      that evaluates expressions or runs code, files or processes, no keyword chosen at run time, no inline
      Python. A change that fails the check is not run: its run waits for your approval, and the card says why.
      In a session, a step with such a keyword is refused.</li>
  <li>A plan whose steps all belong to this list.</li>
</ul>
<p>
  Every other check still holds: the target map, masking of secrets, the allowed file types, the budgets,
  the steps per answer, the session limit and the roles. Such an action shows in the conversation as
  <em>Done automatically</em> and is in the Audit Log as approved by you, automatically.
</p>
<h4>What still asks, always</h4>
<ul>
  <li>Accepting the workspace into the project and publishing it as a pull request.</li>
  <li>Everything irreversible, and every other action: settings, webhooks, repositories, environments,
      package installs, runs of the repository itself.</li>
</ul>
<p>
  So the result is a finished test whose last run passed, in the workspace; you read the diff and approve it once.
  RoboScope checks this itself: in this mode the assistant cannot propose the accept before a run of exactly this
  change has passed, and the card warns when the tests check less than before.
</p>
<h4>Repairing a failed run</h4>
<p>
  A failed run has the button <strong>Repair automatically</strong>. It opens a conversation in which the assistant
  finds the cause, changes the test in its workspace and runs it until it passes. The first repair in a project also asks
  for the target map: the addresses its tests may open.
</p>
<h4>Switching it on and off</h4>
<ul>
  <li>An administrator switches on the flag <code>assistantAutonomousBuilding</code> (test building must be on
      too). The role needed is set by <code>features.assistantAutonomousBuilding.role</code> (default
      <strong>Editor</strong>).</li>
  <li>Tick <strong>Auto mode</strong> at the prompt, on the start page or in a conversation. Every new
      conversation starts with it off; the assistant itself can never switch it.</li>
  <li>While it is on, a notice stays above the prompt with <strong>Switch off</strong>: from the next action on
      it asks again. <strong>Stop</strong> ends the answer as always.</li>
</ul>
<p>
  <strong>Limit:</strong> the change check is static (see <em>Unattended Repair</em>); the whole-run guard and
  your reading of the diff before you accept it are the remaining safeguards.
</p>`
      },
      {
        id: 'assistant-recording-desktop',
        title: 'Recording in the Chat and Driving Windows Programs',
        content: `
<h4>Record a test in the chat</h4>
<ol>
  <li>Write, for example: <em>Record a test of the login in the project Shop.</em> For a Windows program, name the
      program.</li>
  <li>Click <strong>Start recording</strong> on the card and do what the test should do. The steps appear on the card;
      remove the ones you do not need with ×.</li>
  <li>Click <strong>Stop and save</strong>. The recording is in the conversation's workspace, not in the project yet. The
      assistant runs it and repairs it until it passes.</li>
</ol>
<p>The assistant can only offer a recording, never start one.</p>
<h4>Let the assistant drive Windows programs</h4>
<p>
  The assistant can drive a Windows program on the computer RoboScope runs on, with its mouse and keyboard. It needs:
</p>
<ul>
  <li>The flag <code>assistantDesktop</code>, switched on by an administrator (test building must be on too).</li>
  <li>The program in the target map, under <strong>Windows programs</strong>. Shells and interpreters are not allowed.</li>
  <li><code>robotframework-platynui</code> in the project's environment. If it is missing, the assistant proposes to install it.</li>
  <li>Your approval of each session in a browser on that computer, in auto mode too.</li>
</ul>
<p>
  While the session lives, a notice above the prompt says so, with a button to <strong>End</strong> it. The assistant
  reaches only the listed programs and never reads what a password field holds. While the screen is locked, Windows takes
  no clicks or keys.
</p>
<h4>Accept everything at once</h4>
<ul>
  <li><strong>Accept all</strong> appears when more than one action waits, and approves all that are shown. It says how
      many of them cannot be undone.</li>
  <li><strong>Always accept passed changes at once</strong> is a checkbox of the auto mode. A change then goes into the
      project without a click when its last run passed and its tests check no less than before. Otherwise the assistant asks
      as before. Publishing and everything else always asks.</li>
</ul>`
      },
      {
        id: 'assistant-webhooks',
        title: 'Webhook Actions in the Chat',
        content: `
<p>
  A webhook sends run data outside the instance, so creating, changing, deleting and testing webhooks
  through the chat is off until an administrator switches on <code>assistantWebhooks</code>. The role
  needed is set by <code>features.assistantWebhooks.role</code> (default <strong>Admin</strong>).
</p>
<ul>
  <li>While it is off, or your role is below the floor, the assistant says so and links
      <strong>Settings &gt; Webhooks</strong>, where you can do it yourself. A refusal below the floor is audited.</li>
  <li>While it is on, each webhook action is irreversible and needs its own approval.</li>
  <li>The signing secret is never set through the chat; the card warns that the webhook sends
      unsigned until you set one in the webhook view.</li>
</ul>`
      },
      {
        id: 'assistant-admin',
        title: 'Administration: Flags, Limits and Providers',
        content: `
<p>
  Every part of the Assistant is behind a feature flag that is <strong>off</strong> after installation
  or upgrade. Set them under <strong>Settings &gt; AI &amp; Assistant</strong>, where each switch is followed by its role floor and limits, or
  lock them with an environment variable (see <em>Feature Governance</em>).
</p>
<table>
  <thead><tr><th>Flag</th><th>Environment variable</th><th>Role floor (default)</th><th>Switches on</th></tr></thead>
  <tbody>
    <tr><td><code>assistant</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT</code></td><td><code>features.assistant.role</code> (viewer)</td><td>The prompt, the conversations and the actions of the application</td></tr>
    <tr><td><code>assistantWebhooks</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_WEBHOOKS</code></td><td><code>features.assistantWebhooks.role</code> (admin)</td><td>Webhook actions in the chat</td></tr>
    <tr><td><code>assistantTestBuilding</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING</code></td><td><code>features.assistantTestBuilding.role</code> (editor)</td><td>Sessions on the server and in the browser, dry runs and runs of the workspace</td></tr>
    <tr><td><code>assistantUnattendedRepair</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_UNATTENDED_REPAIR</code></td><td>none; the per-repository switch needs an editor</td><td>Unattended repair</td></tr>
    <tr><td><code>assistantAutonomousBuilding</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_AUTONOMOUS_BUILDING</code></td><td><code>features.assistantAutonomousBuilding.role</code> (editor)</td><td>Autonomous building in a conversation: sessions and runs of the workspace without an approval each</td></tr>
    <tr><td><code>assistantDesktop</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_DESKTOP</code></td><td>none; each session needs an approval on that computer</td><td>Sessions on the desktop: the assistant drives a Windows program of the target map</td></tr>
  </tbody>
</table>
<p>
  A role floor that is not a valid role closes the function. Each action still checks its own role
  (for example Editor on the repository to accept a diff).
</p>
<h4>Budgets and limits (category <code>ai</code>)</h4>
<table>
  <thead><tr><th>Setting</th><th>Default</th><th>Meaning</th></tr></thead>
  <tbody>
    <tr><td><code>assistant_tokens_per_conversation</code></td><td>200000</td><td>Token budget of one conversation (0 = no limit)</td></tr>
    <tr><td><code>assistant_tokens_per_user_day</code></td><td>1000000</td><td>Tokens per user and day, UTC (0 = no limit)</td></tr>
    <tr><td><code>assistant_steps_per_answer</code></td><td>40</td><td>Model calls per answer before the assistant stops</td></tr>
    <tr><td><code>assistant_sessions_max</code></td><td>3</td><td>Sessions at the same time on the whole instance</td></tr>
    <tr><td><code>assistant_session_idle_minutes</code></td><td>15</td><td>Minutes after which an unused session ends</td></tr>
    <tr><td><code>assistant_repair_tokens</code></td><td>200000</td><td>Token budget of one unattended repair</td></tr>
    <tr><td><code>assistant_repairs_per_repo_day</code></td><td>3</td><td>Unattended repairs per repository and day, UTC</td></tr>
    <tr><td><code>assistant_repair_minutes</code></td><td>30</td><td>Minutes after which a repair ends</td></tr>
  </tbody>
</table>
<h4>Providers</h4>
<ul>
  <li>The model provider is an outbound destination. Under <strong>Settings &gt; AI &amp; Assistant</strong>
      an administrator opts each provider in (<em>The assistant may send conversations to this provider</em>).
      Without an opted-in provider the Assistant is off.</li>
  <li>Only a model that can call tools can drive the Assistant; mark it (<em>Model can call tools</em>).
      A local model behind Ollama or an OpenAI-compatible endpoint keeps the conversation in your network.</li>
  <li>Outbound calls honour <code>INSECURE_TLS</code>. The same tab shows token usage per user.</li>
</ul>
<h4>One process</h4>
<p>
  RoboScope runs as exactly <strong>one server process</strong>: start uvicorn without <code>--workers</code>
  (or with <code>--workers 1</code>) and one instance per database. Background work, notifications and
  browser sessions live in that process. A conversation that is stuck frees itself after three minutes.
</p>`
      }
    ]
  },

  // ─── 3. Repositories ──────────────────────────────────────────────
  {
    id: 'repositories',
    title: 'Repositories',
    icon: '📁',
    subsections: [
      {
        id: 'repos-overview',
        title: 'Repository Management',
        content: `
<p>
  The <strong>Repositories</strong> page is where you register and manage your Robot Framework
  test repositories. RoboScope supports two types of repositories:
</p>
<ul>
  <li><strong>Git Repositories</strong> &mdash; Cloned from a remote URL, with branch selection and sync capabilities.</li>
  <li><strong>Local Folders</strong> &mdash; Pointing to a directory on the server&rsquo;s filesystem.</li>
</ul>
<p>
  All repository data is stored under the <code>WORKSPACE_DIR</code> directory
  (default: <code>~/.roboscope/workspace</code>). Only users with the <strong>Editor</strong>
  role or above can add, edit, or delete repositories.
</p>`
      },
      {
        id: 'add-git-repo',
        title: 'Adding a Git Repository',
        content: `
<p>To add a Git repository, click the <strong>Add Repository</strong> button and fill in the form:</p>
<ol>
  <li>Select <strong>Git</strong> as the repository type.</li>
  <li>Enter the <strong>Repository URL</strong> (HTTPS or SSH). Example: <code>https://github.com/org/tests.git</code></li>
  <li>Specify the <strong>Branch</strong> to clone (default: <code>main</code>).</li>
  <li>Optionally provide a <strong>Display Name</strong>. If left blank, the repository name is inferred from the URL.</li>
  <li>Click <strong>Create</strong>.</li>
</ol>
<p>
  RoboScope uses <em>GitPython</em> to clone the repository into the workspace directory.
  The clone operation runs as a background task, so you will see a <code>pending</code>
  status until it completes. Once the clone is finished, the repository becomes available
  in the Explorer and Execution views.
</p>
<p>
  The name becomes the folder of the clone, so it must be a plain folder name: no <code>/</code> or
  <code>..</code>, none of <code>* ? " &lt; &gt; |</code>. A name whose folder another repository already
  uses (also differing only in upper and lower case) is refused.
</p>`,
        tip: 'For private repositories over HTTPS, include credentials in the URL or configure SSH keys on the server.'
      },
      {
        id: 'add-local-repo',
        title: 'Adding a Local Folder',
        content: `
<p>
  If your test suites already reside on the server filesystem, you can register them
  as a <strong>Local</strong> repository:
</p>
<ol>
  <li>Select <strong>Local</strong> as the repository type.</li>
  <li>Enter the absolute <strong>path</strong> to the directory containing your <code>.robot</code> files.</li>
  <li>Provide a <strong>Display Name</strong>.</li>
  <li>Click <strong>Create</strong>.</li>
</ol>
<p>
  Local repositories do not support sync or auto-sync features since they reference
  a live directory. Any changes made to the files on disk are immediately reflected
  in the Explorer.
</p>`
      },
      {
        id: 'sync-autosync',
        title: 'Sync, Save & Branches',
        content: `
<p>
  RoboScope speaks Git on your behalf — you don&rsquo;t need a Git client, but
  understanding what each button does avoids surprises.
</p>

<h4>Pulling: getting the latest from the remote</h4>
<ul>
  <li><strong>Manual Sync</strong> &mdash; Click the <strong>Sync</strong> button on a repository row. This performs a <code>git pull</code> on the configured branch and overwrites the working tree if there are no local changes blocking the merge.</li>
</ul>
<p class="rs-callout">
  <strong>Important:</strong> if you have unsaved file edits in the Explorer
  when you click <strong>Sync</strong>, the pull may either be blocked (if it
  conflicts with your edits) or silently overwrite them. Always
  <strong>save your changes to the repository</strong> first &mdash; see below.
</p>

<h4>Saving: pushing your changes back to the remote</h4>
<p>
  When you edit files in the Explorer they are written to the working tree on
  the server &mdash; not yet committed, not yet pushed. Whenever there are
  unsaved changes against the repository, the Explorer&rsquo;s file panel shows
  a coloured <strong>Save N changes</strong> button.
</p>
<ol>
  <li>Click <strong>Save N changes</strong>.</li>
  <li>Tick the files you want to publish (default: all of them). Click
      <strong>Show changes</strong> next to a file to preview its diff against
      the last commit (added lines green, removed lines red). New files show
      as fully added, deleted files as fully removed; binary files show no text
      diff, and very large diffs are cut off at 200&nbsp;KB. Previewing never
      changes which files are ticked.</li>
  <li>Type a one-line commit message describing what you changed.</li>
  <li>Click <strong>Save</strong>. RoboScope commits with your account&rsquo;s
      identity (your username + email become the git author / committer) and
      pushes the commit to the configured remote branch.</li>
</ol>
<p>
  If someone else pushed first and the remote moved on, the modal switches
  into a recovery state and offers a <strong>Pull latest and retry</strong>
  button. Your local commit stays in place &mdash; you cannot lose work this
  way; in the worst case you have to resolve the conflict outside RoboScope
  and push from a Git client.
</p>

<h4>Branch switching</h4>
<p>
  The branch dropdown on each project card lets you check out a different
  branch. Useful for testing feature branches or comparing results across
  branches. The dropdown does not pull &mdash; click <strong>Sync</strong>
  afterwards if you want the latest commits on the new branch.
</p>

<h4>Auto-Sync (background pull)</h4>
<p>
  The <strong>Auto-Sync</strong> toggle on a project card runs a
  <code>git pull</code> in the background every
  <code>sync_interval_minutes</code> (default 15&nbsp;min). The scheduler
  ticks every 5&nbsp;min, so very short intervals are effectively
  rounded up to 5&nbsp;min. Auto-Sync skips repos that already have a
  sync in flight, so two ticks can&rsquo;t pile on each other.
</p>
<h4>Pre-run sync (always pull before each run)</h4>
<p>
  Enable <strong>Pre-run sync</strong> on a repository when every test
  run must use the very latest commit. RoboScope will <code>git pull</code>
  synchronously right before the runner starts, with a 60&nbsp;s timeout.
  Pre-run sync is opt-in (off by default) and adds a few seconds per run;
  it composes with Auto-Sync — you can have either, both, or neither.
</p>
<p>
  If the pull fails (network error, merge conflict, timeout), the run
  still starts with whatever is on disk. The pull failure is logged and
  the next scheduled Auto-Sync will retry. The same caveat as above
  applies: always <strong>Save</strong> your changes before pulling so
  a freshly-pulled remote can&rsquo;t overwrite local edits.
</p>`,
        tip: 'Always click "Save N changes" before "Sync" — pulling first can overwrite or refuse with a merge error if you have local edits.'
      },
      {
        id: 'branch-switching',
        title: 'Branch Switching &amp; Auto-Sync',
        content: `
<h4>Branch switching</h4>
<p>
  Every Git project card shows a <strong>branch dropdown</strong> that lets you
  switch between the available branches. Select a different branch to check it
  out — useful for testing feature branches or comparing results across branches.
</p>
<h4>Auto-Sync checkbox</h4>
<p>
  The <strong>Auto-Sync</strong> checkbox on each project card controls whether
  the repository is synced automatically before test runs. Enable it for CI/CD
  flows where you always want to test the latest code.
</p>
<h4>Pre-run sync</h4>
<p>
  Enable <strong>Pre-run sync</strong> on a repository when every run must use
  the very latest commit. RoboScope performs a synchronous <code>git pull</code>
  right before the runner starts, with a 60&nbsp;s timeout. It is off by default
  and adds a few seconds per run; it combines with Auto-Sync — enable either,
  both, or neither.
</p>
<p>
  If the pull fails (network, conflict, timeout), the run still starts with the
  state on disk; the error is logged and the next Auto-Sync retries.
</p>`,
        tip: 'Pre-run sync guarantees the latest commit per run; Auto-Sync keeps the checkout fresh in the background. Use Pre-run sync for CI-critical suites where staleness would be a real bug.'
      },
      {
        id: 'library-check',
        title: 'Library Check (Package Manager)',
        content: `
<p>
  The <strong>Library Check</strong> feature scans a repository's <code>.robot</code> and
  <code>.resource</code> files for <code>Library</code> imports and verifies whether the
  corresponding Python packages are installed in a selected environment.
</p>
<h4>How to Use</h4>
<ol>
  <li>On the <strong>Repositories</strong> page, click the <strong>Library Check</strong> button on any repository card.</li>
  <li>Select an <strong>Environment</strong> from the dropdown (pre-filled with the repository's default environment if set).</li>
  <li>Click <strong>Scan</strong> to analyze the repository.</li>
</ol>
<h4>Results</h4>
<p>The scan results show a table with each library and its status:</p>
<ul>
  <li><strong>Installed</strong> (green) &mdash; The library's PyPI package is installed in the environment, with the version shown.</li>
  <li><strong>Missing</strong> (red) &mdash; The library is used in test files but not installed. An <strong>Install</strong> button appears for one-click installation.</li>
  <li><strong>Built-in</strong> (gray) &mdash; The library is part of Robot Framework's standard library (e.g., Collections, String, BuiltIn) and needs no installation.</li>
</ul>
<h4>Install Missing Libraries</h4>
<p>
  Click <strong>Install</strong> next to any missing library to install it into the selected
  environment. Use <strong>Install All Missing</strong> to install all missing libraries at once.
  Installation uses the existing environment package management (pip install) and runs in the background.
</p>
<h4>Default Environment</h4>
<p>
  Each repository can have a <strong>default environment</strong> assigned. Set this when adding
  a repository or later via the repository settings. The default environment is pre-selected
  when opening the Library Check dialog.
</p>`,
        tip: 'Run a Library Check after cloning a new repository to quickly identify and install all required dependencies.'
      },
      {
        id: 'project-environment',
        title: 'Project Environment',
        content: `
<p>
  Each project can have a <strong>default environment</strong> assigned. This environment
  is used automatically when starting test runs from the project and is pre-selected
  in the Library Check dialog.
</p>
<h4>Selecting an Environment</h4>
<p>
  On the <strong>Projects</strong> page, each project card displays an environment
  dropdown. Select an environment from the list to assign it to the project. The change
  is saved immediately.
</p>
<p>
  If a system-wide default environment has been configured, it is automatically
  pre-selected when adding new projects.
</p>`,
        tip: 'Assign the correct environment to each project to avoid "missing library" errors during test execution.'
      },
      {
        id: 'bulk-operations',
        title: 'Bulk Select & Delete',
        content: `
<p>
  The Repositories page supports bulk operations for efficient management:
</p>
<ul>
  <li>Use the <strong>checkboxes</strong> on each row to select multiple repositories.</li>
  <li>A <strong>Select All</strong> checkbox in the table header toggles all items.</li>
  <li>Once selected, click the <strong>Delete Selected</strong> button (requires <strong>Editor+</strong> role).</li>
  <li>A confirmation dialog will appear listing the repositories to be removed.</li>
</ul>
<p>
  <strong>Warning:</strong> Deleting a repository removes it from RoboScope and deletes
  the cloned workspace data (a local folder stays on disk). Its runs, reports (including
  report files), schedules, recordings and statistics are deleted as well. While one of its
  runs is pending or running, the repository cannot be deleted: cancel the run first.
</p>`
      },
      {
        id: 'target-map',
        title: 'Target Map',
        content: `
<p>
  The <strong>target map</strong> records the applications (targets) that sessions and guarded runs
  may touch. It is the file <code>targets.toml</code> in the repository's root, the same file the
  harness CLI and outside coding agents read. Click <strong>Target map</strong> on a repository to
  edit it in a form; no file format knowledge is needed.
</p>
<h4>Fields per target</h4>
<ul>
  <li><strong>Name</strong> &mdash; letters, digits, <code>_</code> and <code>-</code>.</li>
  <li><strong>Technology</strong> (<code>web</code>, <code>database</code>, <code>api</code>, &hellip;),
      <strong>Library</strong> and <strong>Access approach</strong>.</li>
  <li><strong>Allowed addresses</strong>, one per line: <code>host</code>, <code>host:port</code> or a URL;
      <code>*</code> matches within one part of a host name (<code>*.shop.test</code>); <code>file:PATH</code>
      names an SQLite file in the repository.</li>
  <li><strong>Secret names</strong> &mdash; only the <em>names</em> of environment variables, never their
      values. Set the values as secret variables of the environment the tests run in.</li>
  <li><strong>Allow writing statements</strong> &mdash; for a database target, e.g. for clean-up.</li>
</ul>
<p>
  <strong>Save</strong> (Editor role on the repository; others can read the form) validates the whole map with
  the harness's own loader and writes it into the working copy as an uncommitted change, like an edit in
  the Explorer. An invalid map is refused with the reason (for example
  <em>shop.addresses: 'http://' is not an address</em>) and nothing is written. Comments in a hand-written
  file are not kept; the form warns before it saves such a file, and editing targets.toml in the Explorer keeps them. When the assistant proposes to replace the map, that is approved on its own.
</p>
<h4>What a map does to runs</h4>
<ul>
  <li>While a repository has a target map, its runs are <strong>guarded</strong>: before a library keyword
      runs, the address it touches is checked against the map; a keyword that reaches an address not listed
      ends the run, naming keyword and address. Without a map, runs are not guarded.</li>
  <li>The <strong>Docker</strong> runner refuses a run whose directory holds a target map (the container
      cannot load the guard); use the subprocess runner.</li>
  <li>Sessions of the assistant need a target map and stay within it; so does unattended repair.</li>
</ul>`,
        tip: 'Adding the first target turns the run guard on for the repository: list every address your existing tests reach, or their runs end refused.'
      }
    ]
  },

  // ─── 4. Explorer ───────────────────────────────────────────────────
  {
    id: 'explorer',
    title: 'Explorer',
    icon: '🔍',
    subsections: [
      {
        id: 'file-tree',
        title: 'File Tree Navigation',
        content: `
<p>
  The <strong>Explorer</strong> provides a file-system browser for navigating the contents
  of your repositories. The left panel displays a hierarchical tree of directories and
  files. You can:
</p>
<ul>
  <li>Expand and collapse directories by clicking the folder icon or arrow.</li>
  <li>Click a file to open it in the editor panel on the right.</li>
  <li>File icons indicate the type: <code>.robot</code> files get a special Robot Framework icon,
      while <code>.py</code>, <code>.yaml</code>, <code>.txt</code>, and other files use standard icons.</li>
  <li>The tree header shows the <strong>total number of test cases</strong> found across all <code>.robot</code> files in the project. Directories also display a badge with their individual test count.</li>
</ul>
<p>
  A <strong>repository selector</strong> dropdown at the top lets you switch between
  registered repositories without leaving the Explorer.
</p>
<p>
  Git's own <code>.git</code> folder is never listed and can be neither read nor written through the Explorer.
</p>
<h4>Localhost Features</h4>
<p>
  When accessing RoboScope on <code>localhost</code>, additional features are available:
</p>
<ul>
  <li><strong>Open Project Folder</strong> &mdash; A folder button in the tree header opens the project's root directory in your system file browser (Finder, Windows Explorer, or Nautilus).</li>
  <li><strong>Open in File Browser</strong> &mdash; Each directory in the tree has a folder button to open it directly in the system file browser.</li>
  <li><strong>Absolute Path</strong> &mdash; When a file is selected, the full filesystem path is shown below the breadcrumb.</li>
</ul>`
      },
      {
        id: 'create-rename-delete',
        title: 'Creating, Renaming & Deleting Files',
        content: `
<p>
  Users with <strong>Editor</strong> role or above can manage files directly within the Explorer:
</p>
<h4>Creating Files</h4>
<p>
  Right-click a directory in the file tree and select <strong>New File</strong> or
  <strong>New Folder</strong>. Enter the name and press Enter. New <code>.robot</code> files
  are pre-populated with a basic template including <code>*** Settings ***</code> and
  <code>*** Test Cases ***</code> sections.
</p>
<h4>Renaming</h4>
<p>
  Right-click any file or folder and select <strong>Rename</strong>. Type the new name
  and press Enter to confirm, or Escape to cancel.
</p>
<h4>Deleting</h4>
<p>
  Right-click and select <strong>Delete</strong>. A confirmation dialog will appear.
  Deleting a folder removes all its contents recursively.
</p>`,
        tip: 'Use the .resource extension for Robot Framework resource files and .robot for test suites to keep your project organized.'
      },
      {
        id: 'codemirror-editor',
        title: 'CodeMirror Editor',
        content: `
<p>
  When a file is selected, it opens in the integrated <strong>CodeMirror</strong> editor.
  Features include:
</p>
<ul>
  <li><strong>Syntax highlighting</strong> for Robot Framework (<code>.robot</code>), Python (<code>.py</code>), YAML, JSON, and XML files.</li>
  <li><strong>Line numbers</strong> displayed in the gutter.</li>
  <li><strong>Auto-indentation</strong> and bracket matching.</li>
  <li><strong>Search &amp; Replace</strong> via <code>Ctrl+F</code> / <code>Cmd+F</code>.</li>
  <li><strong>Undo/Redo</strong> with full history during the editing session.</li>
</ul>
<p>
  Changes are saved by clicking the <strong>Save</strong> button or using the keyboard
  shortcut <code>Ctrl+S</code> / <code>Cmd+S</code>. An unsaved-changes indicator
  appears in the editor tab when modifications have been made.
</p>`,
        tip: 'Use Ctrl+G (Cmd+G on Mac) to jump to a specific line number in the editor.'
      },
      {
        id: 'flow-editor',
        title: 'Visual Flow Editor',
        content: `
<p>
  For <code>.robot</code> files, the editor offers a third tab called <strong>Flow</strong>
  (alongside &ldquo;Visual Editor&rdquo; and &ldquo;Code&rdquo;). This tab renders your test cases
  as an interactive <strong>node-based graph</strong> using Vue Flow.
</p>
<h4>Node Types</h4>
<ul>
  <li><strong>Start / End Nodes</strong> &mdash; Round nodes marking the beginning and end of each flow. The Start node shows the test case / keyword name; click it to open a section-settings panel with <strong>+ [&hellip;]</strong> buttons for any setting that isn&rsquo;t already attached.</li>
  <li><strong>Keyword Nodes</strong> (blue) &mdash; Represent keyword calls. Click a node to see its arguments in the detail panel on the right.</li>
  <li><strong>Control Nodes</strong> (dashed border) &mdash; Represent control structures like <code>IF</code>, <code>FOR</code>, <code>WHILE</code>, and <code>TRY/EXCEPT</code>. Color-coded by type (amber for IF, violet for FOR/WHILE, teal for TRY, red for EXCEPT). Edge labels show branch conditions (true/false).</li>
  <li><strong>RETURN Node</strong> (green, &uarr; glyph) &mdash; Marks a keyword definition&rsquo;s return point. Each return value renders as a value chip; click the node and use the <strong>Return Values</strong> panel to add/remove cells.</li>
  <li><strong>Side notes</strong> (dashed border, italic preview) &mdash; Test-case / keyword settings rendered as &ldquo;side notes&rdquo; to the left of Start. See the next section.</li>
</ul>
<h4>Keyword Palette</h4>
<p>
  A collapsible sidebar on the left of the flow canvas provides a <strong>Keyword Palette</strong>
  with five categories: BuiltIn, Collections, String, Browser, and Control. You can:
</p>
<ul>
  <li><strong>Search</strong> &mdash; Filter keywords by name using the search box.</li>
  <li><strong>Click to Add</strong> &mdash; Click a keyword to select it (an &ldquo;Add&rdquo; bar appears at the top of the palette), then click <strong>+</strong> to insert it after the currently-selected node.</li>
  <li><strong>Inline documentation</strong> &mdash; The &ldquo;Add&rdquo; bar shows the selected keyword&rsquo;s documentation and where it comes from &mdash; a library name, or the file path for a keyword defined in your own repository. Keywords you define yourself show their <code>[Documentation]</code> text here.</li>
  <li><strong>Drag &amp; Drop</strong> &mdash; Drag a keyword from the palette onto the canvas to position it precisely.</li>
</ul>
<h4>Control Structures (IF/ELSE, TRY/EXCEPT, loops)</h4>
<p>
  The palette&rsquo;s <strong>Control</strong> category lets you build Robot
  Framework control flow without writing code. Add an item the same way as a
  keyword (select &rarr; <strong>+</strong>, or drag it onto the canvas):
</p>
<ul>
  <li><strong>IF / ELSE</strong>, <strong>FOR Loop</strong>, <strong>WHILE Loop</strong>
      and <strong>TRY / EXCEPT</strong> each insert a complete, valid block with
      its matching <code>END</code> in one step. A <code>TRY</code> is scaffolded
      as <code>TRY &rarr; EXCEPT &rarr; END</code> so it is runnable immediately
      (a bare <code>TRY&hellip;END</code> is a syntax error in Robot Framework).</li>
  <li>To extend a block, select the node you want to branch from and add
      <strong>ELSE IF</strong>, <strong>ELSE</strong>, <strong>EXCEPT</strong> or
      <strong>FINALLY</strong> &mdash; the new clause is inserted in place,
      inside the block.</li>
  <li><strong>VAR</strong>, <strong>RETURN</strong>, <strong>BREAK</strong> and
      <strong>CONTINUE</strong> are available too.</li>
</ul>
<p>
  Select an <code>EXCEPT</code> node to edit its error pattern and capture
  variable (<code>AS \${error}</code>) in the detail panel. Switch to the Code
  tab at any time to see the generated <code>.robot</code> text &mdash; the
  structure and its <code>END</code> markers round-trip faithfully.
</p>
<h4>Synchronization</h4>
<p>
  All three editor tabs (Visual Editor, Code, Flow) share the same underlying data model.
  Changes made in one tab are immediately reflected in the others. For example, adding a
  keyword node in the Flow tab will update both the Visual Editor form and the raw
  <code>.robot</code> code.
</p>`,
        tip: 'Use the MiniMap in the bottom-right corner of the flow canvas to navigate large test suites. The Controls panel lets you zoom in/out and fit the view.'
      },
      {
        id: 'flow-editor-settings',
        title: 'Test-case &amp; Keyword Settings (side notes)',
        content: `
<p>
  Robot Framework lets you attach <strong><code>[&hellip;]</code> settings</strong>
  to a test case (<code>[Documentation]</code>, <code>[Tags]</code>, <code>[Setup]</code>,
  <code>[Teardown]</code>, <code>[Template]</code>, <code>[Timeout]</code>) and to a
  keyword definition (the same plus <code>[Arguments]</code>). The Flow Editor
  surfaces every populated setting as its own <strong>side note</strong> stacked
  vertically to the left of the Start node, connected by a dashed edge.
</p>
<p>
  Click the <strong>Start</strong> node to rename the test case or keyword and to add settings.
</p>
<p>
  Each side note shows a label like <code>[Tags]</code> and a short italic preview
  of the value (multi-line documentation is clamped to two lines so a long
  <code>[Documentation]</code> can&rsquo;t crowd the next side note below).
  Click a side note to open a kind-aware detail panel:
</p>
<ul>
  <li><strong>[Documentation]</strong> &mdash; multi-line textarea. Multi-line
  text is preserved as <code>...</code> continuation rows in the saved
  <code>.robot</code> file.</li>
  <li><strong>[Tags]</strong> / <strong>[Arguments]</strong> &mdash; comma-
  separated input. <code>${'${name}'}=default</code> is a valid argument spec;
  <code>${'@{name}'}</code> works for varargs.</li>
  <li><strong>[Setup]</strong> / <strong>[Teardown]</strong> &mdash; keyword
  name to call before / after the body. Overrides Suite-level Test Setup /
  Teardown for this test case only.</li>
  <li><strong>[Template]</strong> (test cases only) &mdash; turns the test body
  into a data-driven loop where each row is one call to the template keyword.</li>
  <li><strong>[Timeout]</strong> &mdash; max runtime before forced abort
  (e.g. <code>30s</code>, <code>5 minutes</code>).</li>
</ul>
<h4>Adding a setting</h4>
<p>
  Click the Start node to open the <strong>Test-case settings</strong> /
  <strong>Keyword settings</strong> panel. For every kind that isn&rsquo;t
  attached yet a <strong>+ [&hellip;]</strong> button appears; click it and the
  side note shows up on the canvas with a dimmed &ldquo;click to edit&rdquo;
  placeholder, ready for input. Once every kind is filled in the panel falls
  back to a hint pointing at the side notes.
</p>
<h4>Removing a setting</h4>
<p>
  Open the side note&rsquo;s detail panel and use the <strong>&times;</strong>
  button in the header. The side note disappears from the canvas as soon as the
  underlying value clears.
</p>
<p>
  Edits are buffered locally and committed back to the form on <strong>blur</strong>
  &mdash; typing into the input no longer fires a deep watcher on every
  keystroke, so the panel survives multi-character edits intact.
</p>`,
        tip: 'A side note is just a visualisation of the underlying [Documentation] / [Tags] / etc. line — the round-trip serializer always produces the canonical .robot syntax, so a file edited in the Flow tab and saved looks identical to one written by hand.'
      },
      {
        id: 'explorer-search',
        title: 'Search',
        content: `
<p>
  The Explorer includes a <strong>search</strong> feature that lets you find files and
  content within the selected repository:
</p>
<ul>
  <li><strong>File name search</strong> &mdash; Type a file name or pattern in the search bar
      at the top of the file tree to filter the tree view.</li>
  <li><strong>Content search</strong> &mdash; Use the search panel to find text strings within
      file contents. Results show matched lines with their file path and line number.</li>
</ul>
<p>
  Clicking a search result opens the corresponding file in the editor and scrolls to
  the matching line.
</p>`
      },
      {
        id: 'run-from-explorer',
        title: 'Running Tests from Explorer',
        content: `
<p>
  Users with <strong>Runner</strong> role or above can launch test runs directly from
  the Explorer. When viewing a <code>.robot</code> file or a directory containing test files:
</p>
<ol>
  <li>Click the <strong>Run</strong> button in the editor toolbar or right-click a file/folder in the tree.</li>
  <li>The target path is automatically filled in, pointing to the selected file or directory.</li>
  <li>Optionally configure a <strong>timeout</strong> value.</li>
  <li>Click <strong>Start Run</strong> to launch the execution.</li>
</ol>
<p>
  The run status appears in real time via WebSocket. You can switch to the
  <strong>Execution</strong> page to monitor progress or continue editing while
  the tests run in the background.
</p>`,
        tip: 'Running a single .robot file is useful for quick validation, while running a directory executes the entire suite.'
      }
    ]
  },

  // ─── 5. Recorder ──────────────────────────────────────────────────
  {
    id: 'recorder',
    title: 'Recorder',
    icon: '🔴',
    subsections: [
      {
        id: 'recorder-overview',
        title: 'What is the Recorder?',
        content: `
<p>
  The <strong>RoboScope Recorder</strong> lets you capture browser interactions and
  automatically generate <code>.robot</code> test files. There are two ways to record:
</p>
<ul>
  <li><strong>Recorder v2 (recommended)</strong> &mdash; Open the launcher from the sidebar
  entry <em>Recorder</em>, or directly from the Explorer toolbar via the <em>Recorder v2</em>
  button (the Explorer button pre-selects the current repository). The launcher offers a
  transport picker (Web / Desktop&nbsp;Windows), an optional <em>Open URL</em> field so the
  controlled browser navigates straight to your starting page (only <code>http://</code> /
  <code>https://</code> URLs are accepted &mdash; leave blank to start at <code>about:blank</code>),
  and streams each captured action over Server-Sent Events into the live step list with
  per-step selector candidates.</li>
  <li><strong>Chrome Extension</strong> &mdash; Install the RoboScope Recorder extension to record
  directly in your own browser. Actions are forwarded to RoboScope via the API when connected.
  The legacy in-app Recorder button previously shown in the Explorer toolbar has been removed;
  Chrome Extension workflows are unaffected because they talk to the backend directly.</li>
</ul>
<h4>Recording Flow</h4>
<ol>
  <li>Start a recording (in-app or via extension)</li>
  <li>Interact with the web application under test</li>
  <li>Stop the recording &mdash; RoboScope generates a <code>.robot</code> file</li>
  <li>Review, edit, and save the generated test into your project</li>
</ol>`,
        tip: 'The in-app recorder works without any browser extension. It opens the Chromium of one of your test environments, or an installed Chrome or Edge. The Chrome extension is useful when you need to record in a browser where you are already logged in.'
      },
      {
        id: 'recorder-checks',
        title: 'Checks and Passwords',
        content: `
<p>Right-click an element in the recorder browser to add a step that no mouse gesture can express:</p>
<ul>
  <li><strong>Check</strong> &mdash; the text is or contains something, the element is visible, a box is checked. The current text is suggested; change it if needed.</li>
  <li><strong>Wait</strong> &mdash; until the element is gone, or until the page has loaded.</li>
  <li><strong>Do</strong> &mdash; move the mouse here, scroll to the element, press a key, take a screenshot.</li>
</ul>
<h4>Passwords</h4>
<p>What you type into a password field is <strong>never recorded</strong>. The test contains <code>Type Secret    …    %PASSWORD</code>: add a variable named <code>PASSWORD</code> to the environment (Environments &gt; Variables) and mark it as secret. Every password field of a recording uses this name; give each its own name in the editor if they differ.</p>`,
        tip: 'A test without a check only proves that the page could be used, not that it shows the right thing.'
      },
      {
        id: 'recorder-desktop',
        title: 'Recording a Windows application',
        content: `
<p>Choose <em>Desktop (Windows)</em> in the launcher to record a Windows program instead of a web page. RoboScope finds the elements with <strong>PlatynUI</strong> and writes a test for its library.</p>
<ul>
  <li><strong>Program</strong> is started and recorded alone, e.g. <code>notepad.exe</code>. Leave it blank to record every window except your browser.</li>
  <li>Clicks (left, right, double), the mouse wheel, text and shortcuts such as <code>&lt;Ctrl+S&gt;</code> are recorded. Dragging is not.</li>
  <li><strong>Passwords are never recorded.</strong> The test types <code>%{PASSWORD}</code>: set this environment variable for the run.</li>
  <li>It works only in a browser on the computer that runs RoboScope, under Windows: the recording sees that computer\'s mouse and keyboard. Programs run as administrator cannot be recorded.</li>
</ul>
<h4>Running the recorded test</h4>
<p>The environment needs <code>robotframework-platynui</code> (Environments &gt; Packages, or the library check). RoboScope installs the version that fits the recorder; it is a pre-release and needs Python 3.12. The test moves the real mouse, so the desktop must be unlocked and nobody should use it meanwhile.</p>
<pre><code>*** Settings ***
Library           PlatynUI.BareMetal
Library           Process

*** Test Cases ***
Recording 21
    [Teardown]    Terminate All Processes    kill=True
    Start Process    notepad.exe
    Pointer Click    /app:Application[@Name="notepad"]//Edit[@Id="15"]
    Keyboard Type    /app:Application[@Name="notepad"]//Edit[@Id="15"]    Hello</code></pre>`,
        tip: 'Wait for “Recording — use the application” before you start; steps before that are not recorded.'
      },
      {
        id: 'recorder-anatomy',
        title: 'Generated .robot anatomy',
        content: `
<p>
  Web recordings turn into a self-contained <code>.robot</code> file with a
  <strong>variables block</strong> for the head/headless toggle plus a Browser-library
  bootstrap that's tuned for real-world pages.
</p>
<pre><code>*** Settings ***
Library           Browser

*** Variables ***
\${HEADLESS}       false

*** Test Cases ***
Recording 21
    New Browser    chromium    headless=\${HEADLESS}
    New Context
    New Page    https://example.com    wait_until=domcontentloaded
    Click    text=Sign in
    ...</code></pre>
<h4>Why <code>\${HEADLESS}</code> is a variable, not a literal</h4>
<p>
  You can flip head/headless without editing the test body — just override on the
  command line: <code>robot --variable HEADLESS:true tests/&lt;file&gt;.robot</code>. The
  default is <code>false</code> (visible browser) so re-running a recorded test
  matches the original interactive context.
</p>
<h4>Why <code>wait_until=domcontentloaded</code></h4>
<p>
  Playwright's default <code>wait_until="load"</code> waits for every subresource
  (ads, trackers, late <code>&lt;script&gt;</code> tags) to settle. On real-world
  pages that often never happens within the Browser-library 10s timeout, so the
  test fails even though the page is visibly loaded.
  <code>domcontentloaded</code> is enough: the DOM is parsed and any subsequent
  Click/Type Text/Scroll To Element finds its target.
</p>
<h4>Editing the file in the visual editor</h4>
<p>
  In the Flow editor's detail panel, a small <code>{}</code> button next to a typed
  input (checkbox / number / select) flips the slot into a free-text input — useful
  for entering a variable like <code>\${HEADLESS}</code> on a bool parameter, or for
  values the recorder couldn't infer.
</p>`
      },
      {
        id: 'recorder-selector-verification',
        title: 'Selector verification &amp; Shadow DOM',
        content: `
<p>
  Every captured action ships with a list of selector candidates &mdash;
  <code>data-testid</code>, <code>role + name</code>, <code>text</code>,
  <code>css</code> (id, class, parent-scoped), <code>xpath</code>, and a
  Shadow-DOM-aware <code>host &gt;&gt; inner</code> chain when applicable.
  RoboScope ranks them so the active candidate is the one that survives
  Playwright's strict-mode contract at replay.
</p>
<h4>Visibility-aware uniqueness</h4>
<p>
  At capture time the verifier resolves each candidate against the live
  page in a single <code>evaluate_all</code> round-trip and returns
  <code>{ total, visible, actionable }</code> counts:
</p>
<ul>
  <li><strong>actionable = 1</strong> &mdash; gold; exactly one
  visible + clickable match.</li>
  <li><strong>visible = 1</strong> &mdash; verified, light penalty
  (-5); element is visible but disabled (e.g. read-only input).</li>
  <li><strong>visible &ge; 2</strong> &mdash; multi-match; rewritten
  to a strategy-specific <code>:nth-match(1)</code> /
  <code>... &gt;&gt; nth=0</code> form so strict-mode replay still
  picks one element. Penalty -15 so a parent-context-disambiguated
  alternative outranks it whenever one exists.</li>
  <li><strong>visible = 0, total &ge; 1</strong> &mdash; element is
  hidden; kept as a desperate fallback (penalty -25) so a future
  auto-heal can try it but a visible alternative always wins.</li>
  <li><strong>total = 0</strong> &mdash; selector points at nothing,
  dropped.</li>
</ul>
<h4>Parent-context disambiguation</h4>
<p>
  A bare <code>button.submit-btn</code> matching every submit
  button on the page is the most common Playwright strict-mode
  failure at replay. The CSS strategy now also emits an ancestor-
  scoped variant whenever a stable id / data-testid exists on an
  ancestor &mdash; e.g. <code>#checkout-form button.submit-btn</code>
  &mdash; with quality bonus +10 over the bare chain. The verifier
  prefers it whenever it disambiguates.
</p>
<h4>Shadow DOM</h4>
<p>
  The capture script uses <code>ev.composedPath()[0]</code> for
  every event so a click inside an open shadow root captures the
  *real* clicked element, not the host in the light DOM. The
  ancestor walk crosses shadow boundaries via the host node, and
  each ancestor carries an <code>is_shadow_host</code> flag.
</p>
<p>
  When the captured element lives inside one or more open shadow
  roots, the synthesis emits a Playwright-chained
  <code>&lt;host-selector&gt; &gt;&gt; &lt;inner&gt;</code> candidate
  (e.g. <code>my-dialog &gt;&gt; [data-testid=&quot;save-btn&quot;]</code>).
  This pierces the shadow boundary explicitly &mdash; relying on
  Playwright's implicit piercing is engine-dependent and easy to
  misconfigure on the Browser-library / RF runner side. Closed
  shadow roots are still opaque to userspace JS, so closed-root
  elements fall back to the captured-host selector.
</p>`,
        tip: 'In the recorder UI a green ✓ indicator next to a selector means it resolves to a single visible + actionable element on the live page. Multiple candidates are shown sorted by rank — the picker lets you swap to a different one if the auto-pick does not match your intent.'
      },
      {
        id: 'recorder-extension',
        title: 'Chrome Extension',
        content: `
<p>
  The <strong>RoboScope Recorder</strong> Chrome extension records interactions directly
  in your browser &mdash; no separate browser window needed. This is especially useful
  for pages that require authentication, since you are already logged in.
</p>
<h4>Installation</h4>
<ol>
  <li>In the RoboScope repository, find the <code>extension/</code> directory</li>
  <li>Open <code>chrome://extensions</code> in Chrome or any Chromium-based browser</li>
  <li>Enable <strong>Developer mode</strong> (toggle in the top right)</li>
  <li>Click <strong>Load unpacked</strong> and select the <code>extension/</code> folder</li>
  <li>The RoboScope Recorder icon appears in your browser toolbar</li>
</ol>
<h4>Connecting to RoboScope</h4>
<ol>
  <li>Right-click the extension icon and select <strong>Options</strong></li>
  <li>Enter your RoboScope <strong>Server URL</strong> (e.g. <code>http://localhost:8000</code>)</li>
  <li>Enter an <strong>API Token</strong> (create one in RoboScope under Settings &rarr; API Tokens)</li>
  <li>Click <strong>Test Connection</strong> to verify</li>
  <li>Select the target <strong>Project</strong> from the dropdown</li>
  <li>Click <strong>Save</strong></li>
</ol>
<p>
  Once connected, a green indicator appears in the extension popup. All recorded
  actions are automatically forwarded to your RoboScope instance.
</p>`,
        tip: 'The extension also works in standalone mode without a RoboScope connection &mdash; it generates .robot files locally that you can download.'
      },
      {
        id: 'recorder-extension-usage',
        title: 'Using the Extension',
        content: `
<p>
  Click the extension icon to open the popup, then:
</p>
<ol>
  <li>Click <strong>Record</strong> to start capturing actions on the current page</li>
  <li>Interact with the page &mdash; clicks, text input, and selections are captured</li>
  <li>Click <strong>Stop</strong> to end the recording and generate the script</li>
  <li>Use <strong>Copy</strong> or <strong>Download</strong> to save the generated <code>.robot</code> file</li>
</ol>
<h4>Additional Features</h4>
<ul>
  <li><strong>Pause / Resume</strong> &mdash; Temporarily pause recording without losing captured actions</li>
  <li><strong>Scan Page</strong> &mdash; Scan the current page for all interactive elements and generate locators</li>
  <li><strong>XPath Console</strong> &mdash; Validate XPath expressions with visual highlighting on the page</li>
  <li><strong>Templates</strong> &mdash; Insert pre-built script templates (Login Flow, Form Fill, Navigation Test)</li>
  <li><strong>Settings</strong> &mdash; Choose target library (Browser / SeleniumLibrary), syntax (RPA / Testing), and language</li>
</ul>
<h4>Target Library</h4>
<table>
  <thead>
    <tr><th>Library</th><th>Keywords</th><th>Use Case</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Browser</strong></td>
      <td><code>Click</code>, <code>Fill Text</code>, <code>Select Options By</code></td>
      <td>Modern Playwright-based testing</td>
    </tr>
    <tr>
      <td><strong>SeleniumLibrary</strong></td>
      <td><code>Click Element</code>, <code>Input Text</code>, <code>Select From List By Value</code></td>
      <td>Legacy Selenium-based testing</td>
    </tr>
  </tbody>
</table>`
      }
    ]
  },

  // ─── 6. Execution ─────────────────────────────────────────────────
  {
    id: 'execution',
    title: 'Execution',
    icon: '▶️',
    subsections: [
      {
        id: 'start-run',
        title: 'Starting a New Run',
        content: `
<p>
  To start a new test run from the <strong>Execution</strong> page:
</p>
<ol>
  <li>Click the <strong>New Run</strong> button at the top of the page.</li>
  <li>Select a <strong>Repository</strong> from the dropdown.</li>
  <li>Optionally specify a <strong>Target Path</strong> &mdash; a relative path within the repository
      to restrict execution to a specific file or directory. Leave empty to run all tests.</li>
  <li>Set a <strong>Timeout</strong> in seconds (default: <code>3600</code> seconds / 1 hour).
      Runs exceeding this duration will be automatically terminated.</li>
  <li>Click <strong>Start</strong> to queue the run.</li>
</ol>
<p>
  The run enters <code>pending</code> status and is picked up by the task executor.
  Since RoboScope uses a single-worker executor, runs are processed one at a time in
  FIFO (first-in, first-out) order.
</p>
<h4>Pending activity panel</h4>
<p>
  While a run is <code>pending</code>, the run detail panel shows a small amber
  <em>Pending activity</em> box that explains <strong>why</strong> it has not started yet:
</p>
<ul>
  <li><strong>Queued behind N run(s)</strong> — one or more earlier runs still occupy the
  single executor slot. The box updates every few seconds with the current queue position.</li>
  <li><strong>Waiting for Docker image build on &lt;env&gt;</strong> — the assigned environment is
  currently building its image. The tail of the live build log is rendered inline so you
  can watch progress without leaving the run panel. The <em>Open Environments</em> link
  takes you to the full build log on the Environments page.</li>
  <li><strong>Preparing this run…</strong> — a brief transitional state that usually flips to
  <code>running</code> within seconds.</li>
</ul>`,
        tip: 'If you need to run tests from multiple repositories, queue them sequentially. They will execute in order.'
      },
      {
        id: 'advanced-run-config',
        title: 'Advanced Run Configuration',
        content: `
<p>
  Beyond repository and target path, the run dialog offers optional controls for
  shaping <em>how</em> Robot Framework executes. Some are available to everyone;
  the more powerful levers are governed by feature flags an administrator must
  enable first.
</p>
<h4>Tag include / exclude with a pick-list</h4>
<p>
  Use the <strong>Include tags</strong> and <strong>Exclude tags</strong> fields to
  run only a subset of tests. RoboScope scans your repository's suites for every
  declared tag (<code>[Tags]</code>, <code>Test Tags</code>, <code>Force Tags</code>,
  <code>Default Tags</code>, <code>Keyword Tags</code>) and offers them as a
  pick-from-list, so you don't have to remember exact names. You can still
  free-type a tag that hasn't been discovered yet.
</p>
<h4>Advanced args &amp; variables (admin-enabled)</h4>
<p>
  When an administrator enables the <code>executionAdvancedArgs</code> feature flag,
  an <strong>Advanced</strong> section appears for <strong>Editor</strong>-or-higher
  users. It provides a <strong>variables</strong> key/value editor (passed as
  <code>--variable KEY:VALUE</code>) and a free-form <strong>robot arguments</strong>
  field for safe extra flags such as <code>--randomize all</code>.
</p>
<p>
  For safety, RoboScope validates every argument before it runs. Flags that control
  output locations (<code>--outputdir</code>, <code>--log</code>, <code>--report</code>, …)
  and anything that can load or execute code (<code>--listener</code>,
  <code>--pythonpath</code>, <code>--variablefile</code>, <code>--argumentfile</code>,
  <code>--prerunmodifier</code>, …) are rejected — including their short aliases and
  abbreviations. Arguments are always passed as a list, never through a shell, and
  every advanced run is recorded in the audit log.
</p>
<h4>PreRunModifiers &amp; data-driven tests (admin-enabled)</h4>
<p>
  Two further levers sit behind their own default-off flags:
  <code>executionPreRunModifierUserCode</code> (admin-only — applies custom modifier
  code that shapes the suite model before execution) and <code>executionDataDriver</code>
  (generates test cases at runtime from a CSV data source against a <code>[Template]</code>
  test). Both are off by default and intended for power users.
</p>
<h4>Related</h4>
<ul>
  <li><strong>Suite init files</strong> — you can author a suite's
  <code>__init__.robot</code> in the editor; RoboScope warns if it declares a
  <code>*** Test Cases ***</code> section, which Robot Framework forbids in an init
  file. See <em>Explorer</em>.</li>
  <li><strong>Long name &amp; structural id</strong> — each test's full
  <code>Suite.Sub.Test</code> long name and structural id (e.g. <code>s1-t1</code>)
  are shown read-only in the report detail view. See <em>Reports</em>.</li>
</ul>`,
        tip: 'The Advanced section stays hidden unless its feature flag is enabled — RoboScope never shows a control you cannot use. An administrator can toggle the flags under Settings → Features.'
      },
      {
        id: 'execution-modifiers',
        title: 'Execution modifiers & code-loading levers',
        content: `
<p>
  Beyond simple arguments, RoboScope can apply <strong>execution modifiers</strong> and a pair of
  repo-confined code-loading levers. These are <strong>curated channels</strong>, not a way to
  bypass the safety deny-list: the freeform args field still rejects code-loading flags for
  everyone, including administrators.
</p>
<h4>Pre- vs. post-execution modifiers</h4>
<p>A Robot Framework modifier is a Python class that transforms the test model:</p>
<ul>
  <li><strong>Pre-run modifiers</strong> (<code>--prerunmodifier</code>) run <em>before</em>
  execution against the suite/test model — e.g. add tags, rename or filter tests.</li>
  <li><strong>Post-run modifiers</strong> (<code>--prerebotmodifier</code>) run <em>after</em>
  execution against the result model — the right hook to <strong>push results to your
  test-management system</strong> or emit a custom report as the run finishes.</li>
</ul>
<h4>Live listeners</h4>
<p>
  A <strong>listener</strong> (e.g. <code>roboscope_live_progress</code>) receives live, per-event
  callbacks <em>throughout</em> execution (start/end of each test, log messages) rather than
  transforming the model once. Use a listener to stream results to a dashboard or test-management
  system <em>as the run progresses</em> — versus a post-run modifier, which acts once after the
  run. Custom listeners register through the SAME registry and trust tiers, run alongside
  RoboScope&rsquo;s built-in listeners, and never replace them.
</p>
<h4>Three trust tiers</h4>
<p>RoboScope only offers modifiers and listeners from a vetted registry, never a free-typed class path:</p>
<ul>
  <li><strong>Built-in</strong> — shipped and vetted by RoboScope. Available to Editors.</li>
  <li><strong>Organization</strong> — registered by your operator via backend configuration
  (below). Trusted at deploy time, so also available to Editors.</li>
  <li><strong>User code</strong> — an arbitrary class path supplied at run time. Admin-only,
  behind a dedicated feature flag and an explicit &ldquo;runs arbitrary code&rdquo; consent.</li>
</ul>
<h4>Registering your organization&rsquo;s modifiers (operators)</h4>
<p>
  An operator adds custom modifiers through <strong>backend configuration only</strong> (never the
  UI), using either mechanism:
</p>
<ol>
  <li><strong>Python entry-point</strong> — ship a package exposing the
  <code>roboscope.modifiers</code> entry-point group; install it into the backend environment and
  it self-registers on start-up.</li>
  <li><strong>Config file</strong> — point <code>ROBOSCOPE_MODIFIERS_CONFIG</code> at a JSON/TOML
  file listing entries <code>{key, class_path, kind, label}</code>.</li>
</ol>
<p>
  Each registered class is validated at start-up; a broken entry is logged and skipped (never a
  boot failure). Example config entry for a results&rarr;TMS sync:
</p>
<pre><code>{
  "modifiers": [
    {
      "key": "tms_sync",
      "class_path": "mycompany.roboscope.TmsSync",
      "kind": "prerebot",
      "label": "Push results to TMS"
    }
  ]
}</code></pre>
<p>Once registered, <em>Push results to TMS</em> appears in the run dialog&rsquo;s post-run picker.</p>
<h4>Repo-confined code-loading levers (admin)</h4>
<p>Two further admin-only levers, each behind its own feature flag and an explicit consent:</p>
<ul>
  <li><strong>Python path</strong> (<code>--pythonpath</code>) — add a repository-relative
  directory to the import path (e.g. for a custom library).</li>
  <li><strong>Variable file</strong> (<code>--variablefile</code>) — load variables from a
  repository file.</li>
</ul>
<p>Both are <strong>confined to the repository tree</strong> — a path that escapes it is rejected.</p>`,
        tip: 'Modifiers and the code-loading levers may not apply on the Docker runner: classes installed in the backend environment are not importable inside the test container. Use the subprocess runner for these.'
      },
      {
        id: 'run-status-table',
        title: 'Run Status Table',
        content: `
<p>
  The main Execution view shows a table of all test runs, sorted by creation date
  (newest first). Each row displays:
</p>
<table>
  <thead>
    <tr><th>Column</th><th>Description</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>ID</strong></td><td>Unique run identifier.</td></tr>
    <tr><td><strong>Repository</strong></td><td>The repository the run belongs to.</td></tr>
    <tr><td><strong>Target</strong></td><td>The file or directory targeted (or &ldquo;all&rdquo; if entire repo).</td></tr>
    <tr><td><strong>Status</strong></td><td>Color-coded badge: <code>pending</code>, <code>running</code>, <code>passed</code>, <code>failed</code>, <code>error</code>, <code>cancelled</code>, <code>timeout</code>.</td></tr>
    <tr><td><strong>Duration</strong></td><td>Elapsed time from start to completion.</td></tr>
    <tr><td><strong>Triggered by</strong></td><td>User who initiated the run.</td></tr>
    <tr><td><strong>Created</strong></td><td>Timestamp when the run was queued.</td></tr>
  </tbody>
</table>
<p>
  Status badges update <strong>in real time</strong> via WebSocket, so you never need
  to refresh the page manually.
</p>`
      },
      {
        id: 'run-details',
        title: 'Run Details & Output',
        content: `
<p>
  Click any run row to open the <strong>Run Details</strong> view, which provides:
</p>
<ul>
  <li><strong>Run metadata</strong> &mdash; Repository, target path, triggered by, timestamps, timeout, and final status.</li>
  <li><strong>Standard Output (stdout)</strong> &mdash; The Robot Framework console output, streamed live while the run is in progress.</li>
  <li><strong>Standard Error (stderr)</strong> &mdash; Any error output from the Python process, useful for diagnosing crashes or import errors.</li>
</ul>
<p>
  The output panel auto-scrolls to the bottom during active runs. You can toggle
  auto-scroll off to inspect earlier output. The output is displayed in a monospace
  font with ANSI color support stripped for readability.
</p>`
      },
      {
        id: 'cancel-retry',
        title: 'Cancel & Retry',
        content: `
<p>
  The Execution page provides several control actions:
</p>
<h4>Cancelling a Run</h4>
<p>
  Click the <strong>Cancel</strong> button on a <code>running</code> or <code>pending</code> run
  to terminate it. The underlying subprocess is actually killed (not just marked), ensuring
  resources are freed immediately. The run status changes to <code>cancelled</code>.
  Requires <strong>Runner</strong> role or above.
</p>
<h4>Retry a Run</h4>
<p>
  For runs in a terminal state (<code>failed</code>, <code>error</code>, <code>cancelled</code>,
  <code>timeout</code>), a <strong>Retry</strong> button appears. Clicking it creates a new
  run with the same configuration (repository, target, timeout) and queues it for execution.
</p>
<h4>Automatic retries</h4>
<p>
  <strong>Retries on failure</strong> in the run dialog (0&ndash;3) re-executes the
  <em>whole</em> run automatically when it ends <code>failed</code> or <code>timeout</code>
  &mdash; it is not a rerun of only the failed tests. Passed, cancelled and errored runs are
  never retried. Each attempt appears as its own run with its own report, labelled
  &ldquo;Attempt n of m&rdquo;. Retries are not available together with advanced options.
</p>
<h4>Cancel All Runs</h4>
<p>
  The <strong>Cancel All</strong> button at the top of the Execution page terminates
  all currently <code>running</code> and <code>pending</code> runs in one action.
  This is useful when you need to free up the executor immediately. Requires
  <strong>Runner</strong> role or above.
</p>`,
        tip: 'Use "Cancel All" cautiously in multi-user environments, as it affects runs started by all users.'
      },
      {
        id: 'scheduled-runs',
        title: 'Scheduled Runs',
        content: `
<p>
  The <strong>Schedules</strong> tab on the Execution page runs a repository target automatically
  on a cron expression (five fields: <code>minute hour day month weekday</code>, e.g.
  <code>0 2 * * 1-5</code> for 02:00 on weekdays). Invalid expressions are rejected when you save.
</p>
<ul>
  <li><strong>Time zone</strong> &mdash; the cron fields are evaluated in the <strong>server's</strong> time zone.
      The <strong>Last run</strong> and <strong>Next run</strong> columns are shown in your browser's local time.</li>
  <li><strong>Heartbeat</strong> &mdash; the server checks for due schedules once a minute, so a run starts within about a minute of its slot.</li>
  <li><strong>No overlap</strong> &mdash; if the schedule's previous run is still <code>pending</code> or <code>running</code>,
      the slot is skipped and the schedule waits for its next time.</li>
  <li><strong>Runs as the creator</strong> &mdash; a scheduled run is triggered by the user who created the schedule.
      If that user is deactivated or deleted, or the repository no longer exists, the schedule does not fire.</li>
  <li><strong>Missed slots</strong> &mdash; if the server was down, an overdue schedule fires <strong>once</strong> after restart; missed slots are not replayed.</li>
  <li><strong>Plain runs only</strong> &mdash; scheduled runs use repository, target, branch, environment, runner and tag filters.
      They never carry variables or advanced arguments/modifiers.</li>
</ul>
<p>
  <strong>Run now</strong> (&#9889;) starts a run from a schedule immediately, even when it is paused, and does not
  change its next scheduled time. It requires the <strong>Runner</strong> role or above on the repository;
  creating and editing schedules requires <strong>Editor</strong>.
</p>`
      },
      {
        id: 'secret-masking',
        title: 'Masking of Secret Values',
        content: `
<p>
  The values of environment variables marked <strong>secret</strong> (from four characters on) and the
  repositories' hosting tokens are replaced by <code>***</code> wherever a run's results can be read:
</p>
<ul>
  <li>After a run, subprocess or Docker, in every text file of its output and in its file names (a
      screenshot named after a secret is renamed, and the log's reference to it follows);
      <code>output.xml</code>, <code>log.html</code> and <code>report.html</code> are produced again
      from the masked output, and the results stored for reports and statistics come from it.</li>
  <li>In the run and report views, downloads and exports, also for runs stored earlier.</li>
  <li>In the <strong>live output</strong> of a running test, before it reaches a browser.</li>
</ul>
<p>
  Reading a run's output needs the read role on its repository.
</p>
<h4>Limits</h4>
<ul>
  <li>The content of screenshots and other binary files is not masked: a secret visible on a page
      stays in the image (no text recognition is done). Keep secrets off the screen when a test takes
      a screenshot, for example by taking it before a password is typed. A file whose masked name
      cannot be given (taken by another file, or on Windows, where <code>*</code> is not allowed in
      names) is removed instead of renamed.</li>
  <li>Output stored before this version, or before a variable was marked secret, is masked on the way
      out; to mask it at rest (including the compressed data inside <code>log.html</code>), an
      administrator calls <code>POST /api/v1/audit/masking/run</code>.</li>
  <li>A file the Docker container left in a folder the server cannot write is masked only on the way out.</li>
  <li>Only the stored value itself is recognised: a secret shorter than four characters, encoded
      (for example Base64), split or transformed by the test is not masked, nor is a value in a
      variable that is not marked secret.</li>
</ul>
<p>
  The <strong>Assistant</strong> masks more widely before anything reaches the model or the stored
  conversation: every secret of the instance (all environments, webhook signing secrets, provider keys,
  hosting tokens) and credentials inside URLs. A run, dry run or session the Assistant starts gets only
  what it needs of the server's environment (PATH, HOME, locale, the insecure-TLS variables) and the
  environment's variables (set a proxy such as <code>HTTPS_PROXY</code> there: the server's is not
  passed on); an ordinary run never gets RoboScope's <code>SECRET_KEY</code> or
  <code>DATABASE_URL</code>.
</p>`
      }
    ]
  },

  // ─── 6. Reports ───────────────────────────────────────────────────
  {
    id: 'reports',
    title: 'Reports',
    icon: '📋',
    subsections: [
      {
        id: 'report-list',
        title: 'Report List',
        content: `
<p>
  The <strong>Reports</strong> page displays all generated test reports. After each
  completed run, Robot Framework produces an <code>output.xml</code> file that RoboScope
  parses and stores for later analysis.
</p>
<p>Each report row shows:</p>
<ul>
  <li><strong>Report ID</strong> &mdash; Unique identifier linked to the originating run.</li>
  <li><strong>Repository</strong> &mdash; Source repository name.</li>
  <li><strong>Pass / Fail Counts</strong> &mdash; Number of passed and failed test cases, displayed as colored badges.</li>
  <li><strong>Total Tests</strong> &mdash; Total test case count.</li>
  <li><strong>Duration</strong> &mdash; Total run duration.</li>
  <li><strong>Created</strong> &mdash; Timestamp of report generation.</li>
</ul>
<p>
  Click any row to open the detailed <strong>Report Detail</strong> view.
</p>`
      },
      {
        id: 'report-detail',
        title: 'Report Detail View',
        content: `
<p>
  The Report Detail page provides three tabs for analyzing test results:
</p>
<h4>Summary Tab</h4>
<p>
  Displays KPI cards (total tests, passed, failed, duration), a table of failed tests
  with error messages, and a table of all test results with status, suite, duration, and tags.
  Clicking a test name navigates to the <strong>Test History</strong> view for that test.
</p>
<h4>Detailed Report Tab</h4>
<p>
  A rich, interactive tree view of the full test execution &mdash; similar to Robot Framework&rsquo;s
  <code>log.html</code> but integrated directly into RoboScope. It parses the <code>output.xml</code>
  and renders suites, tests, and keywords as an expandable tree hierarchy.
</p>
<p>Features of the Detailed Report tab:</p>
<ul>
  <li><strong>Toolbar</strong> &mdash; <em>Expand All</em> / <em>Collapse All</em> buttons to quickly
      open or close all tree nodes, and a <em>Status Filter</em> dropdown to show All, Passed Only,
      or Failed Only tests.</li>
  <li><strong>Suite Statistics</strong> &mdash; Each suite header shows pass/fail counts
      (e.g., &#10003; 5 &#10007; 2) alongside the duration.</li>
  <li><strong>Keyword Timestamps</strong> &mdash; Keywords display their start time in
      <code>HH:MM:SS.sss</code> format for precise timing analysis.</li>
  <li><strong>Message Log</strong> &mdash; Each keyword&rsquo;s messages are shown with timestamp,
      log level (INFO, WARN, FAIL, DEBUG), and message text. Messages are color-coded by level.</li>
  <li><strong>Inline Screenshots</strong> &mdash; Robot Framework screenshots embedded in
      messages (e.g., from SeleniumLibrary) are rendered inline with proper image display.
      Image sources are automatically resolved to the report assets endpoint.</li>
  <li><strong>Tags &amp; Arguments</strong> &mdash; Test tags are shown as colored chips, and
      keyword arguments are displayed when a keyword node is expanded.</li>
  <li><strong>Error Highlighting</strong> &mdash; Failed tests show their error message in a
      red-highlighted box for quick identification.</li>
</ul>
<h4>HTML Report Tab</h4>
<p>
  Embeds the original Robot Framework HTML report (<code>report.html</code>) in an iframe
  with a toolbar for navigation (back to Summary) and reload. This is the same report you
  would get from running <code>robot</code> on the command line, complete with interactive
  charts, keyword details, and log links.
</p>`,
        tip: 'Use the Detailed Report tab for in-depth debugging with keyword-level timing and screenshots. The Status Filter helps focus on failures quickly.'
      },
      {
        id: 'report-download',
        title: 'ZIP Download',
        content: `
<p>
  Each report can be downloaded as a <strong>ZIP archive</strong> containing all output
  files generated by Robot Framework:
</p>
<ul>
  <li><code>output.xml</code> &mdash; Machine-readable XML output.</li>
  <li><code>report.html</code> &mdash; Interactive HTML report.</li>
  <li><code>log.html</code> &mdash; Detailed execution log.</li>
  <li>Any additional artifacts (screenshots, etc.) captured during the run.</li>
</ul>
<p>
  Click the <strong>Download ZIP</strong> button on the Report Detail page. The archive
  is generated server-side and streamed to your browser.
</p>
<p>
  To analyse results in a spreadsheet or hand them to a test management tool, use
  <strong>Export CSV</strong> or <strong>Export JSON</strong> next to it. Both contain one row per
  test with suite, test name, long name, status, duration, tags, start/end time and error message.
  CSV cells that start with <code>=</code>, <code>+</code>, <code>-</code> or <code>@</code> are
  prefixed with an apostrophe so spreadsheets do not execute them as formulas.
  <strong>Export JUnit</strong> downloads <code>report_&lt;id&gt;_xunit.xml</code>, Robot Framework's
  own xUnit output (converted with <code>rebot</code>), which Jenkins, GitLab and Azure DevOps
  show in their test dashboards.
</p>`
      },
      {
        id: 'report-bulk-delete',
        title: 'Bulk Delete Reports',
        content: `
<p>
  Over time, accumulated reports can consume significant disk space. The Reports page
  provides two deletion mechanisms:
</p>
<ul>
  <li><strong>Individual Delete</strong> &mdash; Click <strong>Delete report</strong> in a run&rsquo;s detail
      panel on the Execution page, or on the Report Detail page, to remove a single report and its
      files. You need the <strong>Editor</strong> role on the report&rsquo;s repository (uploaded
      archives: global <strong>Editor</strong>). The execution run itself is kept.</li>
  <li><strong>Delete All Reports</strong> &mdash; Click the <strong>Delete All</strong> button to
      remove every report in the system. A confirmation dialog ensures you don&rsquo;t
      accidentally wipe data. This action requires the <strong>Admin</strong> role.</li>
</ul>
<p>
  <strong>Note:</strong> Deleting reports is permanent. The associated report files are
  removed from the <code>REPORTS_DIR</code> directory on the server.
</p>`,
        tip: 'Consider downloading important reports as ZIP before performing a bulk delete.'
      },
      {
        id: 'ai-failure-analysis',
        title: 'AI Failure Analysis',
        content: `
<p>
  When a report contains failed tests, the Summary tab shows an
  <strong>AI Failure Analysis</strong> card at the bottom. This feature uses a
  configured LLM provider to automatically analyze test failures and suggest
  root causes and fixes.
</p>
<h4>Prerequisites</h4>
<ul>
  <li>At least one <strong>AI provider</strong> must be configured in
      <strong>Settings &gt; AI Providers</strong> (requires Admin role).</li>
  <li>The report must contain at least one failed test.</li>
</ul>
<h4>How to Use</h4>
<ol>
  <li>Navigate to a report with failed tests. The analysis card is available in <strong>two places</strong>:
      <ul>
        <li><strong>Reports page</strong> &mdash; click a report to open the detail view.</li>
        <li><strong>Execution page</strong> &mdash; click a completed run to expand its detail panel.</li>
      </ul>
  </li>
  <li>Scroll down to the <strong>AI Failure Analysis</strong> card in the Summary tab.</li>
  <li>Click <strong>Analyze Failures</strong>. The analysis typically takes 10&ndash;30 seconds
      depending on the number of failures and the LLM provider speed.</li>
  <li>Once complete, the analysis is displayed as formatted markdown including:
      <ul>
        <li><strong>Root Cause Analysis</strong> &mdash; per-failure diagnosis</li>
        <li><strong>Pattern Detection</strong> &mdash; common themes across failures</li>
        <li><strong>Suggested Fixes</strong> &mdash; actionable code or configuration changes</li>
        <li><strong>Priority Ranking</strong> &mdash; CRITICAL / HIGH / MEDIUM / LOW</li>
      </ul>
  </li>
</ol>
<h4>States</h4>
<ul>
  <li><strong>No provider</strong> &mdash; If no AI provider is configured, a hint message
      directs you to the Settings page.</li>
  <li><strong>Loading</strong> &mdash; A spinner is shown while the LLM processes the request.</li>
  <li><strong>Error</strong> &mdash; If the analysis fails (e.g., API rate limit), the error
      message is shown with a Retry button.</li>
  <li><strong>Completed</strong> &mdash; The analysis result is rendered with a token usage
      counter and a Re-analyze button to run a fresh analysis.</li>
</ul>
<h4>Output Language</h4>
<p>
  The analysis is generated in the <strong>language currently selected in the
  interface</strong> (EN/DE/FR/ES/ZH) &mdash; the prose, headings, and summary
  are localized, while code, Robot Framework keywords, file paths, and the
  suggested patches stay verbatim so they remain valid.
</p>
<h4>Suggested Patches &amp; One-Click Fix</h4>
<p>
  When a fix is concrete enough, the analysis surfaces it as a unified-diff
  <strong>patch</strong> below the prose, showing the affected file. For each
  patch you can:
</p>
<ul>
  <li><strong>Fix automatically</strong> &mdash; applies the patch directly to
      the file in the repository. The change is applied <em>context-first</em>
      (the diff&rsquo;s line numbers are advisory), and is <strong>refused</strong>
      if the surrounding lines no longer match the current file &mdash; so a
      stale patch can never silently corrupt a test. Review the diff first; the
      apply is an explicit, one-click action.</li>
  <li><strong>Copy patch</strong> &mdash; copies the unified diff to the
      clipboard for manual application in your editor.</li>
</ul>
<p>
  The analysis is scoped to the execution it was generated for: opening a
  different run shows that run&rsquo;s own analysis (or none yet), never a stale
  result from a previously-viewed run.
</p>
<p>
  The analysis runs as a background job and does not block other operations.
  Each analysis is an independent LLM call &mdash; re-analyzing may produce
  different results.
</p>
<h4>rf-mcp Knowledge Enrichment</h4>
<p>
  If the <strong>rf-mcp server</strong> is running (configured in Settings &gt; Robot Framework Knowledge),
  the analysis is automatically enriched with Robot Framework keyword documentation.
  The system extracts keyword names from error messages (e.g., &ldquo;No keyword with name
  &lsquo;Click Element&rsquo; found&rdquo;) and looks up their documentation via rf-mcp.
  This provides the LLM with accurate keyword signatures and usage examples, resulting
  in more precise fix suggestions.
</p>`,
        tip: 'The AI analysis works best with descriptive error messages. If your tests use custom failure messages, the LLM can provide more specific fix suggestions. Enable the rf-mcp server for even better results.'
      }
    ]
  },

  // ─── 7. Statistics ─────────────────────────────────────────────────
  {
    id: 'statistics',
    title: 'Statistics',
    icon: '📈',
    subsections: [
      {
        id: 'stats-overview',
        title: 'Statistics Overview',
        content: `
<p>
  The <strong>Statistics</strong> page offers data-driven insights into your testing
  activity over time. It combines KPI cards, trend charts, and flaky test detection
  to help you understand quality trends and identify problem areas.
</p>
<p>
  All data is accessible to any authenticated user (Viewer and above). The page
  automatically fetches fresh data when filters are changed.
</p>`
      },
      {
        id: 'stats-filters',
        title: 'Time Period & Repository Filters',
        content: `
<p>
  Two filter controls appear at the top of the Statistics page:
</p>
<h4>Time Period</h4>
<p>
  Select a pre-defined time window for all statistics:
</p>
<ul>
  <li><strong>7 days</strong> &mdash; Last week of activity.</li>
  <li><strong>14 days</strong> &mdash; Last two weeks.</li>
  <li><strong>30 days</strong> &mdash; Last month (default).</li>
  <li><strong>90 days</strong> &mdash; Last quarter.</li>
  <li><strong>1 year</strong> &mdash; Last 365 days.</li>
</ul>
<h4>Repository Filter</h4>
<p>
  Optionally select a specific repository to narrow the statistics. When set to
  <strong>All Repositories</strong>, aggregated data across all repos is shown.
</p>
<p>
  Changing either filter immediately refreshes all KPI cards, charts, and tables on the page.
</p>`
      },
      {
        id: 'stats-kpi',
        title: 'KPI Cards & Success Rate Chart',
        content: `
<p>
  The Statistics KPI cards provide a deeper view than the Dashboard:
</p>
<ul>
  <li><strong>Total Runs</strong> &mdash; Number of completed runs in the selected period.</li>
  <li><strong>Success Rate</strong> &mdash; Percentage of fully passing runs.</li>
  <li><strong>Average Duration</strong> &mdash; Mean run time.</li>
  <li><strong>Flaky Tests</strong> &mdash; Count of tests that alternate between pass and fail.</li>
</ul>
<h4>Success Rate Over Time</h4>
<p>
  A bar chart shows the daily success rate for the selected period. The X-axis
  represents dates and the Y-axis shows the percentage (0&ndash;100%); hover any
  bar for the exact value and run count. The axis is a continuous timeline:
  every calendar day in the range gets the same slot width, and days with
  <strong>no executions</strong> render as an empty gap (a faint baseline, no
  bar) instead of being collapsed &mdash; so the spacing between bars reflects
  real elapsed time and makes regressions or improvements easy to spot.
</p>`,
        tip: 'A declining success rate trend often indicates new code changes introducing failures. Investigate the specific dates of drops.'
      },
      {
        id: 'pass-fail-trend',
        title: 'Pass/Fail Trend',
        content: `
<p>
  A <strong>stacked bar chart</strong> visualizes the number of passed vs. failed test
  cases per day (or per week for longer time ranges). This complements the success rate
  chart by showing absolute volumes:
</p>
<ul>
  <li><strong>Green bars</strong> represent passed test cases.</li>
  <li><strong>Red bars</strong> represent failed test cases.</li>
</ul>
<p>
  High volumes of green with occasional red spikes indicate a generally healthy test suite
  with periodic issues. Consistent red bars suggest systemic problems that need attention.
</p>`
      },
      {
        id: 'flaky-detection',
        title: 'Flaky Test Detection',
        content: `
<p>
  A <strong>flaky test</strong> is one that alternates between passing and failing without
  any code changes. RoboScope detects flaky tests by analyzing the pass/fail history of
  individual test cases over the selected time period.
</p>
<p>
  The flaky tests table shows:
</p>
<table>
  <thead>
    <tr><th>Column</th><th>Description</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Test Name</strong></td><td>Full qualified name of the flaky test case.</td></tr>
    <tr><td><strong>Flip Count</strong></td><td>Number of times the result changed (pass&rarr;fail or fail&rarr;pass).</td></tr>
    <tr><td><strong>Pass Rate</strong></td><td>Percentage of runs where the test passed.</td></tr>
    <tr><td><strong>Last Result</strong></td><td>Most recent outcome (pass or fail badge).</td></tr>
  </tbody>
</table>
<p>
  Tests are ranked by flip count in descending order. High flip counts indicate
  unreliable tests that should be investigated for timing issues, environment
  dependencies, or non-deterministic behavior.
</p>`,
        tip: 'Flaky tests erode confidence in your test suite. Prioritize fixing tests with the highest flip counts.'
      },
      {
        id: 'stats-refresh',
        title: 'Refresh & Data Staleness',
        content: `
<p>
  Statistics data may become stale as new test runs complete. A staleness banner
  appears at the top of the Statistics page when data has not been refreshed recently.
</p>
<h4>Manual Refresh</h4>
<p>
  Click the <strong>Refresh</strong> button to reload all KPI cards, charts, and tables
  with the latest data. This re-aggregates statistics from the database for the currently
  selected filters.
</p>
<h4>Overview &amp; Deep Analysis Tabs</h4>
<p>
  The Statistics page is divided into two tabs:
</p>
<ul>
  <li><strong>Overview</strong> &mdash; KPI cards, success rate chart, pass/fail trend, and flaky test detection.</li>
  <li><strong>Deep Analysis</strong> &mdash; On-demand analysis of keyword analytics, test quality metrics, maintenance indicators, and source code analysis. Select specific KPIs and start an analysis to explore deeper insights.</li>
</ul>
<h4>Source Analysis (New)</h4>
<p>
  When a project is selected, two additional KPIs become available in the <em>Source Analysis</em> category:
</p>
<ul>
  <li><strong>Source Test Analysis</strong> &mdash; Analyses your <code>.robot</code> source files directly: test case count per file, average lines and keyword steps per test, most frequently used keywords, and a file breakdown.</li>
  <li><strong>Source Library Imports</strong> &mdash; Shows which Robot Framework libraries are imported across your <code>.robot</code> and <code>.resource</code> files, how many files use each library, and their relative distribution.</li>
</ul>
<p>
  These KPIs work independently from execution reports &mdash; they analyse the source files on disk, so you get insights even before running any tests.
</p>
<h4>Library Distribution Fix</h4>
<p>
  The <em>Library Distribution</em> KPI (in the Keyword Analytics category) now correctly resolves library names for well-known Robot Framework keywords. Previously, many keywords showed as &ldquo;Unknown&rdquo; because the <code>output.xml</code> did not always include the library attribute. The system now uses a built-in mapping of 500+ keywords to their libraries (BuiltIn, Collections, SeleniumLibrary, Browser, RequestsLibrary, etc.).
</p>`,
        tip: 'Use the Deep Analysis tab to investigate keyword durations, assertion density, and error patterns across your test suites. Select a project to enable Source Analysis KPIs.'
      }
    ]
  },

  // ─── 7.5 Self-Healing & Resilience ────────────────────────────────
  {
    id: 'self-healing',
    title: 'Self-Healing & Resilience',
    icon: '🩹',
    subsections: [
      {
        id: 'self-healing-overview',
        title: 'How self-healing works',
        content: `
<p>
  Tests drift. A dev renames <code>id=submit</code> to <code>id=submit-btn</code>,
  or wraps a button in a new <code>&lt;form&gt;</code>, and every test that referenced
  the old locator breaks. RoboScope's self-healing library retries failed
  selectors at runtime against the live DOM — the test passes while RoboScope
  records the swap for you to review.
</p>
<h4>Opt-in per keyword</h4>
<p>
  Self-healing is not automatic. You import the library and write the
  healed variant of the keyword instead of the plain Browser one:
</p>
<pre><code>*** Settings ***
Library    Browser
Library    RoboScopeHeal

*** Test Cases ***
Login Works
    New Browser    chromium
    New Page       https://app.example.com/login
    Heal Fill Text    id=user      alice
    Heal Fill Text    id=password  secret
    Heal Click        id=submit
    Get Text          .welcome-banner
</code></pre>
<h4>Three fallback tiers, in order</h4>
<ol>
  <li><strong>Sidecar lookup</strong> &mdash; if the <code>.robot</code> file has a sibling
  <code>&lt;name&gt;.rbs.json</code> from Recorder v2, RoboScope consults the ranked
  candidate list captured at record-time.</li>
  <li><strong>Strategy transposition</strong> &mdash; <code>id=submit</code> probes
  <code>[data-testid=submit]</code>, <code>text=submit</code>, <code>css=input#submit</code>,
  <code>role=button[name="submit"]</code>. Each candidate is verified against the live DOM
  via <code>Get Element Count</code> before being tried — non-unique / zero matches are dropped.</li>
  <li><strong>DOM-walk fingerprint</strong> &mdash; last resort. If the recording stored an
  element fingerprint (tag + id + testid + classes + role + text + ancestor chain),
  RoboScope scans the interactive elements on the live page and picks the best
  multi-signal similarity match above a confidence threshold.</li>
</ol>`,
        tip: 'Self-healing only fires on selector-related errors (Element not found, locator timeout). Assertion failures and other errors propagate untouched — RoboScope refuses to paper over a real regression with a silent swap.'
      },
      {
        id: 'self-healing-safety',
        title: 'Safety envelope',
        content: `
<p>
  Clicking the wrong element at runtime is worse than failing. Every heal
  operation passes through four guard rails:
</p>
<ul>
  <li><strong>Per-test budget</strong> &mdash; at most three heals per test by default.
  A test that needs more than three swaps has drifted too far; RoboScope re-raises
  the original failure instead of papering over it.</li>
  <li><strong>Confidence threshold</strong> &mdash; each candidate has a quality score
  (<code>testid</code> beats <code>aria</code> beats <code>text</code> beats raw XPath).
  Mutating keywords (<code>Heal Click</code>, <code>Heal Fill Text</code>, etc.) need
  0.7+; read-only probes (<code>Heal Get Text</code>) 0.5+.</li>
  <li><strong>Per-call retry budget</strong> &mdash; one alternative, then give up. A
  second failure is the real failure.</li>
  <li><strong>Suspect classification</strong> &mdash; after the run, heals are
  cross-referenced with each test's <code>output.xml</code> outcome. If the test passed,
  the heal is <em>confirmed</em>; if it failed, the heal is <em>suspect</em> (the swap
  may have clicked the wrong element, which is why the test still broke). Only
  confirmed heals offer an Apply-Patch button.</li>
</ul>
<h4>Escape hatch: the <code>no-heal</code> tag</h4>
<p>
  Strict-CI runs can disable healing per-test by adding the <code>no-heal</code>
  tag. The <code>Heal *</code> keywords then delegate straight to the underlying
  Browser keyword without any retry — accurate pass/fail signal for flakiness
  investigations.
</p>`,
        tip: 'Default thresholds, budgets, and the sidecar path are all configurable as Library-import arguments — no monkey-patching.'
      },
      {
        id: 'self-healing-report',
        title: 'Heal report on the run detail',
        content: `
<p>
  Every successful heal is appended to <code>&lt;output_dir&gt;/heal_audit.jsonl</code>
  with the timestamp, keyword, original selector, healed selector, confidence,
  and source (sidecar / transposition / fingerprint). The run-detail panel
  parses this file and renders a compact <strong>Self-healed selectors</strong>
  card per run.
</p>
<ul>
  <li><strong>🩹 Confirmed</strong> &mdash; the test passed after the heal. The card
  offers two actions: <em>Copy patch</em> (unified-diff to your clipboard) and
  <em>Apply patch</em> (editor+ only — writes the swap directly into the
  <code>.robot</code> file with a path-traversal guard and ambiguity check).</li>
  <li><strong>⚠️ Suspect</strong> &mdash; the test failed after the heal. The swap is
  logged but <em>no</em> patch affordance is offered. Investigate before
  accepting.</li>
</ul>
<h4>Apply-patch safety</h4>
<p>
  The <code>POST /runs/&#123;id&#125;/heal-report/&#123;idx&#125;/apply</code> endpoint
  writes the patch atomically (temp file + rename), rejects suspect /
  out-of-bounds / viewer calls, refuses to write if the original selector
  line is missing or ambiguous in the target file, and is idempotent —
  re-applying the same patch returns <code>applied: false</code>.
</p>`,
      },
      {
        id: 'self-healing-diagnosis',
        title: 'Selector diagnosis on failed runs',
        content: `
<p>
  Not every run uses <code>RoboScopeHeal</code>. For failed runs that did <em>not</em>
  heal (or failed even after healing), RoboScope still helps: it scans the run
  output for common locator-failure signatures (<em>Element '...' not found</em>,
  <em>locator(...).click: Timeout</em>, <em>waiting for selector '...'</em>) and
  looks each one up in the recording sidecar. A <strong>Selector diagnosis</strong>
  card shows the failing selector + ranked alternative candidates from the
  original recording — one click to copy, paste into your editor.
</p>`,
      },
      {
        id: 'self-healing-rate-kpi',
        title: 'Heal-rate KPI',
        content: `
<p>
  Healing is a leading indicator. A rising heal rate means the test suite is
  drifting against the app; if you do nothing, tests will start failing
  outright. The Stats overview surfaces this signal via the
  <strong>🩹 Self-healed selectors</strong> card:
</p>
<ul>
  <li>Big number: total heals in the selected time window.</li>
  <li>Sub-line: how many of the runs in that window needed any healing.</li>
  <li>Badges: confirmed vs suspect split.</li>
  <li>Sparkline: per-day heal count across the window.</li>
</ul>
<p>
  The card auto-hides when no runs occurred in the window — fresh installs stay
  visually quiet.
</p>`,
        tip: 'Watch the suspect column. One or two suspects are normal (selector drift without enough signal to heal correctly). A steady stream of suspects means the fingerprint + transposition heuristics are wrong for your codebase — file an issue.'
      },
      {
        id: 'flaky-quarantine',
        title: 'Flaky-test quarantine',
        content: `
<p>
  A test that sometimes passes and sometimes fails on the same commit is
  <em>flaky</em>. RoboScope already detects these automatically (see the
  <strong>Flaky tests</strong> table on the Statistics page), but detection alone
  isn't actionable. <strong>Quarantine</strong> is:
</p>
<h4>Marking a test quarantined</h4>
<ul>
  <li>Open <strong>Statistics</strong>, scroll to the Flaky tests table.</li>
  <li>Editor+ users see a <strong>Mute</strong> button in the Quarantine column.
  Click it &rarr; the test is recorded as quarantined for the selected
  repository.</li>
  <li>The row picks up a <strong>🔕 Quarantined</strong> badge and sorts to the top
  of the table so outstanding mutes stay visible.</li>
  <li>A corresponding audit event lands in the audit log (who muted what, when,
  why).</li>
</ul>
<h4>Runtime effect</h4>
<p>
  When a run is dispatched for a repository that has quarantine entries,
  RoboScope registers a Robot Framework listener that inspects every
  <code>start_test</code>. If the test name matches a quarantine entry, the
  listener calls <code>BuiltIn().skip()</code>. The test shows as <code>SKIP</code>
  in <code>output.xml</code> &mdash; not as <code>FAIL</code> &mdash; so CI summaries
  stop drowning in known-flaky noise.
</p>
<h4>Unquarantine</h4>
<p>
  Toggling the same button (or deleting the row via the API) removes the
  entry. No DB surgery, no config diffing.
</p>`,
        tip: 'Quarantine is always-on for rows that exist. The escape hatch for "let me see the flaky signal for this one CI run" is to unquarantine the specific rows before the run and re-quarantine after. A per-run opt-out flag is deferred to a future story.'
      },
      {
        id: 'self-healing-ai-patches',
        title: 'AI-generated patch suggestions',
        content: `
<p>
  When you run <strong>Analyze failures</strong> on a report, the LLM is
  asked to emit unified-diff patches alongside the prose root-cause
  analysis wherever the fix is concrete enough. A second section
  &mdash; <strong>Suggested patches</strong> &mdash; appears below the markdown
  analysis with a per-file diff preview and a <em>Copy patch</em> button.
</p>
<p>
  These patches are <em>suggestions</em> &mdash; never auto-applied. The
  RoboScope app will not modify your repository unless you copy+paste the
  diff yourself (or use the similar Apply-patch affordance that
  <strong>confirmed</strong> runtime heals offer).
</p>`,
        tip: 'Ambiguous failures (flaky timing, infrastructure issues) never produce a patch block — the prompt explicitly instructs the LLM to stay with prose in those cases.'
      },
    ],
  },

  // ─── 8. Environments ──────────────────────────────────────────────
  {
    id: 'environments',
    title: 'Environments',
    icon: '⚙️',
    subsections: [
      {
        id: 'env-overview',
        title: 'Environment Management',
        content: `
<p>
  The <strong>Environments</strong> page lets you create and manage isolated Python
  virtual environments for test execution. Each environment can have its own set of
  installed packages and environment variables, allowing you to run tests against
  different configurations without conflicts.
</p>
<p>
  Environments are stored under the <code>VENVS_DIR</code> directory
  (default: <code>~/.roboscope/venvs</code>). Managing environments requires the
  <strong>Editor</strong> role or above.
</p>`
      },
      {
        id: 'create-venv',
        title: 'Creating a Virtual Environment',
        content: `
<p>
  To create a new Python virtual environment:
</p>
<p>
  If a project has no environment yet, its editor shows <strong>Set up environment automatically</strong>: one click creates the default environment with Robot Framework and the most important libraries and assigns it to the project.
</p>
<ol>
  <li>Click <strong>New Environment</strong> on the Environments page.</li>
  <li>Enter a <strong>Name</strong> for the environment (e.g., <code>rf7-selenium</code>).</li>
  <li>Optionally provide a <strong>Description</strong> of what this environment is for.</li>
  <li>Click <strong>Create</strong>.</li>
</ol>
<p>
  RoboScope creates a Python <code>venv</code> in the background using the system Python.
  The creation process typically takes a few seconds. Once ready, the environment
  status changes from <code>creating</code> to <code>ready</code>.
</p>
<p>
  Each environment automatically includes <code>pip</code> and <code>setuptools</code>.
  You will then need to install Robot Framework and any required libraries.
</p>`,
        tip: 'Name environments descriptively, e.g., "rf7-browser" or "rf6-selenium", so team members know which libraries are included.'
      },
      {
        id: 'env-python-source',
        title: 'Python Source: Own Interpreter or Imported venv',
        content: `
<p>
  When creating an environment you choose where its Python comes from:
</p>
<ul>
  <li><strong>New virtual environment</strong> (default): RoboScope creates and manages a
  <code>uv</code> venv under <code>VENVS_DIR</code>.</li>
  <li><strong>RoboScope's own Python environment</strong>: tests run with the interpreter
  RoboScope itself was started in. No extra venv is created, so all libraries RoboScope ships
  (Robot Framework, Browser, RoboScopeHeal, …) are available immediately. Packages installed here
  are shared with RoboScope, so uninstalling is blocked.</li>
  <li><strong>Import existing virtual environment</strong>: point RoboScope at a venv that already
  exists on the server (the folder containing <code>bin/python</code>, on Windows
  <code>Scripts\\python.exe</code>). The Python version is detected automatically.</li>
</ul>
<p>
  The last two options require the <strong>Admin</strong> role. RoboScope never deletes an
  imported venv or its own interpreter: deleting such an environment only removes it from RoboScope.
  The environment card shows a <em>RoboScope Python</em> or <em>Imported venv</em> badge.
</p>`
      },
      {
        id: 'install-packages',
        title: 'Installing Packages',
        content: `
<p>
  After creating an environment, you can install Python packages in two ways:
</p>
<h4>Popular Robot Framework Libraries</h4>
<p>
  A curated list of commonly used packages is available for one-click installation:
</p>
<ul>
  <li><code>robotframework</code> &mdash; The core Robot Framework.</li>
  <li><code>robotframework-seleniumlibrary</code> &mdash; Selenium-based browser testing.</li>
  <li><code>robotframework-browser</code> &mdash; Playwright-based browser testing (requires Node.js + <code>rfbrowser init</code>).</li>
  <li><code>robotframework-browser-batteries</code> &mdash; Playwright-based browser testing, self-contained (no Node.js needed, recommended).</li>
  <li><code>robotframework-requests</code> &mdash; HTTP API testing.</li>
  <li><code>robotframework-databaselibrary</code> &mdash; Database testing.</li>
  <li><code>robotframework-sshlibrary</code> &mdash; SSH connections.</li>
  <li><code>robotframework-excellibrary</code> &mdash; Excel file handling.</li>
</ul>
<p>
  <strong>Note:</strong> Only one Browser library variant can be installed at a time.
  If you try to install <code>robotframework-browser</code> while <code>robotframework-browser-batteries</code>
  is already installed (or vice versa), you will be asked to uninstall the other variant first.
</p>
<h4>Browser Library Init Status</h4>
<p>
  When <code>robotframework-browser</code> (standard) is installed, it requires an additional
  initialization step (<code>rfbrowser init</code>) to download Playwright browsers. RoboScope
  shows the init status next to the package:
</p>
<ul>
  <li>&#x2705; <strong>Browser initialized</strong> &mdash; <code>rfbrowser init</code> was run successfully.</li>
  <li>&#x26A0;&#xFE0F; <strong>rfbrowser init required</strong> &mdash; Browsers not yet downloaded. Click the <strong>Run rfbrowser init</strong> button to trigger initialization.</li>
</ul>
<p>
  The <code>robotframework-browser-batteries</code> variant always shows &#x2705; since it is self-contained.
</p>
<h4>PyPI Search</h4>
<p>
  For any other package, use the <strong>search field</strong> to find packages on PyPI.
  Enter a package name, select the desired version, and click <strong>Install</strong>.
  The installation runs as a background task and the package list updates when complete.
</p>
<p>
  Installed packages are shown in a table with their name, version, and a
  <strong>Uninstall</strong> button.
</p>`,
        tip: 'For browser testing, use robotframework-browser-batteries to avoid Node.js setup. Only choose robotframework-browser if you need a specific Playwright version.'
      },
      {
        id: 'env-variables',
        title: 'Environment Variables',
        content: `
<p>
  Each environment can define <strong>environment variables</strong> that are injected
  into the process when tests are executed. This is useful for:
</p>
<ul>
  <li>Setting <code>BROWSER</code> to control which browser Selenium uses.</li>
  <li>Providing <code>BASE_URL</code> for application-under-test configuration.</li>
  <li>Storing <code>API_KEY</code> or other credentials without hardcoding them in test files.</li>
</ul>
<p>
  To manage variables, expand an environment on the <strong>Environments</strong> page and
  use the <strong>Variables</strong> section (Editor role or higher). Click
  <strong>Add Variable</strong> to create an entry, <strong>Edit</strong> to change it, or
  <strong>Delete</strong> to remove it. Names must be valid environment-variable names
  (letters, digits, underscores). Names that would break the Python environment or load
  foreign code &mdash; such as <code>PATH</code>, <code>VIRTUAL_ENV</code>,
  <code>PYTHONPATH</code>, <code>PYTHONHOME</code>, <code>LD_PRELOAD</code> or
  <code>DYLD_*</code> &mdash; are rejected.
</p>
<p>
  Every run that uses the environment receives the variables as process environment
  variables &mdash; for local runs and inside Docker containers. Read them in a suite as
  <code>%{BASE_URL}</code>, e.g. <code>Should Be Equal    %{BASE_URL}    https://staging</code>.
  If a run variable (<code>ROBOT_&lt;name&gt;</code> in Docker) has the same name, the run variable wins.
  The Flow Editor checks each <code>%{NAME}</code> against the repository's environment (its own,
  else the default) and marks names it does not define in orange &mdash; a warning only, since the
  server's own environment may still provide them.
</p>
<p>
  Mark a variable as <strong>Secret</strong> to encrypt it at rest. Secret values are never
  shown again; when editing, leave the value empty to keep the stored one. They are decrypted
  only when a run starts.
</p>`,
        tip: 'Avoid storing highly sensitive credentials as environment variables. Consider using a secrets manager for production deployments.'
      },
      {
        id: 'docker-build',
        title: 'Docker Build & Image Staleness',
        content: `
<h4>Docker Build Terminal</h4>
<p>
  When building a Docker image for an environment, RoboScope streams the build output
  live to a <strong>terminal component</strong> in the UI. The terminal features a pulsing
  dot indicator during active builds, auto-scroll to follow new output, and a
  show/hide toggle to collapse the terminal when not needed.
</p>
<h4>Image Staleness Detection</h4>
<p>
  After installing or removing packages, the Docker image may become outdated. RoboScope
  tracks when packages were last changed (<code>packages_changed_at</code>) and when
  the image was last built (<code>docker_image_built_at</code>). If packages have changed
  since the last build, an <strong>amber warning banner</strong> appears in the Execution
  and Explorer views, prompting you to rebuild the image.
</p>
<p>
  Click the <strong>Rebuild</strong> button to start a new Docker build that incorporates
  the latest package changes.
</p>
<h4>Browser Library Initialization</h4>
<p>
  When using <code>robotframework-browser</code>, RoboScope automatically checks whether
  the Browser library's <code>node_modules</code> are properly initialized after installation.
  If initialization is needed, a status indicator shows <strong>initializing</strong> in the UI,
  and a pre-run check ensures the Browser library is ready before test execution begins.
</p>
<h4>Custom Dockerfile &amp; Your Own Image</h4>
<p>
  Open <strong>Dockerfile (view / edit)</strong> in the Docker section to change the generated
  Dockerfile, or use <strong>Import file…</strong> to load your own (it is only stored when you
  click <strong>Save Dockerfile</strong>). A saved Dockerfile replaces the generated one for every
  following build and is marked with a <strong>Customized Dockerfile</strong> badge;
  <strong>Reset to generated</strong> goes back to the package-based Dockerfile. With a saved
  Dockerfile, a build no longer requires packages in the environment. The file must start with a
  <code>FROM</code> instruction (only <code>ARG</code> lines may precede it) and is limited to 100 KB.
</p>
<p>
  Under <strong>Use your own image</strong> you can enter an existing image reference
  (e.g. <code>registry.example.com/team/rf-image:1.0</code>). It is marked <strong>Custom image</strong>,
  is never reported as outdated, and is pulled on the first run if it is not present locally.
  Building a RoboScope image again (or <strong>Back to RoboScope-built image</strong>) switches
  back to a managed image.
</p>
<p>
  <strong>Contract for custom images and Dockerfiles:</strong> the container is started with the
  command <code>python -m robot --outputdir /output …</code>, the working directory
  <code>/workspace</code> (your repository, mounted read-only) and <code>/output</code> (writable,
  for the results). The image must therefore provide a <code>python</code> on the <code>PATH</code>
  with <code>robotframework</code> installed, plus every library your tests import. Do not set an
  <code>ENTRYPOINT</code> that swallows the command. Saving a Dockerfile and choosing an image need
  the same permission as building one, and are unavailable when package management is disabled.
</p>`
      },
      {
        id: 'clone-delete-env',
        title: 'Cloning & Deleting Environments',
        content: `
<p>
  To save time when setting up similar environments:
</p>
<h4>Clone</h4>
<p>
  Click the <strong>Clone</strong> button on an existing environment. This creates a
  new environment with the same installed packages and environment variables. You will
  be prompted to provide a new name. Cloning is useful when you need a slight variation
  of an existing setup (e.g., testing with a different Robot Framework version).
</p>
<h4>Delete</h4>
<p>
  Click the <strong>Delete</strong> button and confirm the dialog to permanently remove
  an environment. This deletes the virtual environment directory and all associated
  configuration. Runs that were configured to use a deleted environment will need to
  be updated to use a different one.
</p>`
      }
    ]
  },

  // ─── 9. Settings ──────────────────────────────────────────────────
  {
    id: 'settings',
    title: 'Settings',
    icon: '🔧',
    subsections: [
      {
        id: 'settings-overview',
        title: 'Settings Overview',
        content: `
<p>
  The <strong>Settings</strong> page is accessible only to users with the
  <strong>Admin</strong> role. It provides user management capabilities and
  application-wide configuration options.
</p>
<p>
  Non-admin users will not see the Settings entry in the sidebar navigation.
  Attempting to access the settings URL directly with insufficient permissions
  results in a redirect to the Dashboard.
</p>
<h4>How settings are shown</h4>
<p>
  The <strong>General</strong> and <strong>AI &amp; Assistant</strong> tabs group the settings by topic: each
  feature switch comes first, followed by what depends on it (who may use it, its limits); the switches that
  load code into runs are last. Every setting has a name and a short description; its technical key (for example
  <code>features.assistant</code>) stands small underneath, because the API and this documentation use it. A
  feature switch also names its environment variable (for example <code>ROBOSCOPE_FEATURE_ASSISTANT</code>); a
  switch set that way cannot be changed here. <em>Who may …</em> settings are role pickers.
</p>`
      },
      {
        id: 'user-management',
        title: 'User Management',
        content: `
<p>
  The user management section displays a table of all registered users with the
  following columns:
</p>
<ul>
  <li><strong>Email</strong> &mdash; The user&rsquo;s login email address.</li>
  <li><strong>Name</strong> &mdash; Display name shown in the header and run history.</li>
  <li><strong>Role</strong> &mdash; Current role assignment (Viewer, Runner, Editor, Admin).</li>
  <li><strong>Status</strong> &mdash; Active or inactive badge.</li>
  <li><strong>Created</strong> &mdash; Account creation date.</li>
  <li><strong>Actions</strong> &mdash; Edit and delete buttons.</li>
</ul>
<h4>Creating a User</h4>
<p>
  Click <strong>Add User</strong> and fill in the form:
</p>
<ol>
  <li>Enter the <strong>Email</strong> (must be unique).</li>
  <li>Enter a <strong>Display Name</strong>.</li>
  <li>Set the initial <strong>Password</strong> (minimum 6 characters).</li>
  <li>Assign a <strong>Role</strong>.</li>
  <li>Click <strong>Create</strong>.</li>
</ol>
<p>
  The new user can immediately log in with the provided credentials.
</p>`
      },
      {
        id: 'role-assignment',
        title: 'Role Assignment',
        content: `
<p>
  To change a user&rsquo;s role, click the <strong>Edit</strong> button on their row.
  In the edit dialog, select the new role from the dropdown and save.
</p>
<p>
  Role changes take effect on the user&rsquo;s next API request. If the user is
  currently logged in, their JWT token still contains the old role until it is
  refreshed. For immediate effect, the user should log out and log back in.
</p>
<h4>Role Assignment Guidelines</h4>
<table>
  <thead>
    <tr><th>Role</th><th>Best For</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Viewer</strong></td><td>Stakeholders, managers, and team members who only need to review results.</td></tr>
    <tr><td><strong>Runner</strong></td><td>QA engineers who need to trigger test runs but not modify test code.</td></tr>
    <tr><td><strong>Editor</strong></td><td>Test developers who write and maintain Robot Framework tests.</td></tr>
    <tr><td><strong>Admin</strong></td><td>System administrators responsible for user management and configuration.</td></tr>
  </tbody>
</table>`,
        tip: 'Follow the principle of least privilege: assign the minimum role needed for each user\'s responsibilities.'
      },
      {
        id: 'activate-deactivate',
        title: 'Activate & Deactivate Users',
        content: `
<p>
  Instead of deleting a user, you can <strong>deactivate</strong> their account:
</p>
<ul>
  <li>Click the <strong>Edit</strong> button on the user row.</li>
  <li>Toggle the <strong>Active</strong> switch to off.</li>
  <li>Save the changes.</li>
</ul>
<p>
  Deactivated users cannot log in and their existing JWT tokens are rejected.
  However, their run history and associated data are preserved. To restore access,
  simply toggle the Active switch back on.
</p>
<p>
  <strong>Deleting</strong> a user permanently removes their account. Use the
  <strong>Delete</strong> button and confirm the dialog. This action cannot be undone.
</p>`,
        tip: 'Prefer deactivation over deletion for users who may return. This preserves their historical activity data.'
      },
      {
        id: 'password-reset',
        title: 'Password Reset',
        content: `
<p>
  Admins can reset any user&rsquo;s password directly from the Users tab:
</p>
<ol>
  <li>Navigate to <strong>Settings &gt; Users</strong>.</li>
  <li>Click the <strong>Reset Password</strong> button on the user&rsquo;s row.</li>
  <li>Enter the new password (minimum 6 characters) in the dialog.</li>
  <li>Click <strong>Set Password</strong>.</li>
</ol>
<p>
  The password change takes effect immediately. The user&rsquo;s existing sessions
  remain valid, but they will need the new password for their next login.
</p>`,
        tip: 'Communicate the new password to the user through a secure channel. Consider asking them to change it again on first login.'
      },
      {
        id: 'api-tokens',
        title: 'API Tokens',
        content: `
<p>
  The <strong>API Tokens</strong> tab in Settings allows administrators to create tokens for
  CI/CD pipelines and service accounts. Tokens provide programmatic access to the RoboScope API
  without requiring interactive login.
</p>
<h4>Creating a Token</h4>
<ol>
  <li>Navigate to <strong>Settings &gt; API Tokens</strong>.</li>
  <li>Click <strong>Create Token</strong>.</li>
  <li>Enter a <strong>name</strong> (e.g., &ldquo;Jenkins Pipeline&rdquo;).</li>
  <li>Select a <strong>role</strong> &mdash; either <em>Runner</em> (can trigger runs) or <em>Editor</em> (can also modify files and settings).</li>
  <li>Optionally set an <strong>expiry date</strong>. Tokens without an expiry remain valid until revoked.</li>
  <li>Click <strong>Create</strong>. The token is displayed once &mdash; copy it immediately.</li>
</ol>
<h4>Using a Token</h4>
<p>
  Include the token in the <code>Authorization</code> header of your HTTP requests:
</p>
<p><code>Authorization: Bearer rbs_...</code></p>
<p>
  All tokens use the <code>rbs_</code> prefix for easy identification. The token value is
  stored as a SHA-256 hash in the database &mdash; it cannot be recovered after creation.
</p>
<h4>Revoking a Token</h4>
<p>
  Click the <strong>Revoke</strong> button next to any token to immediately invalidate it.
  Revoked tokens cannot be restored.
</p>`,
        tip: 'Use short-lived tokens with expiry dates for CI/CD pipelines to reduce security risk. Create separate tokens for each pipeline or service.'
      },
      {
        id: 'outbound-webhooks',
        title: 'Outbound Webhooks',
        content: `
<p>
  The <strong>Webhooks</strong> tab in Settings lets you configure outbound HTTP notifications
  that are sent whenever test run events occur. This is useful for integrating RoboScope with
  chat tools (Slack, Teams), monitoring systems, or custom dashboards.
</p>
<h4>Creating a Webhook</h4>
<ol>
  <li>Navigate to <strong>Settings &gt; Webhooks</strong>.</li>
  <li>Click <strong>Add Webhook</strong>.</li>
  <li>Enter the <strong>target URL</strong> (must be HTTPS for production use).</li>
  <li>Enter an optional <strong>secret</strong> for HMAC-SHA256 payload signing.</li>
  <li>Select the <strong>events</strong> you want to subscribe to:
    <code>run.started</code>, <code>run.passed</code>, <code>run.failed</code>,
    <code>run.error</code>, <code>run.cancelled</code>, <code>run.timeout</code>, <code>repair.finished</code>.
  </li>
  <li>Click <strong>Save</strong>.</li>
</ol>
<h4>Payload Signatures</h4>
<p>
  If a secret is configured, each delivery includes an <code>X-RoboScope-Signature</code> header
  containing an HMAC-SHA256 signature of the request body. Verify this signature on the receiving
  end to ensure the payload was sent by RoboScope and has not been tampered with.
</p>
<h4>Delivery Log &amp; Retries</h4>
<p>
  RoboScope keeps a delivery log for each webhook showing status codes, timestamps, and response
  bodies. Failed deliveries are retried up to 3 times with exponential backoff. Use the
  <strong>Test Ping</strong> button to verify connectivity before relying on the webhook.
</p>`,
        tip: 'Use the Test Ping button after creating a webhook to verify that your endpoint receives payloads correctly before waiting for a real run event.'
      },
      {
        id: 'git-webhook-trigger',
        title: 'Git Webhook Trigger',
        content: `
<p>
  RoboScope can automatically trigger test runs when code is pushed to a Git repository.
  The <strong>Webhooks</strong> tab in Settings displays an <strong>inbound webhook URL</strong>
  that you can configure in your GitHub or GitLab repository settings.
</p>
<h4>Setup</h4>
<ol>
  <li>Copy the inbound webhook URL from <strong>Settings &gt; Webhooks</strong>.</li>
  <li>In your Git hosting platform (GitHub or GitLab), go to your repository&rsquo;s webhook settings.</li>
  <li>Add the RoboScope URL as a new webhook.</li>
  <li>Select <strong>Push events</strong> as the trigger.</li>
  <li>Save the webhook configuration.</li>
</ol>
<h4>How It Works</h4>
<p>
  When a push event is received, RoboScope matches the incoming <code>git_url</code> against
  configured projects (with or without <code>.git</code> suffix). It extracts the branch name
  from the <code>refs/heads/...</code> reference and automatically creates an
  <code>ExecutionRun</code> for the matched project on the pushed branch.
</p>`,
        tip: 'Make sure your RoboScope instance is reachable from your Git hosting platform. For GitHub, the webhook URL must be publicly accessible or use a tunnel for local development.'
      },
      {
        id: 'audit-log',
        title: 'Audit Log',
        content: `
<p>
  The <strong>Audit Log</strong> tab in Settings provides a comprehensive record of all
  write operations (POST, PUT, PATCH, DELETE) performed in RoboScope. This is essential
  for compliance, security monitoring, and debugging.
</p>
<h4>What Is Logged</h4>
<p>
  Each audit log entry captures:
</p>
<ul>
  <li><strong>Timestamp</strong> &mdash; When the action occurred.</li>
  <li><strong>User</strong> &mdash; Who performed the action (username).</li>
  <li><strong>Action</strong> &mdash; The HTTP method and endpoint (e.g., POST /runs).</li>
  <li><strong>Resource</strong> &mdash; The type and ID of the affected resource.</li>
  <li><strong>IP Address</strong> &mdash; The client IP address.</li>
  <li><strong>Details</strong> &mdash; Additional context stored as JSON (e.g., changed fields).</li>
</ul>
<h4>Filtering &amp; Export</h4>
<p>
  Use the filter controls to narrow down entries by action type, resource type, or user.
  The paginated table supports navigating through large log volumes. Click
  <strong>Export CSV</strong> to download the filtered log entries for external analysis or
  archival purposes.
</p>
<h4>Retention Enforcement</h4>
<p>
  A background scheduler runs every 24 hours to enforce retention policies. Reports and runs
  older than the configured <code>report_retention_days</code> setting are automatically deleted.
  Administrators can also trigger retention enforcement manually via
  <strong>Settings &gt; Audit Log &gt; Run Retention</strong>.
</p>`,
        tip: 'Export audit logs regularly for compliance purposes. The CSV export includes all fields and respects any active filters.'
      },
      {
        id: 'secrets-encryption',
        title: 'Secrets Encryption',
        content: `
<p>
  Environment variables can be marked as <strong>secret</strong> to protect sensitive values
  such as API keys, passwords, and tokens. Secret variables are encrypted at rest using
  Fernet symmetric encryption, derived from the application&rsquo;s <code>SECRET_KEY</code>.
</p>
<h4>Marking a Variable as Secret</h4>
<ol>
  <li>Navigate to <strong>Environments</strong> and select an environment.</li>
  <li>In the <strong>Variables</strong> section, add or edit a variable.</li>
  <li>Toggle the <strong>Secret</strong> switch to enable encryption.</li>
  <li>Save the variable. The value is encrypted immediately.</li>
</ol>
<h4>How It Works</h4>
<ul>
  <li>Secret values are stored as encrypted ciphertext in the database.</li>
  <li>The UI displays secret values as <code>********</code> &mdash; they cannot be read back.</li>
  <li>Values are decrypted only at test execution time, when they are injected into the
      test runner&rsquo;s environment.</li>
  <li>Legacy plaintext secrets (created before encryption was enabled) continue to work
      through graceful fallback.</li>
</ul>`,
        tip: 'Always use a strong, unique SECRET_KEY in production. If the SECRET_KEY changes, previously encrypted secrets will become unreadable.'
      },
      {
        id: 'insecure-tls',
        title: 'Corporate Networks &amp; Self-Signed Certificates',
        content: `
<p>
  Behind a corporate proxy that intercepts HTTPS with its own certificate authority, package
  installs, <code>rfbrowser init</code>, Git syncs and PyPI lookups fail with
  <em>certificate verify failed</em> / <em>self-signed certificate in certificate chain</em>.
</p>
<h4>Preferred: trust the corporate CA</h4>
<p>
  Point the tools at your CA bundle before starting RoboScope: <code>SSL_CERT_FILE</code> (uv, Python),
  <code>NODE_EXTRA_CA_CERTS</code> (Node.js / Playwright download) and <code>GIT_SSL_CAINFO</code> (Git).
</p>
<h4>Escape hatch: ignore the trust chain</h4>
<p>
  Set <code>INSECURE_TLS=true</code> in <code>.env</code> and restart. RoboScope then disables
  certificate verification for everything it talks to: uv (venv creation, package installs),
  npm and the Playwright browser download during <code>rfbrowser init</code>, Git clone/pull/push,
  PyPI package search, AI providers, webhooks, SSO identity providers, Docker image builds and the
  recorder browser. A warning is logged at startup.
</p>`,
        tip: 'INSECURE_TLS disables every certificate check — a man-in-the-middle can read and alter all traffic. Use it only inside a trusted network, at your own risk.'
      },
      {
        id: 'identity-providers',
        title: 'Identity Providers (SSO)',
        content: `
<p>
  RoboScope supports <strong>Single Sign-On (SSO)</strong> via OpenID Connect (OIDC).
  Once an identity provider is configured and enabled, a corresponding
  <strong>Sign in with &hellip;</strong> button appears on the login screen and your
  users no longer need a separate RoboScope password.
</p>
<p>
  Supported provider types:
</p>
<ul>
  <li><strong>Azure AD / Microsoft Entra ID</strong></li>
  <li><strong>Google Workspace</strong></li>
  <li><strong>GitHub</strong></li>
  <li><strong>Generic OIDC</strong> &mdash; any standards-compliant OIDC issuer
      (Okta, Keycloak, Auth0, Authentik, &hellip;)</li>
</ul>

<h4>1. Prepare the application at your IdP</h4>
<p>
  In your IdP&rsquo;s admin console, register a new web application and note the
  <strong>Client ID</strong> and <strong>Client Secret</strong>. Set the
  <strong>Redirect URI</strong> to:
</p>
<p><code>https://&lt;your-roboscope-host&gt;/auth/sso/callback</code></p>
<p>
  RoboScope shows the exact URL on the configuration form (with a copy button).
  The application must be allowed to request the scopes
  <code>openid profile email</code> at minimum. If you want group-based team
  assignment, also enable a <strong>groups</strong> claim
  (Azure AD: <em>Token configuration</em> &rarr; add <em>groups</em> claim;
  Keycloak: add a <em>group membership</em> mapper).
</p>

<h4>2. Create the provider in RoboScope</h4>
<ol>
  <li>Open <strong>Admin &gt; Identity Providers</strong> in the sidebar.</li>
  <li>Click <strong>Add Provider</strong>.</li>
  <li>Fill in the form:
    <ul>
      <li><strong>Name</strong> &mdash; label shown on the login button (e.g. &ldquo;Company SSO&rdquo;).</li>
      <li><strong>Provider Type</strong> &mdash; one of the four types above.</li>
      <li><strong>Issuer URL</strong> &mdash; the OIDC issuer / discovery base URL.
          Examples:
        <ul>
          <li>Azure AD: <code>https://login.microsoftonline.com/&lt;tenant-id&gt;/v2.0</code></li>
          <li>Google: <code>https://accounts.google.com</code></li>
          <li>GitHub: <code>https://token.actions.githubusercontent.com</code> or your OIDC proxy</li>
          <li>Generic: the URL where <code>/.well-known/openid-configuration</code> is served</li>
        </ul>
      </li>
      <li><strong>Client ID</strong> &mdash; from the IdP application.</li>
      <li><strong>Client Secret</strong> &mdash; from the IdP application. Stored encrypted at rest (Fernet).</li>
      <li><strong>Scopes</strong> &mdash; default <code>openid profile email</code>; add more (e.g. <code>groups</code>, <code>offline_access</code>) as chips.</li>
      <li><strong>Group claim name</strong> &mdash; the JWT claim that holds the user&rsquo;s groups (default <code>groups</code>).</li>
    </ul>
  </li>
</ol>

<h4>3. Run the Dry-Run probe</h4>
<p>
  Before the provider can be saved, click <strong>Run Dry-Run</strong>. The probe
  fetches the OIDC discovery document, validates the JWKS endpoint, the
  configured scopes, and the group claim name. The result is shown inline:
</p>
<ul>
  <li><strong>Passed</strong> &mdash; the <strong>Save</strong> button is unlocked.</li>
  <li><strong>Failed</strong> &mdash; expand the row to see which check failed
      (most common: wrong issuer URL, blocked outbound network, scope not
      whitelisted at the IdP).</li>
</ul>
<p>
  Editing any field after a successful dry-run marks the probe as
  <em>stale</em> &mdash; you must re-run it before saving.
</p>

<h4>4. Hand-off artifact</h4>
<p>
  After the first save you can download a <strong>PDF or Markdown handoff</strong>
  from the provider edit page. The artifact lists everything the IdP admin needs
  (Redirect URI, required scopes, group claim) and is generated in the same
  language as the UI &mdash; useful when RoboScope and IdP are managed by
  different teams.
</p>

<h4>5. First user sign-in</h4>
<p>
  Once the provider is enabled, the login page shows a
  <strong>Sign in with <em>&lt;Name&gt;</em></strong> button. On first SSO login a
  RoboScope user account is created automatically and linked to the IdP subject.
  If a local password account already exists for the same email, the user is
  asked to confirm linking (consent screen).
</p>

<h4>Group-to-Team mapping</h4>
<p>
  Under <strong>Admin &gt; Teams</strong> you can map IdP group names to
  RoboScope teams. On every SSO login the user&rsquo;s team membership is
  re-synchronised from the configured group claim. Use
  <strong>Bulk-create teams from IdP groups</strong> on the Teams page to
  bootstrap mappings from groups already observed during recent logins.
</p>

<h4>Discovery cache</h4>
<p>
  OIDC discovery documents are cached for 24&nbsp;h to keep logins fast and
  resilient to short IdP outages. The provider list shows a
  <strong>stale-cache badge</strong> when the cache is older than 24&nbsp;h.
  Trigger a manual refresh from the provider list page.
</p>

<h4>Emergency bypass</h4>
<p>
  If your IdP is unreachable, an admin can still log in with the local
  <code>admin@roboscope.local</code> account (or any other local password
  account) via the <strong>Use password instead</strong> link on the login page.
  This link can be hidden under <strong>Settings &gt; Security &gt; Hide
  password form</strong> once SSO is fully rolled out.
</p>`,
        tip: 'Always run the Dry-Run probe before saving and before rolling out to users. The check catches 90% of misconfigurations (wrong issuer, missing scope, unreachable JWKS) without affecting end users.'
      },
      {
        id: 'feature-governance',
        title: 'Feature Governance (locking down package management)',
        content: `
<p>
  On a shared or remote install where Python environments are administered
  centrally, you can disable <strong>package management</strong> so end users
  cannot install, uninstall, upgrade packages, build Docker images, or run
  <code>rfbrowser init</code> against the managed environment.
</p>
<h4>How to disable it</h4>
<ul>
  <li><strong>From the UI</strong> &mdash; under <strong>Settings &gt; General &gt; Package management</strong>, switch off <em>Allow package management</em> (<code>features.packageManagement</code>).</li>
  <li><strong>From the deployment</strong> (hard lock) &mdash; set the environment variable <code>ROBOSCOPE_FEATURE_PACKAGE_MANAGEMENT=false</code> on the server. This wins over the in-app toggle and shows it as 🔒 locked (non-editable). Changing an environment variable takes effect on the next restart.</li>
</ul>
<p>
  Resolution precedence is <strong>environment variable &rarr; database setting &rarr; default (enabled)</strong>.
</p>
<h4>What changes when it's off</h4>
<ul>
  <li>The Environments page hides install / uninstall / upgrade / build controls and shows a read-only notice; the installed-package list stays visible.</li>
  <li>The corresponding API endpoints are refused server-side (HTTP 403) &mdash; the lock cannot be bypassed via the API, and the block is recorded in the Audit Log.</li>
</ul>
<h4>Role floor</h4>
<p>
  When package management is left <em>on</em>, you can still raise the minimum
  role required for each operation under the <code>features.packageManagement.role.*</code>
  settings (default <strong>Editor</strong>).
</p>`,
        tip: 'Use the environment-variable lock (not just the in-app toggle) on installs where end users should never touch environments — it can’t be changed from inside the app.'
      }
    ]
  },

  // ─── 10. AI & Assistant ──────────────────────────────────────────
  {
    id: 'ai-generation',
    title: 'AI & Assistant',
    icon: '🤖',
    subsections: [
      {
        id: 'ai-overview',
        title: 'Overview',
        content: `
<p>
  RoboScope integrates with <strong>Large Language Models (LLMs)</strong> to provide
  AI-powered features for Robot Framework test development:
</p>
<ul>
  <li><strong>The Assistant</strong> &mdash; Work with the application, and build and repair tests, in a conversation; see the <em>Assistant</em> chapter.</li>
  <li><strong>AI Failure Analysis</strong> &mdash; Automatically analyze test failures in reports
      to identify root causes and suggest fixes.</li>
</ul>
<p>
  All AI features require at least one <strong>LLM provider</strong> to be configured in
  <strong>Settings &gt; AI &amp; Assistant</strong>.
</p>`
      },
      {
        id: 'ai-providers',
        title: 'Configuring LLM Providers',
        content: `
<p>
  Navigate to <strong>Settings &gt; AI &amp; Assistant</strong> (Admin role required)
  and click <strong>Add Provider</strong>. RoboScope supports four provider types:
</p>
<table>
  <thead>
    <tr><th>Provider</th><th>API Key</th><th>Base URL</th><th>Notes</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>OpenAI</strong></td>
      <td>Required (<code>sk-...</code>)</td>
      <td>Auto (api.openai.com)</td>
      <td>GPT-4.1, GPT-4o, o3, o4-mini</td>
    </tr>
    <tr>
      <td><strong>Anthropic</strong></td>
      <td>Required</td>
      <td>Auto (api.anthropic.com)</td>
      <td>Claude Sonnet/Opus 4.6, Haiku 4.5</td>
    </tr>
    <tr>
      <td><strong>OpenRouter</strong></td>
      <td>Required</td>
      <td>Auto (openrouter.ai)</td>
      <td>Access to 100+ models from various providers</td>
    </tr>
    <tr>
      <td><strong>Ollama (Local)</strong></td>
      <td>Not needed</td>
      <td>Auto (localhost:11434)</td>
      <td>Free, private, runs on your machine</td>
    </tr>
  </tbody>
</table>
<p>
  You can add multiple providers and set one as the <strong>default</strong>.
  The model field accepts both suggested models and custom model names (type any
  model name your provider supports).
</p>`
      },
      {
        id: 'ai-ollama-setup',
        title: 'Setting Up Ollama (Local LLM)',
        content: `
<p>
  <strong>Ollama</strong> lets you run LLMs locally on your machine for free, with
  complete privacy &mdash; no data leaves your computer. To set it up:
</p>
<ol>
  <li><strong>Install Ollama</strong> &mdash; Download from
      <code>ollama.com</code> and install it. On macOS it runs as a menu bar app,
      on Linux as a system service.</li>
  <li><strong>Pull a model</strong> &mdash; Open a terminal and run:<br />
      <code>ollama pull mistral</code><br />
      Other popular models: <code>llama3.3</code>, <code>deepseek-r1</code>,
      <code>dolphin-mistral</code>, <code>codellama</code>, <code>qwen3</code>.
      Larger models produce better results but require more RAM.</li>
  <li><strong>Verify it&rsquo;s running</strong> &mdash; Run <code>ollama list</code> to see
      your installed models. The Ollama API should be accessible at
      <code>http://localhost:11434</code>.</li>
  <li><strong>Add provider in RoboScope</strong> &mdash; Go to Settings &gt; AI &amp; Assistant,
      click Add Provider:
      <ul>
        <li><strong>Provider Type:</strong> Ollama (Local)</li>
        <li><strong>Model:</strong> Type the exact model name from <code>ollama list</code>
            (e.g., <code>mistral:latest</code> or <code>dolphin-mistral:latest</code>)</li>
        <li><strong>API Key:</strong> Leave empty (disabled automatically)</li>
        <li><strong>Base URL:</strong> Leave empty for default (<code>http://localhost:11434</code>),
            or enter a custom URL if Ollama runs on a different host/port</li>
        <li>Check <strong>Set as default</strong> if this is your only provider</li>
      </ul>
  </li>
</ol>
<h4>Troubleshooting</h4>
<ul>
  <li><strong>&ldquo;model not found&rdquo;</strong> &mdash; The model name in RoboScope must
      exactly match what <code>ollama list</code> shows (including the <code>:latest</code> tag
      if applicable).</li>
  <li><strong>Connection refused</strong> &mdash; Make sure the Ollama application is running.
      On macOS check the menu bar icon; on Linux run <code>systemctl status ollama</code>.</li>
  <li><strong>Slow generation</strong> &mdash; Local models are slower than cloud APIs,
      especially on machines without a GPU. Generation can take 30&ndash;120 seconds
      for complex specifications.</li>
</ul>`,
        tip: 'For best results, use models with at least 7B parameters (e.g., mistral, llama3.1). Smaller models may produce incomplete or incorrect Robot Framework syntax.'
      },
      {
        id: 'ai-tests-in-chat',
        title: 'The Generate Dialog Is Gone',
        content: `
<p>
  The single-prompt generation has been <strong>removed</strong>: the <strong>Generate</strong> and
  <strong>Extract Spec</strong> dialogs of the Explorer and the
  endpoints behind them no longer exist. Tests are built in a conversation with the
  <strong>Assistant</strong>, which looks at the real application, shows each change as a diff and writes
  nothing into the project without your approval (see <em>Building and Repairing Tests in the Chat</em>).
</p>
<p>
  What stays: AI failure analysis and its patch suggestions, provider management, keyword knowledge,
  the <code>.roboscope</code> spec editor and the Xray bridge. Old generation jobs remain readable.
</p>`
      }
    ]
  },

  // ─── 11. Advanced ─────────────────────────────────────────────────
  {
    id: 'advanced',
    title: 'Advanced',
    icon: '💡',
    subsections: [
      {
        id: 'websocket-updates',
        title: 'WebSocket Live Updates',
        content: `
<p>
  RoboScope uses <strong>WebSocket</strong> connections to deliver real-time updates
  without page refreshes. The frontend establishes a WebSocket connection upon login
  via the <code>useWebSocket</code> composable.
</p>
<h4>What Gets Updated Live</h4>
<ul>
  <li><strong>Run status changes</strong> &mdash; When a run transitions between states
      (pending &rarr; running &rarr; passed/failed), the status badge updates instantly
      on the Execution page, Dashboard, and any open Run Detail view.</li>
  <li><strong>Output streaming</strong> &mdash; Standard output and error from running tests
      are streamed to the Run Detail view in near real-time.</li>
  <li><strong>Sync progress</strong> &mdash; Repository sync operations update their status
      via WebSocket when completed.</li>
</ul>
<p>
  If the WebSocket connection is lost (e.g., due to a network interruption), the client
  automatically attempts to reconnect. A brief notification appears in the header
  area when the connection is disrupted.
</p>`,
        tip: 'If live updates seem stuck, check the browser console for WebSocket errors. A page refresh re-establishes the connection.'
      },
      {
        id: 'keyboard-shortcuts',
        title: 'Keyboard Shortcuts',
        content: `
<p>
  RoboScope supports several keyboard shortcuts for faster navigation and editing:
</p>
<table>
  <thead>
    <tr><th>Shortcut</th><th>Action</th><th>Context</th></tr>
  </thead>
  <tbody>
    <tr><td><code>Ctrl+S</code> / <code>Cmd+S</code></td><td>Save file</td><td>Explorer editor</td></tr>
    <tr><td><code>Ctrl+F</code> / <code>Cmd+F</code></td><td>Find in file</td><td>Explorer editor</td></tr>
    <tr><td><code>Ctrl+H</code> / <code>Cmd+H</code></td><td>Find and replace</td><td>Explorer editor</td></tr>
    <tr><td><code>Ctrl+G</code> / <code>Cmd+G</code></td><td>Go to line</td><td>Explorer editor</td></tr>
    <tr><td><code>Ctrl+Z</code> / <code>Cmd+Z</code></td><td>Undo</td><td>Explorer editor</td></tr>
    <tr><td><code>Ctrl+Shift+Z</code> / <code>Cmd+Shift+Z</code></td><td>Redo</td><td>Explorer editor</td></tr>
    <tr><td><code>Escape</code></td><td>Close modal/dialog</td><td>Global</td></tr>
  </tbody>
</table>
<p>
  All keyboard shortcuts follow platform conventions: <code>Ctrl</code> on Windows/Linux,
  <code>Cmd</code> on macOS.
</p>`
      },
      {
        id: 'workflow-tips',
        title: 'Tips for Efficient Workflows',
        content: `
<p>
  Make the most of RoboScope with these practical tips:
</p>
<h4>Organize Repositories Thoughtfully</h4>
<ul>
  <li>Use one repository per project or test domain (e.g., <code>web-tests</code>, <code>api-tests</code>).</li>
  <li>Enable auto-sync on Git repositories used in CI/CD workflows.</li>
  <li>Use descriptive repository names so team members can quickly identify the right one.</li>
</ul>
<h4>Leverage Environments</h4>
<ul>
  <li>Create separate environments for different testing contexts (e.g., Selenium vs. Browser Library).</li>
  <li>Clone environments when you only need to change one or two packages.</li>
  <li>Use environment variables to externalize configuration like URLs and credentials.</li>
</ul>
<h4>Monitor Quality Trends</h4>
<ul>
  <li>Check the Statistics page weekly to spot success rate regressions early.</li>
  <li>Address flaky tests promptly &mdash; they undermine trust in the test suite.</li>
  <li>Use the repository filter to isolate problems to specific test suites.</li>
</ul>
<h4>Team Collaboration</h4>
<ul>
  <li>Assign appropriate roles to team members following the principle of least privilege.</li>
  <li>Use the Dashboard as a shared team status board for testing progress.</li>
  <li>Download reports as ZIP archives when you need to share results outside of RoboScope.</li>
</ul>`
      },
      {
        id: 'troubleshooting',
        title: 'Troubleshooting Common Issues',
        content: `
<p>
  If you encounter problems, consult the following common issues and solutions:
</p>
<h4>Run Stays in "Pending" Status</h4>
<p>
  The task executor processes one run at a time. If another run is currently executing,
  your run will wait in the queue. Check the Execution page for any long-running or
  stuck runs and cancel them if necessary.
</p>
<h4>Git Clone or Sync Fails</h4>
<ul>
  <li>Verify the repository URL is correct and accessible from the server.</li>
  <li>For private repositories, ensure credentials or SSH keys are configured.</li>
  <li>Check if the specified branch exists on the remote.</li>
  <li>Review the server logs for detailed error messages.</li>
</ul>
<h4>Run Fails with "Error" Status</h4>
<p>
  An <code>error</code> status (different from <code>failed</code>) means the run could
  not be started or crashed unexpectedly. Common causes:
</p>
<ul>
  <li>Robot Framework is not installed in the selected environment.</li>
  <li>Required Python libraries are missing.</li>
  <li>The target path does not exist in the repository.</li>
  <li>Permission issues on the workspace or reports directory.</li>
</ul>
<h4>WebSocket Connection Issues</h4>
<p>
  If live updates are not working:
</p>
<ul>
  <li>Ensure your browser supports WebSockets (all modern browsers do).</li>
  <li>Check if a reverse proxy or firewall is blocking WebSocket connections.</li>
  <li>Look for connection errors in the browser&rsquo;s developer console (<code>F12</code>).</li>
  <li>Refresh the page to re-establish the connection.</li>
</ul>
<h4>Reports Not Generated</h4>
<p>
  If a run completes but no report appears:
</p>
<ul>
  <li>The run may have failed before Robot Framework produced <code>output.xml</code>.</li>
  <li>Check the run&rsquo;s stderr output for Python or Robot Framework errors.</li>
  <li>Verify that the <code>REPORTS_DIR</code> directory is writable by the application.</li>
</ul>`,
        tip: 'For persistent issues, check the backend logs with "make docker-logs" or review the uvicorn console output in development mode.'
      },
      {
        id: 'i18n',
        title: 'Language Support',
        content: `
<p>
  RoboScope supports multiple interface languages:
</p>
<table>
  <thead>
    <tr><th>Code</th><th>Language</th></tr>
  </thead>
  <tbody>
    <tr><td><code>en</code></td><td>English</td></tr>
    <tr><td><code>de</code></td><td>Deutsch (German)</td></tr>
    <tr><td><code>fr</code></td><td>Fran&ccedil;ais (French)</td></tr>
    <tr><td><code>es</code></td><td>Espa&ntilde;ol (Spanish)</td></tr>
    <tr><td><code>zh</code></td><td>&#20013;&#25991; (Simplified Chinese)</td></tr>
  </tbody>
</table>
<p>
  To switch languages, use the <strong>language selector</strong> in the application header.
  The selected language is saved to your browser&rsquo;s local storage and persists
  across sessions. All UI labels, buttons, and messages adapt to the selected
  language. This documentation is written in English, German, French, and
  Spanish; when the interface is set to Chinese, the docs fall back to English.
</p>`
      },
      {
        id: 'api-access',
        title: 'API Access',
        content: `
<p>
  RoboScope exposes a full REST API under <code>/api/v1/</code>. Everything the
  interface does is available programmatically.
</p>
<h4>Authentication</h4>
<p>
  The API uses JWT bearer tokens. Request a token from the login endpoint:
</p>
<p>
  <code>POST /api/v1/auth/login</code> with <code>{"email": "...", "password": "..."}</code>
</p>
<p>
  Send the returned token as an <code>Authorization: Bearer &lt;token&gt;</code>
  header on every request.
</p>
<h4>Key endpoints</h4>
<table>
  <thead>
    <tr><th>Endpoint</th><th>Description</th></tr>
  </thead>
  <tbody>
    <tr><td><code>GET /api/v1/repos</code></td><td>List all repositories</td></tr>
    <tr><td><code>POST /api/v1/runs</code></td><td>Start a new run</td></tr>
    <tr><td><code>GET /api/v1/reports</code></td><td>List reports</td></tr>
    <tr><td><code>GET /api/v1/stats/kpis</code></td><td>Fetch KPI data</td></tr>
  </tbody>
</table>
<p>
  The full API documentation with all endpoints, parameters, and response
  formats is available in the interactive <strong>Swagger UI</strong> at
  <code>/api/v1/docs</code>.
</p>`
      },
      {
        id: 'harness-cli',
        title: 'Harness CLI for Your Own Coding Agent',
        content: `
<p>
  If you work with a coding agent of your own (Claude Code, GitHub Copilot, Cursor, Codex), the
  harness gives it what the Assistant uses inside RoboScope, as a command line tool
  <code>roboscope</code> in the package <code>robotframework-roboscope</code>:
</p>
<pre><code>pip install robotframework-roboscope</code></pre>
<p>
  The package is published on PyPI from the next CLI release on; until it is available there, install
  the wheel from the <code>wheels/</code> folder of the RoboScope distribution. Install it into the test
  project's own Python environment (Python 3.11+, Robot Framework 7.1+), then run
  <code>roboscope skill</code> in the project's root: it writes the agent instructions as a Claude Code
  skill and as a section of <code>AGENTS.md</code>.
</p>
<ul>
  <li><code>roboscope targets</code>, <code>facts</code> &mdash; the target map and the facts of your setup.</li>
  <li><code>roboscope session start</code>, <code>step</code>, <code>observe</code> &mdash; single keywords
      against the target, and a page digest with verified locators.</li>
  <li><code>roboscope keywords</code>, <code>run</code>, <code>failures</code> &mdash; keyword search, run and
      dry run with a failure digest.</li>
</ul>
<p>
  Every step and every run stays within the target map, secrets stay names (<code>%{NAME}</code>) and
  print as <code>***</code>. The CLI makes no model calls and sends no telemetry. In <strong>server
  mode</strong> it uses this RoboScope server's team environments and runs.
</p>`
      }
    ]
  },

  // ─── 12. Legal & About ──────────────────────────────────────────
  {
    id: 'legal',
    title: 'Legal & About',
    icon: 'info',
    subsections: [
      {
        id: 'footer',
        title: 'Footer',
        content: `
<p>
  A footer is displayed at the bottom of every page, containing:
</p>
<ul>
  <li>The <strong>copyright notice</strong> for viadee Unternehmensberatung AG.</li>
  <li>A link to the <strong>viadee.de</strong> website.</li>
  <li>A link to the <strong>Imprint</strong> (legal notice) page.</li>
</ul>`
      },
      {
        id: 'imprint',
        title: 'Imprint',
        content: `
<p>
  The <strong>Imprint</strong> page provides the legal notice required by German law
  (Impressum). It contains the company details of <em>viadee Unternehmensberatung AG</em>,
  including address, contact information, board of directors, commercial register entry,
  and VAT identification number.
</p>
<p>
  Access the Imprint page via the footer link or by navigating to <code>/imprint</code>.
</p>`
      }
    ]
  }
]

export default en
