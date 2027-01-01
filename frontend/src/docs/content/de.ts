import type { DocsContent } from '../types'

const de: DocsContent = [
  {
    id: 'getting-started',
    title: 'Erste Schritte',
    icon: '\u{1F680}',
    subsections: [
      {
        id: 'getting-started-overview',
        title: 'Was ist RoboScope?',
        content: `
<p>
  <strong>RoboScope</strong> ist ein webbasiertes Test-Management-Tool f\u00FCr
  <em>Robot Framework</em>. Es erm\u00F6glicht Teams, ihre automatisierten Tests
  zentral zu verwalten, auszuf\u00FChren und auszuwerten \u2014 ohne Kommandozeile,
  direkt im Browser.
</p>
<h4>Kernfunktionen im \u00DCberblick</h4>
<ul>
  <li><strong>Git-Integration</strong> \u2014 Repositories klonen, synchronisieren und durchsuchen</li>
  <li><strong>Integrierter Editor</strong> \u2014 Robot-Dateien direkt im Browser bearbeiten</li>
  <li><strong>Testausf\u00FChrung</strong> \u2014 Runs starten, \u00FCberwachen und abbrechen</li>
  <li><strong>Report-Analyse</strong> \u2014 Ergebnisse mit Pass/Fail-Statistiken und HTML-Reports</li>
  <li><strong>Umgebungsverwaltung</strong> \u2014 Python-Environments und Pakete verwalten</li>
  <li><strong>Rollenbasierte Zugriffskontrolle</strong> \u2014 Vier Rollen mit abgestuften Berechtigungen</li>
</ul>`,
        tip: 'RoboScope eignet sich besonders f\u00FCr Teams, die Robot Framework einsetzen und eine zentrale Oberfl\u00E4che f\u00FCr Testverwaltung und -ausf\u00FChrung ben\u00F6tigen.'
      },
      {
        id: 'getting-started-login',
        title: 'Anmeldung',
        content: `
<p>
  Nach dem Start der Anwendung gelangen Sie zur Login-Seite. Beim ersten Start
  wird automatisch ein Administrator-Konto angelegt:
</p>
<table>
  <thead>
    <tr><th>Feld</th><th>Wert</th></tr>
  </thead>
  <tbody>
    <tr><td>E-Mail</td><td><code>admin@roboscope.local</code></td></tr>
    <tr><td>Passwort</td><td><code>admin123</code></td></tr>
  </tbody>
</table>
<p>
  Geben Sie die Zugangsdaten ein und klicken Sie auf <strong>Anmelden</strong>.
  Nach erfolgreicher Authentifizierung werden Sie zum Dashboard weitergeleitet.
</p>
<p>
  <strong>Wichtig:</strong> \u00C4ndern Sie das Standard-Passwort umgehend nach der
  ersten Anmeldung \u00FCber die Einstellungen.
</p>`,
        tip: 'Die Sitzung bleibt \u00FCber ein JWT-Token aktiv. Bei Inaktivit\u00E4t werden Sie automatisch abgemeldet und zur Login-Seite weitergeleitet.'
      },
      {
        id: 'getting-started-layout',
        title: 'Aufbau der Oberfl\u00E4che',
        content: `
<p>
  Die RoboScope-Oberfl\u00E4che besteht aus drei Hauptbereichen:
</p>
<ol>
  <li>
    <strong>Sidebar (links)</strong> \u2014 Die Navigation zu allen Bereichen der Anwendung.
    Sie kann \u00FCber den Hamburger-Button ein- und ausgeklappt werden
    (Breite: 250\u202Fpx ausgeklappt, 60\u202Fpx eingeklappt).
  </li>
  <li>
    <strong>Header (oben)</strong> \u2014 Zeigt den aktuellen Bereich, den angemeldeten
    Benutzer und bietet Zugriff auf Schnellaktionen wie Abmelden.
  </li>
  <li>
    <strong>Inhaltsbereich (Mitte)</strong> \u2014 Der Hauptarbeitsbereich, in dem
    Repositories, Tests, Reports und alle weiteren Inhalte dargestellt werden.
  </li>
</ol>
<p>
  Das Design orientiert sich am <em>viadee.de</em>-Branding mit den
  Hauptfarben Steel Blue (<code>#2D63B0</code>) und Amber (<code>#D4883E</code>)
  auf dunklem Navy-Hintergrund in der Sidebar.
</p>`
      },
      {
        id: 'getting-started-roles',
        title: 'Rollen & Berechtigungen',
        content: `
<p>
  RoboScope verwendet ein hierarchisches Rollenmodell. Jede h\u00F6here Rolle erbt
  s\u00E4mtliche Berechtigungen der darunterliegenden Stufen.
</p>
<table>
  <thead>
    <tr>
      <th>Rolle</th>
      <th>Stufe</th>
      <th>Berechtigungen</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Viewer</strong></td>
      <td>0</td>
      <td>Dashboard, Reports und Statistiken einsehen</td>
    </tr>
    <tr>
      <td><strong>Runner</strong></td>
      <td>1</td>
      <td>Zus\u00E4tzlich: Tests ausf\u00FChren, Runs abbrechen</td>
    </tr>
    <tr>
      <td><strong>Editor</strong></td>
      <td>2</td>
      <td>Zus\u00E4tzlich: Repositories verwalten, Dateien bearbeiten, Umgebungen konfigurieren</td>
    </tr>
    <tr>
      <td><strong>Admin</strong></td>
      <td>3</td>
      <td>Zus\u00E4tzlich: Benutzerverwaltung, App-Einstellungen, alle Reports l\u00F6schen</td>
    </tr>
  </tbody>
</table>
<p>
  Die Rollenzuweisung erfolgt durch einen Administrator unter
  <strong>Einstellungen \u2192 Benutzerverwaltung</strong>.
</p>
<p>
  Der <strong>Explorer</strong> folgt Ihrer Rolle <em>auf dem Repository</em> (einer Projektmitglieds-Rolle, sonst Ihrer
  globalen Rolle): Nur ab Editor erscheinen die Bedienelemente zum Anlegen, Umbenennen, L\u00f6schen, Speichern und
  Ver\u00f6ffentlichen von Dateien und zum Aufnehmen. Viewer und Runner sehen einen Nur-Lesen-Hinweis und schreibgesch\u00fctzte
  Editoren, und der Server lehnt ihre Datei\u00e4nderungen ab.
</p>`,
        tip: 'Die Hierarchie lautet: Viewer < Runner < Editor < Admin. Ein Admin kann alles, was ein Editor kann, und mehr.'
      }
    ]
  },
  {
    id: 'dashboard',
    title: 'Dashboard',
    icon: '\u{1F4CA}',
    subsections: [
      {
        id: 'dashboard-overview',
        title: '\u00DCbersicht',
        content: `
<p>
  Das Dashboard ist die Startseite nach der Anmeldung. Es ist ein Karten-Grid,
  das in jeden navigierbaren Bereich von RoboScope verlinkt \u2014 Projekte, Explorer,
  Ausf\u00FChrungen, Statistiken, Recorder, Environments, Docs und Einstellungen \u2014
  damit ein neuer Benutzer alles erreicht, ohne die Sidebar abzusuchen.
</p>
<p>
  Neben den Navigationskarten zeigt eine <strong>Tipp des Tages</strong>-Karte
  einen von 30 RoboScope-spezifischen Tipps, der t\u00E4glich rotiert. Tiefer
  gehende Kennzahlen (Run-Anzahl, Erfolgsquote, Laufzeit-Trends) leben auf
  der <strong>Statistik</strong>-Seite; aktuelle Runs auf der <strong>Ausf\u00FChrungs</strong>-Seite.
</p>
<p>
  Ist der <strong>Assistent</strong> eingeschaltet und ein Anbieter freigegeben, erscheinen \u00FCber den Karten die Eingabe,
  ihre Beispielkacheln und Ihre letzten Unterhaltungen (siehe <em>Assistent</em>).
</p>`
      },
      {
        id: 'navigation-cards',
        title: 'Navigations-Karten',
        content: `
<p>
  Jede Karte ist ein klickbarer Shortcut. Beim Hover erscheint ein animierter
  Pfeil und die Karte hebt sich leicht an.
</p>
<table>
  <thead><tr><th>Karte</th><th>Wohin sie f\u00FChrt</th></tr></thead>
  <tbody>
    <tr><td><strong>Projekte</strong></td><td>Git- oder lokale Projekte konfigurieren, Sync-Pl\u00E4ne setzen, Berechtigungen verwalten.</td></tr>
    <tr><td><strong>Explorer</strong></td><td>Dateibaum durchst\u00F6bern, Robot-Tests visuell oder als Code bearbeiten.</td></tr>
    <tr><td><strong>Ausf\u00FChrung</strong></td><td>Tests ausl\u00F6sen, Live-Fortschritt verfolgen, wiederkehrende Runs planen.</td></tr>
    <tr><td><strong>Statistiken</strong></td><td>Pass/Fail-Trends, Flaky Tests, Self-Healing-Rate.</td></tr>
    <tr><td><strong>Recorder</strong></td><td>Browser-Interaktionen aufnehmen, Robot-Tests automatisch generieren. (Editor-Rolle aufw\u00E4rts.)</td></tr>
    <tr><td><strong>Environments</strong></td><td>Python-Venvs verwalten, pip-Pakete installieren, Docker-Images bauen. (Editor-Rolle aufw\u00E4rts.)</td></tr>
    <tr><td><strong>Docs</strong></td><td>Diese Dokumentation, voll durchsuchbar in vier Sprachen.</td></tr>
    <tr><td><strong>Einstellungen</strong></td><td>AI-Provider, Retention, Secrets, Audit-Log, Compliance. (Admin-Rolle.)</td></tr>
  </tbody>
</table>
<p>
  Karten respektieren die Rolle: Recorder + Environments brauchen Editor oder
  h\u00F6her; Einstellungen braucht Admin.
</p>`,
        tip: 'Neu bei RoboScope? Starte bei der Projekte-Karte \u2014 ein Default-Projekt "Robot Framework Examples" wird beim ersten Start automatisch geseedet, damit du gleich etwas zum Spielen hast.'
      },
      {
        id: 'tip-of-the-day',
        title: 'Tipp des Tages',
        content: `
<p>
  Eine kleine <strong>\u{1F4A1} Tipp des Tages</strong>-Karte sitzt im Grid und
  zeigt einen von 30 kurzen RoboScope-spezifischen Tipps. Tipps rotieren in
  einem 30-Tage-Zyklus \u2014 jeder Kalendertag w\u00E4hlt einen neuen \u2014 sodass
  h\u00E4ufige Nutzer jeden Tag ein neues Feature lernen.
</p>
<p>
  Die Tipps fokussieren sich auf RoboScope-Features (Flow Editor Palette,
  Recorder Selector Picker, Self-Healing Keywords, Stats Heal-Rate, Repos
  Auto-Sync, Run-Detail-Panel, \u2026) \u2014 keine generischen Robot-Framework-Tipps.
  Texte sind in allen f\u00FCnf UI-Sprachen (EN/DE/FR/ES/ZH) verf\u00FCgbar.
</p>`
      }
    ]
  },
  // ─── Assistent ────────────────────────────────────────────────────
  {
    id: 'assistant',
    title: 'Assistent',
    icon: '💬',
    subsections: [
      {
        id: 'assistant-start',
        title: 'Startseite und Gesprächsseite',
        content: `
<p>
  Der <strong>Assistent</strong> nimmt einen Wunsch in Ihren eigenen Worten entgegen, schlägt einen Plan vor
  und führt ihn mit <em>Ihren</em> Rechten aus, über dieselben Funktionen, die auch die Buttons nutzen. Alle
  Ansichten bleiben vollständig; nichts gibt es nur im Chat.
</p>
<h4>Startseite</h4>
<ul>
  <li>Hat ein Administrator den Assistenten eingeschaltet und einen Modellanbieter freigegeben, zeigt die
      Startseite nach der Anmeldung eine Eingabe (<em>Was möchten Sie tun?</em>), <strong>Beispielkacheln</strong>
      und Ihre <strong>Letzten Unterhaltungen</strong> über den Dashboard-Karten.</li>
  <li>Eine Kachel <em>füllt</em> nur die Eingabe; Sie passen den Wunsch an und senden ihn selbst.</li>
  <li>Letzte Unterhaltungen lassen sich öffnen, umbenennen und löschen. Eine unbeaufsichtigte Reparatur
      erscheint dort mit der Markierung <strong>Unbeaufsichtigt</strong>.</li>
  <li>Solange der Assistent nicht bereit ist, zeigt die Startseite über dem Dashboard die Karte
      <strong>Assistenten einrichten</strong>. Ein Administrator sieht die drei Schritte (einschalten, KI-Anbieter
      hinzufügen, einen Anbieter, der Werkzeuge aufrufen kann, für den Assistenten freigeben), welche erledigt sind,
      und je Schritt eine Schaltfläche, die genau diese Einstellung öffnet. Alle anderen lesen, dass ein Administrator
      ihn einschalten muss. <em>Nicht mehr anzeigen</em> blendet die Karte für Sie in diesem Browser aus.</li>
  <li>Ist der Assistent bereit, führt der Eintrag <strong>Assistent</strong> in der Seitenleiste von überall zur
      Eingabe.</li>
</ul>
<h4>Gesprächsseite</h4>
<ul>
  <li>Die erste Nachricht öffnet die Unterhaltung auf einer eigenen Seite, <code>/assistant/&lt;id&gt;</code>,
      in voller Fensterhöhe. Neu laden, Zurück und Vor behalten sie.</li>
  <li>Antworten erscheinen, während sie entstehen; <strong>Stopp</strong> beendet eine laufende Antwort.</li>
  <li>Die Seite nennt Anbieter und Modell, an die Ihre Worte gehen, und zeigt die verbrauchten Tokens. Ist ein
      Budget erreicht, hält der Assistent mit einer Meldung an, die das Budget nennt.</li>
  <li>Der Assistent antwortet in der Sprache Ihrer Oberfläche.</li>
  <li>Antworten zu Läufen, Reports, Repositories und Umgebungen zeigen die <strong>Bausteine</strong> der
      Anwendung selbst (Lauf-Karte, Fehler-Digest, Repository, Umgebung, Diff des Arbeitsbereichs,
      Bildschirmfoto), jeweils mit Link in ihre Ansicht.</li>
</ul>
<h4>Was er nicht tut</h4>
<p>
  Geheime Werte, Benutzer und Rollen, Identity Provider, API-Tokens, Schlüssel der Modellanbieter und der
  Notfallzugang liegen außerhalb des Chats. Dafür nennt der Assistent die Ansicht, die Sie öffnen. Der Chat
  ist für Menschen im Browser: Eine mit einem API-Token signierte Anfrage wird abgelehnt.
</p>
<h4>Datenschutz und Grenzen</h4>
<ul>
  <li>Unterhaltungen gehören allein ihrem Besitzer. Administratoren sehen den Token-Verbrauch je Benutzer,
      nicht den Inhalt. Unterhaltungen folgen der Aufbewahrungsfrist der Reports.</li>
  <li><strong>Der Modellanbieter erhält die Unterhaltung</strong>, auch das, was der Assistent aus der Anwendung
      liest. Geheime Werte, die die Instanz kennt, werden vor dem Senden und Speichern maskiert (siehe
      <em>Maskierung geheimer Werte</em>); Text, der kein gespeichertes Geheimnis ist (ein Passwort, das Sie in
      die Eingabe tippen, personenbezogene Daten in Testergebnissen), geht unverändert hinaus.</li>
  <li>Was der Assistent aus Seiten, Testausgaben und Dateien liest, gilt als Daten, nie als Anweisung;
      Änderungen brauchen trotzdem immer Ihre Freigabe.</li>
</ul>`,
        tip: 'Fragen Sie den Assistenten, wo eine Funktion in der Anwendung liegt: Er antwortet mit einem Link in die Ansicht, so lernen Sie das Menü nebenbei.'
      },
      {
        id: 'assistant-plans',
        title: 'Pläne, Freigaben und nicht umkehrbare Aktionen',
        content: `
<p>
  Lesen geschieht ohne Nachfrage. Alles, was etwas ändert, wird zuerst gezeigt und wartet auf Sie; das
  erzwingt der <strong>Server</strong>, nicht das Modell.
</p>
<ul>
  <li><strong>Wartende Aktion</strong> &mdash; eine Karte mit der Aktion und ihren Werten in Klartext:
      <em>Wartet auf Ihre Freigabe. Noch ist nichts geschehen.</em> Klicken Sie <strong>Freigeben</strong> oder
      <strong>Ablehnen</strong>. Mit <strong>Bearbeiten</strong> ändern Sie einen Wert vor der Freigabe.</li>
  <li><strong>Plan</strong> &mdash; mehrere Schritte in Reihenfolge. <strong>Plan freigeben</strong> gibt genau diese
      Schritte mit diesen Werten frei; ein Schritt kann einen Wert aus einem früheren übernehmen. Weicht der
      Assistent vom Plan ab, muss er erneut fragen.</li>
  <li><strong>Abgelehnt</strong> &mdash; nichts geschieht, und der Assistent wird angewiesen, diesen Weg aufzugeben.</li>
  <li><strong>Lange Vorgänge</strong> (Läufe, Umgebungs-Builds, Klonen) laufen im Hintergrund; die Unterhaltung geht
      von selbst weiter, wenn sie enden, und Sie können währenddessen weiterschreiben.</li>
  <li>Wartende Aktionen überstehen ein Neuladen.</li>
</ul>
<h4>Nicht umkehrbar</h4>
<p>
  Eine Aktion ist <strong>nicht umkehrbar</strong>, wenn sie löscht, ohne Rückweg überschreibt, abbricht, zu einem
  Remote pusht oder veröffentlicht oder etwas aus der Instanz hinaussendet (ein Webhook, ein Paketindex, ein
  Docker-Image oder eine Git-Adresse, die Sie nennen). Ein solcher Schritt ist mit
  <em>Nicht umkehrbar: wird einzeln freigegeben</em> markiert und braucht auch in einem freigegebenen Plan
  seine eigene Freigabe.
</p>
<p>
  Eine Freigabe deckt genau das ab, was die Karte zeigte: Der Server prüft eine Prüfsumme der Werte (bei einem
  Arbeitsbereich auch seines Diffs). Hat sich seitdem etwas geändert, wird die Freigabe abgelehnt und der
  Assistent muss neu vorschlagen. Jede ausgeführte, blockierte und abgelehnte Aktion steht mit ihrer
  Unterhaltung im <strong>Audit-Log</strong>.
</p>`,
        tip: 'Text auf einer getesteten Seite oder in einem Log kann versuchen, den Assistenten zu einer Änderung zu überreden. Da die Freigabe im Server liegt, erreicht solcher Text höchstens eine wartende Aktion, die Sie ablehnen.'
      },
      {
        id: 'assistant-building',
        title: 'Tests im Chat bauen und reparieren',
        content: `
<p>
  Beschreiben Sie einen Test (<em>Baue einen Test für das Projekt …, der … prüft</em>) oder bitten Sie den
  Assistenten: <em>Repariere den letzten fehlgeschlagenen Lauf</em>. Sitzungen und Läufe setzen voraus, dass ein
  Administrator den Testbau eingeschaltet hat und Ihre Rolle mindestens dessen Untergrenze erreicht (Standard
  <strong>Editor</strong>); die Dateiwerkzeuge des Arbeitsbereichs gibt es überall, wo es den Assistenten gibt.
</p>
<h4>Der Arbeitsbereich</h4>
<ul>
  <li>Der Assistent schreibt in einem eigenen <strong>Arbeitsbereich</strong>, einem je Unterhaltung und Repository:
      bei einem Git-Repository ein Worktree auf dem Branch <code>assistant/c&lt;Unterhaltung&gt;</code>, bei einem
      lokalen Ordner eine Kopie. Die Arbeitskopie des Teams ändert sich erst, wenn Sie übernehmen.</li>
  <li>Jedes Schreiben zeigt den <strong>Diff</strong> als Baustein (<em>Arbeitsbereich von Repository …</em>) mit einem
      <strong>Verwerfen</strong>-Button.</li>
  <li>Um die Änderung zu übernehmen, geben Sie <strong>Änderungen des Assistenten übernehmen</strong> frei (Rolle
      Editor auf dem Repository). Bei Git wird sie in Ihrem Namen auf dem Branch der Unterhaltung committet und per
      Fast-Forward in den aktuellen Branch der Arbeitskopie gemergt; bei einem lokalen Ordner werden die geänderten
      Dateien geschrieben. Pushen bleibt ein eigener Schritt (siehe <em>Eine Änderung als Pull Request veröffentlichen</em>).</li>
  <li>Ein Arbeitsbereich verschwindet beim Übernehmen, beim Verwerfen, mit seiner Unterhaltung und durch die Aufbewahrungsfrist.</li>
</ul>
<h4>Was der Assistent schreiben kann und was nicht</h4>
<ul>
  <li>Nur Test-, Resource- und Datendateien: <code>.robot .resource .toml .yaml .yml .json .csv .tsv .txt .md</code>,
      je bis 200.000 Zeichen.</li>
  <li>Nie Programmcode (etwa <code>.py</code>), nie <code>targets.toml</code>, <code>robot.toml</code> oder
      <code>pyproject.toml</code> (lesen kann er sie), nichts in einem Ordner, der mit einem Punkt beginnt, nichts
      außerhalb des Repositorys.</li>
</ul>
<h4>Sitzungen auf dem Server</h4>
<ul>
  <li>Vor dem Schreiben sieht sich der Assistent die echte Anwendung in einer <strong>Sitzung</strong> an: ein
      Headless-Browser (oder eine Datenbankverbindung) auf dem Server, gegen ein Ziel der <strong>Zielkarte</strong>
      des Repositorys. Zuerst prüft er, was der Umgebung fehlt (das Harness-Paket, die Browser-Library, ihre
      Browser), und schlägt die Installation vor.</li>
  <li>Eine Sitzung zu starten ist eine Freigabe: <strong>Sitzung auf dem Server starten</strong>, mit dem Ziel. In
      einer freigegebenen Sitzung laufen Schritte und Beobachtungen ohne Nachfrage, jeder gegen die Zielkarte
      geprüft: Ein Schritt, der das Ziel verlässt, wird abgelehnt. Ohne Zielkarte startet keine Sitzung, und ein
      Schritt, der einen sichtbaren Browser öffnen würde, wird abgelehnt.</li>
  <li>Eine Beobachtung gibt dem Modell einen Text-Digest mit geprüften Locatoren; <strong>Sie</strong> sehen ein
      <strong>Bildschirmfoto</strong> der Seite in der Unterhaltung. Bilder gehen nie an das Modell.</li>
  <li>Die Sitzung läuft im virtuellen Environment der Umgebung des Repositorys, mit deren Variablen. Sie endet beim
      Stoppen, nach der Leerlaufzeit, mit ihrer Unterhaltung, wenn der Testbau ausgeschaltet wird, und wenn der
      Server stoppt (Reste werden beim nächsten Start aufgeräumt).</li>
</ul>
<h4>Probelauf und Lauf</h4>
<ul>
  <li>Ein <strong>Probelauf</strong> (Dry Run) des Arbeitsbereichs läuft ohne Nachfrage und findet Syntax- und
      Keyword-Fehler. Eine Änderung, die Inline-Python, ein <code>Import Library</code>/<code>Import Variables</code>
      oder einen neuen Library- oder Variables-Import hinzufügt, wird ohne Freigabe nicht probegelaufen; sie braucht einen Lauf.</li>
  <li>Ein <strong>Lauf</strong> braucht Ihre Freigabe (<strong>Änderungen des Assistenten ausführen</strong>), die den
      Diff zeigt, der läuft. Code und die Dateien, die einen Lauf steuern (<code>targets.toml</code>,
      <code>robot.toml</code>, <code>pyproject.toml</code>), kommen aus der gemeinsamen Arbeitskopie, aus dem
      Arbeitsbereich nur die Test-, Resource- und Datendateien. Er läuft immer als Subprozess mit dem
      Gesamtlauf-Schutz, und die Unterhaltung geht mit dem Fehler-Digest weiter, wenn er endet.</li>
</ul>
<h4>Einen fehlgeschlagenen Lauf reparieren</h4>
<p>
  Eine Reparatur beginnt beim Fehler-Digest des Laufs, liest den fehlschlagenden Test, stellt ihn bei Bedarf in einer
  Sitzung nach und ändert, prüft und führt dann im Arbeitsbereich aus wie bei einem neuen Test. Der Assistent sagt
  zuerst, ob er den Fehler für einen Fehler des Tests oder der Anwendung hält; bei der Anwendung ändert er nichts
  und berichtet, was er gefunden hat. Eine Reparatur ist immer ein Diff, den Sie übernehmen. Einen
  Self-Healing-Patch anzuwenden ist nicht umkehrbar und wird einzeln freigegeben.
</p>`,
        tip: 'Ein in einer Sitzung gebauter Test ist gewöhnliches Robot Framework: Geben Sie einen Lauf frei, bevor Sie den Diff übernehmen.'
      },
      {
        id: 'assistant-browser-sessions',
        title: 'Sitzungen im eigenen Browser (Erweiterung)',
        content: `
<p>
  Kann der Server keinen Browser zeigen oder die Anwendung nicht erreichen, läuft eine Sitzung in einem Tab
  <strong>Ihres</strong> Browsers über die <strong>RoboScope-Chrome-Erweiterung</strong>. Der Assistent bietet das an,
  wenn der Server meldet, dass er keinen Browser zeigen kann, oder wenn Sie darum bitten.
</p>
<ol>
  <li>Geben Sie im Chat <strong>Sitzung in Ihrem eigenen Browser starten</strong> frei. Die Sitzung wartet jetzt auf einen Tab.</li>
  <li>Öffnen Sie die Anwendung in einem Tab, öffnen Sie die RoboScope-Erweiterung (angemeldet mit Ihrem API-Token wie
      beim Recorder) und <strong>hängen</strong> Sie den Tab an die wartende Sitzung <strong>an</strong>. Die Erweiterung
      bietet eine Sitzung nur für einen Tab an, dessen Adresse zum Ziel der Sitzung gehört. Der angehängte Tab wird markiert.</li>
  <li>Die Schritte des Assistenten laufen jetzt in diesem Tab. <strong>Lösen</strong> Sie ihn jederzeit; dann ist die
      Sitzung zu Ende, und eine neue braucht eine neue Freigabe.</li>
</ol>
<h4>Was in Ihrem Browser läuft</h4>
<p>
  Eine feste Auswahl von Browser-Library-Keywords: <code>Go To</code>, <code>Click</code>, <code>Fill Text</code>,
  <code>Type Text</code>, <code>Press Keys</code>, <code>Select Options By</code>, <code>Check Checkbox</code>,
  <code>Hover</code>, <code>Get Text</code>, <code>Get Attribute</code>, <code>Wait For Elements State</code>, dazu
  Beobachtung und Bildschirmfoto. Jedes andere Keyword wird mit dieser Liste abgelehnt, und der Assistent wählt ein anderes.
</p>
<h4>Schutz</h4>
<ul>
  <li>Der Server prüft jeden Schritt gegen die Zielkarte und die Adresse des Tabs; die Erweiterung prüft die Adresse
      vor dem Handeln noch einmal. Ein Tab, der das Ziel verlassen hat, bekommt keinen Befehl mehr.</li>
  <li><strong>Geheimnisse werden nie an Ihren Browser gesendet.</strong> Ein Schritt, der einen geheimen Wert braucht,
      wird abgelehnt; tippen Sie das Geheimnis selbst in den Tab.</li>
  <li>Der entstehende Test ist gewöhnliches Robot Framework und läuft später auf dem Server. Das Verhalten in der
      Erweiterung kann in Randfällen von der Browser-Library abweichen; bestätigen Sie den Test daher mit einem Lauf,
      bevor Sie ihn übernehmen.</li>
  <li>Eine wartende oder unbenutzte Sitzung endet nach der Leerlaufzeit. Eine Browser-Sitzung geht nach einem Neustart des
      Servers oder einer Netzwerkunterbrechung weiter: Die Erweiterung verbindet sich eine Minute lang selbst neu; ein Schritt,
      der in diesem Moment lief, wird nicht beendet. Verbindet sie sich nicht neu, endet die Sitzung.</li>
</ul>`
      },
      {
        id: 'assistant-publish',
        title: 'Eine Änderung als Pull Request veröffentlichen',
        content: `
<p>
  Hat der Arbeitsbereich Änderungen, kann der Assistent <strong>Änderungen des Assistenten als Pull Request
  veröffentlichen</strong> vorschlagen. Das ist nicht umkehrbar (es pusht zum Remote) und braucht eine eigene
  Freigabe und die Rolle Editor auf dem Repository.
</p>
<ul>
  <li>Der Branch wird als <code>roboscope/assistant-c&lt;Unterhaltung&gt;-&lt;Basis&gt;</code> gepusht; erneutes
      Veröffentlichen aus derselben Unterhaltung aktualisiert denselben Branch und Pull Request.</li>
  <li>Mit einem Hosting-Token auf GitHub oder GitLab wird ein Pull Request (Merge Request) geöffnet, und die Karte
      verlinkt ihn (<strong>Beim Hoster öffnen</strong>).</li>
  <li>Ohne Token wird ein Token in der Clone-Adresse verwendet; sonst wird nur der Branch gepusht und die Karte verlinkt
      die Vergleichsseite. Bei einem unbekannten Hoster erhalten Sie den Branch-Namen.</li>
  <li>Ein lokaler Ordner oder ein Repository ohne Remote kann nicht veröffentlicht werden.</li>
</ul>
<h4>Das Hosting-Token</h4>
<p>
  Unter <strong>Projekte</strong> setzt der Button <strong>Hosting</strong> eines Git-Repositorys (Rolle Editor) die Art des
  Hosters (bei github.com und gitlab.com aus der Adresse erkannt) und ein Zugriffstoken. Das Token wird verschlüsselt
  gespeichert, nie wieder angezeigt (<em>Ein Token ist gespeichert. Es wird nie angezeigt.</em>), kann entfernt werden,
  wird nur per HTTPS an diesen Hoster gesendet und wie ein Geheimnis maskiert. Der Assistent kann es weder lesen noch setzen.
</p>`
      },
      {
        id: 'assistant-unattended-repair',
        title: 'Unbeaufsichtigte Reparatur',
        content: `
<p>
  Ein nächtlich fehlschlagender Test kann morgens als Pull Request ankommen. Schlägt ein <strong>geplanter</strong> oder
  <strong>per Git-Webhook gestarteter</strong> Lauf eines Repositorys fehl, für das die Reparatur eingeschaltet ist,
  versucht der Assistent, den Test ohne anwesende Person zu reparieren.
</p>
<h4>Einschalten</h4>
<ol>
  <li>Ein Administrator schaltet das Flag <code>assistantUnattendedRepair</code> ein (und Assistent, Testbau und ein
      freigegebener Anbieter müssen verfügbar sein).</li>
  <li>Das Repository braucht eine <strong>Zielkarte</strong>.</li>
  <li>Ein Editor des Repositorys öffnet <strong>Projekte &gt; Hosting</strong> und klickt <strong>Einschalten (als ich)</strong>.
      Reparaturen handeln dann mit den Rechten dieser Person; jeder Editor kann sie ausschalten. Wird die Person
      deaktiviert oder verliert sie die Rolle Editor, werden Reparaturen abgelehnt und die Ablehnung protokolliert;
      der Schalter bleibt an und zeigt, als wer er handelt.</li>
</ol>
<h4>Was sie darf (der Rahmen)</h4>
<p>
  Lesende Aktionen, die Dateiwerkzeuge des Arbeitsbereichs dieses Repositorys, einen Probelauf, eine Headless-Sitzung
  auf dem Server gegen ein kartiertes Ziel und Läufe des Arbeitsbereichs. Diese Menge ist im Code festgelegt.
</p>
<h4>Was sie nie tut</h4>
<ul>
  <li>Sie mergt nie und ändert nie die gemeinsame Arbeitskopie.</li>
  <li>Sie schlägt nichts zur Freigabe vor, installiert kein Paket, ändert keine Umgebung und berührt kein anderes
      Repository; stattdessen berichtet sie.</li>
  <li>Vor jedem Lauf wird die Änderung geprüft: kein hinzugefügter oder geänderter Library-, Resource- oder
      Variables-Import, kein Keyword, das Ausdrücke auswertet oder Code ausführt (etwa <code>Evaluate</code> oder
      <code>Should Be True</code>, oder Keywords der Process- und OperatingSystem-Libraries), kein Inline-Python. Eine
      Änderung, die die Prüfung nicht besteht, beendet die Reparatur ohne Vorschlag.</li>
  <li>Ein Lauf auf einem Reparatur- oder Assistenten-Branch, ein Lauf des Arbeitsbereichs oder ein bereits reparierter
      Lauf startet nie eine weitere Reparatur.</li>
</ul>
<h4>Urteile und Ergebnisse</h4>
<ul>
  <li><strong>Fehler des Tests</strong> &mdash; nur vorgeschlagen, wenn der letzte Lauf des geänderten Tests die
      fehlschlagenden Tests bestanden hat: als <strong>Pull Request</strong>, sonst als <strong>gepushter Branch</strong> mit
      Link, sonst (kein Remote) als Änderung, die im Arbeitsbereich der Unterhaltung <strong>wartet</strong> und die Sie
      übernehmen, indem Sie den Assistenten darum bitten.</li>
  <li><strong>Fehler der Anwendung</strong> &mdash; nichts wird geändert; die Unterhaltung sagt, was gefunden wurde.</li>
  <li><strong>Nicht reparierbar</strong>, <strong>nicht vorgeschlagen</strong> (der geänderte Test bestand nicht) oder
      <strong>beendet</strong> (ein Limit, verlorene Rechte) &mdash; nichts wird vorgeschlagen; die Unterhaltung sagt, warum.</li>
</ul>
<h4>Limits</h4>
<p>
  Tokens je Reparatur (<code>assistant_repair_tokens</code>, 200.000), Reparaturen je Repository und Tag
  (<code>assistant_repairs_per_repo_day</code>, 3, UTC) und Minuten je Reparatur (<code>assistant_repair_minutes</code>,
  30). Auf der Instanz läuft eine Reparatur zur Zeit; weitere warten.
</p>
<h4>Wo das Ergebnis ankommt</h4>
<ul>
  <li>Eine Benachrichtigung <em>Unbeaufsichtigte Reparatur beendet</em> in Ihrem offenen Browser.</li>
  <li>Die Unterhaltung, als Ihre gespeichert und als <strong>Unbeaufsichtigt</strong> markiert: Lesen Sie, was sie tat,
      und führen Sie sie selbst weiter.</li>
  <li>Das Webhook-Ereignis <code>repair.finished</code> mit dem Link, und das Audit-Log (<code>repair_started</code>,
      <code>repair_refused</code>, <code>repair_finished</code>, jeder Werkzeugaufruf).</li>
</ul>
<p>
  <strong>Grenze:</strong> Die Prüfung der Änderung ist statisch. Sie sieht keinen Keyword-Namen, der erst zur Laufzeit
  zusammengesetzt und an ein schon vorhandenes User-Keyword übergeben wird; dann bleiben der Gesamtlauf-Schutz und die
  Person, die den Pull Request prüft.
</p>`
      },
      {
        id: 'assistant-autonomous-building',
        title: 'Autonomes Bauen',
        content: `
<p>
  Einen Test zu bauen kostet viele Freigaben: die Sitzung, jeden Lauf des geänderten Tests. Ist
  <strong>autonomes Bauen</strong> für eine Unterhaltung eingeschaltet, baut der Assistent den Test selbst und
  fragt dich einmal, beim Diff.
</p>
<h4>Was ohne Nachfrage läuft</h4>
<ul>
  <li>Starten und Beenden einer Sitzung gegen ein Ziel der Zielkarte des Repositorys, ihre Schritte und Beobachtungen.</li>
  <li>Dateien des Arbeitsbereichs schreiben, Probeläufe, den Diff zeigen.</li>
  <li>Läufe des Arbeitsbereichs, nach der Änderungsprüfung der unbeaufsichtigten Reparatur: kein neuer Import,
      kein Schlüsselwort, das Ausdrücke auswertet oder Code, Dateien oder Prozesse ausführt, kein zur Laufzeit
      gewähltes Schlüsselwort, kein Inline-Python. Eine Änderung, die die Prüfung nicht besteht, läuft nicht:
      ihr Lauf wartet auf deine Freigabe, und die Karte sagt, warum. In einer Sitzung wird ein Schritt mit
      einem solchen Schlüsselwort abgelehnt.</li>
  <li>Ein Plan, dessen Schritte alle zu dieser Liste gehören.</li>
</ul>
<p>
  Jede andere Prüfung gilt weiter: die Zielkarte, das Maskieren von Geheimnissen, die erlaubten Dateiarten,
  die Budgets, die Schritte pro Antwort, die Sitzungsgrenze und die Rollen. Eine solche Aktion steht in der
  Unterhaltung als <em>Automatisch ausgeführt</em> und im Audit-Log als von dir freigegeben, automatisch.
</p>
<h4>Was immer fragt</h4>
<ul>
  <li>Das Übernehmen des Arbeitsbereichs ins Projekt und das Veröffentlichen als Pull Request.</li>
  <li>Alles Unumkehrbare und jede andere Aktion: Einstellungen, Webhooks, Repositorys, Umgebungen,
      Paketinstallationen, Läufe des Repositorys selbst.</li>
</ul>
<p>
  Das Ergebnis ist also ein fertiger Test, dessen letzter Lauf bestanden hat, im Arbeitsbereich; du liest den
  Diff und gibst ihn einmal frei. RoboScope prüft das selbst: In diesem Modus kann der Assistent das Übernehmen erst
  vorschlagen, wenn ein Lauf genau dieser Änderung bestanden hat, und die Karte warnt, wenn die Tests weniger prüfen
  als vorher.
</p>
<h4>Einen fehlgeschlagenen Lauf reparieren</h4>
<p>
  Ein fehlgeschlagener Lauf hat den Knopf <strong>Automatisch reparieren</strong>. Er öffnet eine Unterhaltung, in der
  der Assistent die Ursache findet, den Test in seinem Arbeitsbereich ändert und ihn ausführt, bis er besteht. Die erste
  Reparatur in einem Projekt fragt auch nach der Zielkarte: den Adressen, die seine Tests öffnen dürfen.
</p>
<h4>Ein- und ausschalten</h4>
<ul>
  <li>Ein Administrator schaltet das Flag <code>assistantAutonomousBuilding</code> ein (Testbau muss auch an
      sein). Die nötige Rolle legt <code>features.assistantAutonomousBuilding.role</code> fest (Standard
      <strong>Editor</strong>).</li>
  <li>Setze an der Eingabe das Häkchen <strong>Auto-Modus</strong>, auf der Startseite oder in einer
      Unterhaltung. Jede neue Unterhaltung beginnt ohne; der Assistent selbst kann es nie einschalten.</li>
  <li>Solange es an ist, steht über der Eingabe ein Hinweis mit <strong>Ausschalten</strong>: ab der nächsten
      Aktion wird wieder gefragt. <strong>Stopp</strong> beendet die Antwort wie immer.</li>
</ul>
<p>
  <strong>Grenze:</strong> Die Änderungsprüfung ist statisch (siehe <em>Unbeaufsichtigte Reparatur</em>); der
  Wächter über den ganzen Lauf und dein Lesen des Diffs vor dem Übernehmen bleiben als Schutz.
</p>`
      },
      {
        id: 'assistant-recording-desktop',
        title: 'Im Chat aufnehmen und Windows-Programme bedienen',
        content: `
<h4>Einen Test im Chat aufnehmen</h4>
<ol>
  <li>Schreib zum Beispiel: <em>Nimm einen Test für die Anmeldung im Projekt Shop auf.</em> Für ein Windows-Programm nenne
      das Programm.</li>
  <li>Klick auf der Karte auf <strong>Aufnahme starten</strong> und mach vor, was der Test tun soll. Die Schritte
      erscheinen auf der Karte; überflüssige entfernst du mit ×.</li>
  <li>Klick auf <strong>Stoppen und speichern</strong>. Die Aufnahme liegt im Arbeitsbereich der Unterhaltung, noch nicht
      im Projekt. Der Assistent führt sie aus und bessert nach, bis sie besteht.</li>
</ol>
<p>Der Assistent kann eine Aufnahme nur anbieten, nie selbst starten.</p>
<h4>Windows-Programme bedienen lassen</h4>
<p>
  Der Assistent kann ein Windows-Programm auf dem Computer bedienen, auf dem RoboScope läuft, mit dessen Maus und
  Tastatur. Voraussetzungen:
</p>
<ul>
  <li>Ein Administrator schaltet das Flag <code>assistantDesktop</code> ein (der Testbau muss auch an sein).</li>
  <li>Die Zielkarte nennt das Programm unter <strong>Windows-Programme</strong>. Shells und Interpreter sind nicht erlaubt.</li>
  <li>Die Umgebung des Projekts enthält <code>robotframework-platynui</code>. Fehlt es, schlägt der Assistent die Installation vor.</li>
  <li>Du gibst jede Sitzung in einem Browser an diesem Computer frei, auch im Auto-Modus.</li>
</ul>
<p>
  Solange die Sitzung läuft, steht das über der Eingabe, mit einem Knopf zum <strong>Beenden</strong>. Der Assistent
  erreicht nur die genannten Programme und liest nie, was in einem Passwortfeld steht. Bei gesperrtem Bildschirm nimmt
  Windows keine Klicks und Tasten an.
</p>
<h4>Alles auf einmal annehmen</h4>
<ul>
  <li><strong>Alle annehmen</strong> erscheint, sobald mehr als eine Aktion wartet, und gibt alle gezeigten frei. Der Knopf
      nennt, wie viele davon nicht rückgängig zu machen sind.</li>
  <li><strong>Bestandene Änderungen immer direkt übernehmen</strong> ist ein Häkchen im Auto-Modus. Eine Änderung kommt dann
      ohne Klick ins Projekt, wenn ihr letzter Lauf bestanden ist und ihre Tests nicht weniger prüfen als vorher. Sonst fragt
      der Assistent wie bisher. Veröffentlichen und alles andere fragt immer.</li>
</ul>`
      },
      {
        id: 'assistant-webhooks',
        title: 'Webhook-Aktionen im Chat',
        content: `
<p>
  Ein Webhook sendet Laufdaten aus der Instanz hinaus. Deshalb ist das Anlegen, Ändern, Löschen und Testen von
  Webhooks über den Chat aus, bis ein Administrator <code>assistantWebhooks</code> einschaltet. Die nötige Rolle legt
  <code>features.assistantWebhooks.role</code> fest (Standard <strong>Admin</strong>).
</p>
<ul>
  <li>Ist es aus oder liegt Ihre Rolle unter der Untergrenze, sagt der Assistent das und verlinkt
      <strong>Einstellungen &gt; Webhooks</strong>, wo Sie es selbst tun. Eine Ablehnung unter der Untergrenze wird protokolliert.</li>
  <li>Ist es an, ist jede Webhook-Aktion nicht umkehrbar und braucht ihre eigene Freigabe.</li>
  <li>Das Signatur-Geheimnis wird nie über den Chat gesetzt; die Karte warnt, dass der Webhook unsigniert sendet, bis
      Sie in der Webhook-Ansicht eines setzen.</li>
</ul>`
      },
      {
        id: 'assistant-admin',
        title: 'Administration: Flags, Limits und Anbieter',
        content: `
<p>
  Jeder Teil des Assistenten liegt hinter einem Feature-Flag, das nach Installation oder Update <strong>aus</strong> ist.
  Setzen Sie sie unter <strong>Einstellungen &gt; KI &amp; Assistent</strong>, wo auf jeden Schalter seine Mindestrolle und seine Grenzen folgen, oder sperren Sie sie
  mit einer Umgebungsvariablen (siehe <em>Feature Governance</em>).
</p>
<table>
  <thead><tr><th>Flag</th><th>Umgebungsvariable</th><th>Rollen-Untergrenze (Standard)</th><th>Schaltet ein</th></tr></thead>
  <tbody>
    <tr><td><code>assistant</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT</code></td><td><code>features.assistant.role</code> (viewer)</td><td>Eingabe, Unterhaltungen und die Aktionen der Anwendung</td></tr>
    <tr><td><code>assistantWebhooks</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_WEBHOOKS</code></td><td><code>features.assistantWebhooks.role</code> (admin)</td><td>Webhook-Aktionen im Chat</td></tr>
    <tr><td><code>assistantTestBuilding</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING</code></td><td><code>features.assistantTestBuilding.role</code> (editor)</td><td>Sitzungen auf dem Server und im Browser, Probeläufe und Läufe des Arbeitsbereichs</td></tr>
    <tr><td><code>assistantUnattendedRepair</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_UNATTENDED_REPAIR</code></td><td>keine; der Schalter je Repository braucht einen Editor</td><td>Unbeaufsichtigte Reparatur</td></tr>
    <tr><td><code>assistantAutonomousBuilding</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_AUTONOMOUS_BUILDING</code></td><td><code>features.assistantAutonomousBuilding.role</code> (editor)</td><td>Autonomes Bauen in einer Unterhaltung: Sitzungen und Läufe des Arbeitsbereichs ohne einzelne Freigabe</td></tr>
    <tr><td><code>assistantDesktop</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_DESKTOP</code></td><td>keine; jede Sitzung braucht eine Freigabe an diesem Computer</td><td>Sitzungen auf dem Desktop: der Assistent bedient ein Windows-Programm der Zielkarte</td></tr>
  </tbody>
</table>
<p>
  Eine Rollen-Untergrenze, die keine gültige Rolle ist, schließt die Funktion. Jede Aktion prüft zusätzlich ihre eigene
  Rolle (etwa Editor auf dem Repository, um einen Diff zu übernehmen).
</p>
<h4>Budgets und Limits (Kategorie <code>ai</code>)</h4>
<table>
  <thead><tr><th>Einstellung</th><th>Standard</th><th>Bedeutung</th></tr></thead>
  <tbody>
    <tr><td><code>assistant_tokens_per_conversation</code></td><td>200000</td><td>Token-Budget einer Unterhaltung (0 = kein Limit)</td></tr>
    <tr><td><code>assistant_tokens_per_user_day</code></td><td>1000000</td><td>Tokens je Benutzer und Tag, UTC (0 = kein Limit)</td></tr>
    <tr><td><code>assistant_steps_per_answer</code></td><td>40</td><td>Modellaufrufe je Antwort, bevor der Assistent stoppt</td></tr>
    <tr><td><code>assistant_sessions_max</code></td><td>3</td><td>Gleichzeitige Sitzungen auf der ganzen Instanz</td></tr>
    <tr><td><code>assistant_session_idle_minutes</code></td><td>15</td><td>Minuten, nach denen eine unbenutzte Sitzung endet</td></tr>
    <tr><td><code>assistant_repair_tokens</code></td><td>200000</td><td>Token-Budget einer unbeaufsichtigten Reparatur</td></tr>
    <tr><td><code>assistant_repairs_per_repo_day</code></td><td>3</td><td>Unbeaufsichtigte Reparaturen je Repository und Tag, UTC</td></tr>
    <tr><td><code>assistant_repair_minutes</code></td><td>30</td><td>Minuten, nach denen eine Reparatur endet</td></tr>
  </tbody>
</table>
<h4>Anbieter</h4>
<ul>
  <li>Der Modellanbieter ist ein Ziel außerhalb der Instanz. Unter <strong>Einstellungen &gt; KI &amp; Assistent</strong>
      gibt ein Administrator jeden Anbieter einzeln frei (<em>Der Assistent darf Gespräche an diesen Anbieter senden</em>).
      Ohne freigegebenen Anbieter ist der Assistent aus.</li>
  <li>Nur ein Modell, das Werkzeuge aufrufen kann, kann den Assistenten antreiben; markieren Sie es
      (<em>Modell kann Werkzeuge aufrufen</em>). Ein lokales Modell hinter Ollama oder einem OpenAI-kompatiblen Endpunkt
      hält die Unterhaltung in Ihrem Netz.</li>
  <li>Ausgehende Aufrufe beachten <code>INSECURE_TLS</code>. Derselbe Reiter zeigt den Token-Verbrauch je Benutzer.</li>
</ul>
<h4>Ein Prozess</h4>
<p>
  RoboScope läuft als genau <strong>ein Server-Prozess</strong>: uvicorn ohne <code>--workers</code> (oder mit
  <code>--workers 1</code>) starten, eine Instanz je Datenbank. Hintergrundarbeit, Benachrichtigungen und
  Browser-Sitzungen leben in diesem Prozess. Eine hängende Unterhaltung gibt sich nach drei Minuten selbst frei.
</p>`
      }
    ]
  },
  {
    id: 'repositories',
    title: 'Repositories',
    icon: '\u{1F4C1}',
    subsections: [
      {
        id: 'repositories-overview',
        title: '\u00DCbersicht',
        content: `
<p>
  Unter <strong>Repositories</strong> verwalten Sie die Git-Quellen Ihrer
  Robot-Framework-Tests. RoboScope klont Repositories lokal und h\u00E4lt sie
  synchron, damit Tests stets gegen den aktuellen Stand ausgef\u00FChrt werden.
</p>
<p>
  Die Repository-Seite zeigt eine Liste aller hinzugef\u00FCgten Repositories mit
  Name, URL, Branch, Sync-Status und Aktionen.
</p>`
      },
      {
        id: 'repositories-add-git',
        title: 'Git-Repository hinzuf\u00FCgen',
        content: `
<p>
  Klicken Sie auf <strong>Repository hinzuf\u00FCgen</strong>, um ein neues
  Git-Repository einzubinden. Folgende Angaben sind erforderlich:
</p>
<ol>
  <li><strong>Repository-URL</strong> \u2014 Die HTTPS- oder SSH-URL des Git-Repositories (z.\u202FB. <code>https://github.com/org/tests.git</code>)</li>
  <li><strong>Branch</strong> \u2014 Der zu klonende Branch (Standard: <code>main</code>)</li>
  <li><strong>Name</strong> (optional) \u2014 Ein benutzerdefinierter Anzeigename</li>
</ol>
<p>
  Nach dem Klick auf <strong>Speichern</strong> wird das Repository im Hintergrund
  geklont. Der Fortschritt ist \u00FCber den Sync-Status erkennbar.
</p>
<p>
  Der Name wird zum Ordner des Klons und muss daher ein einfacher Ordnername sein: kein <code>/</code> oder
  <code>..</code>, keines von <code>* ? " &lt; &gt; |</code>. Ein Name, dessen Ordner schon ein anderes Repository nutzt
  (auch nur in Gro\u00DF- und Kleinschreibung verschieden), wird abgelehnt.
</p>
<p>
  <strong>Berechtigung:</strong> Zum Hinzuf\u00FCgen ist mindestens die Rolle
  <em>Editor</em> erforderlich.
</p>`,
        tip: 'F\u00FCr private Repositories \u00FCber SSH stellen Sie sicher, dass der SSH-Schl\u00FCssel auf dem Server hinterlegt ist.'
      },
      {
        id: 'repositories-sync',
        title: 'Synchronisation, Speichern & Branches',
        content: `
<p>
  Repositories k\u00F6nnen jederzeit manuell synchronisiert werden, um den
  neuesten Stand vom Remote zu holen:
</p>
<ul>
  <li><strong>Manueller Sync</strong> \u2014 Klicken Sie auf das Sync-Symbol neben dem Repository. Ein <code>git pull</code> wird ausgef\u00FChrt.</li>
  <li><strong>Auto-Sync</strong> \u2014 Wenn aktiviert, wird das Repository vor jeder Testausf\u00FChrung automatisch synchronisiert.</li>
</ul>
<p>
  Der Sync-Status zeigt den Zeitpunkt der letzten erfolgreichen Synchronisation
  an. Bei Fehlern (z.\u202FB. Merge-Konflikte) wird eine Warnung angezeigt.
</p>
<h4>Branch-Wechsel</h4>
<p>
  Jede Git-Projektkarte zeigt ein <strong>Branch-Dropdown</strong>, mit dem Sie zwischen
  verf\u00FCgbaren Branches wechseln k\u00F6nnen. W\u00E4hlen Sie einen anderen Branch aus, um ihn
  auszuchecken. Dies ist n\u00FCtzlich zum Testen von Feature-Branches oder zum Vergleichen
  von Ergebnissen zwischen Branches.
</p>
<h4>Auto-Sync-Umschalter</h4>
<p>
  Die <strong>Auto-Sync</strong>-Checkbox auf jeder Projektkarte steuert, ob das
  Repository vor Testausf\u00FChrungen automatisch synchronisiert wird. Aktivieren Sie
  sie f\u00FCr CI/CD-Workflows, bei denen immer der neueste Code getestet werden soll.
</p>
<h4>Speichern: Änderungen ins Remote zurückschreiben</h4>
<p>
  Wenn Sie Dateien im Explorer bearbeiten, werden sie auf dem Server in den
  Working Tree geschrieben &mdash; noch nicht committet, noch nicht gepusht.
  Sobald es ungespeicherte Änderungen gibt, zeigt das Explorer-Dateipanel
  einen farbigen <strong>{n} Änderungen speichern</strong>-Button.
</p>
<ol>
  <li>Auf <strong>Änderungen speichern</strong> klicken.</li>
  <li>Dateien auswählen, die Sie veröffentlichen möchten (Default: alle). Mit
      <strong>Änderungen anzeigen</strong> neben einer Datei sehen Sie deren Diff
      gegenüber dem letzten Commit (hinzugefügte Zeilen grün, entfernte rot). Neue
      Dateien erscheinen komplett hinzugefügt, gelöschte komplett entfernt;
      Binärdateien zeigen keinen Text-Diff, sehr große Diffs werden bei
      200&nbsp;KB abgeschnitten. Die Vorschau ändert die Auswahl nicht.</li>
  <li>Eine Commit-Nachricht eintippen, die Ihre Änderung beschreibt.</li>
  <li><strong>Speichern</strong> klicken. RoboScope committet mit Ihrer
      Account-Identität (Benutzername + E-Mail werden Git-Author und
      Committer) und pusht den Commit auf die konfigurierte Remote-Branch.</li>
</ol>
<p>
  Hat in der Zwischenzeit jemand anderes gepusht und ist das Remote
  vorgerückt, wechselt das Modal in einen Recovery-Zustand und bietet einen
  <strong>Neueste ziehen und erneut versuchen</strong>-Button. Ihr lokaler
  Commit bleibt erhalten &mdash; auf diesem Weg können Sie Arbeit nicht
  verlieren; im schlimmsten Fall müssen Sie den Konflikt außerhalb von
  RoboScope auflösen und mit einem Git-Client pushen.
</p>
<p>
  <strong>Wichtiger Hinweis:</strong> Auto-Sync zieht jetzt im Hintergrund
  alle <code>sync_interval_minutes</code> (Standard 15 min) per <code>git pull</code>.
  Der Scheduler tickt alle 5 min, sehr kurze Intervalle werden also auf
  5 min aufgerundet. Repos mit laufender Synchronisation werden für
  diesen Tick übersprungen. Speichern Sie immer Ihre Änderungen via
  <strong>Änderungen speichern</strong> bevor Sie auf <strong>Sync</strong>
  klicken &mdash; sonst kann der Pull lokale Edits überschreiben oder mit
  einem Merge-Fehler abbrechen.
</p>
<h4>Pre-Run-Sync (Pull vor jedem Lauf)</h4>
<p>
  Aktivieren Sie <strong>Pre-Run-Sync</strong> auf einem Repository,
  wenn jeder Testlauf den allerneuesten Commit verwenden muss. RoboScope
  führt synchron einen <code>git pull</code> direkt vor dem Start des
  Runners aus, mit 60&nbsp;s Timeout. Pre-Run-Sync ist standardmäßig
  deaktiviert und kostet ein paar Sekunden pro Lauf; er ist unabhängig
  von Auto-Sync &mdash; Sie können beide, einen oder keinen aktivieren.
</p>
<p>
  Schlägt der Pull fehl (Netzwerkfehler, Konflikt, Timeout), startet der
  Lauf trotzdem mit dem Stand auf der Platte. Der Fehler wird geloggt,
  und der nächste Auto-Sync-Tick versucht es erneut.
</p>`
      },
      {
        id: 'library-check',
        title: 'Library-Check (Paket-Manager)',
        content: `
<p>
  Der <strong>Library-Check</strong> scannt die <code>.robot</code>- und
  <code>.resource</code>-Dateien eines Repositories nach <code>Library</code>-Imports
  und pr\u00FCft, ob die entsprechenden Python-Pakete in einer ausgew\u00E4hlten
  Umgebung installiert sind.
</p>
<h4>Verwendung</h4>
<ol>
  <li>Klicken Sie auf der <strong>Repositories</strong>-Seite auf den <strong>Library-Check</strong>-Button einer Repository-Karte.</li>
  <li>W\u00E4hlen Sie eine <strong>Umgebung</strong> aus dem Dropdown (vorbelegt mit der Standard-Umgebung des Repositories).</li>
  <li>Klicken Sie auf <strong>Scannen</strong>.</li>
</ol>
<h4>Ergebnisse</h4>
<p>Die Scan-Ergebnisse zeigen eine Tabelle mit jeder Library und ihrem Status:</p>
<ul>
  <li><strong>Installiert</strong> (gr\u00FCn) \u2014 Das PyPI-Paket ist in der Umgebung installiert, mit Versionsanzeige.</li>
  <li><strong>Fehlt</strong> (rot) \u2014 Die Library wird in Testdateien verwendet, ist aber nicht installiert. Ein <strong>Installieren</strong>-Button erm\u00F6glicht die Ein-Klick-Installation.</li>
  <li><strong>Built-in</strong> (grau) \u2014 Die Library geh\u00F6rt zur Robot Framework Standardbibliothek (z.B. Collections, String, BuiltIn).</li>
</ul>
<h4>Fehlende Libraries installieren</h4>
<p>
  Klicken Sie auf <strong>Installieren</strong> neben einer fehlenden Library oder nutzen Sie
  <strong>Alle fehlenden installieren</strong> f\u00FCr die Batch-Installation.
</p>
<h4>Standard-Umgebung</h4>
<p>
  Jedem Repository kann eine <strong>Standard-Umgebung</strong> zugewiesen werden.
  Diese wird beim \u00D6ffnen des Library-Check-Dialogs automatisch vorausgew\u00E4hlt.
</p>`,
        tip: 'F\u00FChren Sie nach dem Klonen eines neuen Repositories einen Library-Check durch, um alle ben\u00F6tigten Abh\u00E4ngigkeiten zu identifizieren.'
      },
      {
        id: 'repositories-environment',
        title: 'Projekt-Umgebung',
        content: `
<p>
  Jedem Projekt kann eine <strong>Standard-Umgebung</strong> zugeordnet werden.
  Diese wird automatisch bei Testausf\u00FChrungen und im Library-Check-Dialog
  vorausgew\u00E4hlt.
</p>
<h4>Umgebung ausw\u00E4hlen</h4>
<p>
  Auf der <strong>Projekte</strong>-Seite zeigt jede Projektkarte ein Dropdown zur
  Umgebungsauswahl. W\u00E4hlen Sie eine Umgebung aus der Liste \u2014 die \u00C4nderung
  wird sofort gespeichert.
</p>
<p>
  Wenn eine systemweite Standard-Umgebung konfiguriert ist, wird diese beim
  Hinzuf\u00FCgen neuer Projekte automatisch vorausgew\u00E4hlt.
</p>`,
        tip: 'Weisen Sie jedem Projekt die korrekte Umgebung zu, um Fehler durch fehlende Bibliotheken zu vermeiden.'
      },
      {
        id: 'repositories-bulk',
        title: 'Bulk-Auswahl & L\u00F6schen',
        content: `
<p>
  F\u00FCr die Verwaltung mehrerer Repositories gleichzeitig steht eine
  Bulk-Auswahl zur Verf\u00FCgung:
</p>
<ol>
  <li>Aktivieren Sie die Checkboxen neben den gew\u00FCnschten Repositories</li>
  <li>Nutzen Sie die Sammel-Aktionen in der Toolbar (z.\u202FB. <strong>Alle synchronisieren</strong> oder <strong>Ausgew\u00E4hlte l\u00F6schen</strong>)</li>
</ol>
<p>
  Beim L\u00F6schen werden der Datenbankeintrag und bei Git-Repositories der lokale Klon
  entfernt (ein lokaler Ordner bleibt auf der Platte). L\u00E4ufe, Reports samt Report-Dateien,
  Zeitpl\u00E4ne, Aufnahmen und Statistiken des Repositories werden mitgel\u00F6scht. Solange ein
  Lauf wartet oder l\u00E4uft, ist L\u00F6schen nicht m\u00F6glich: Brechen Sie ihn zuerst ab.
  <strong>Dieser Vorgang kann nicht r\u00FCckg\u00E4ngig gemacht werden.</strong>
</p>`,
        tip: 'Gel\u00F6schte Repositories k\u00F6nnen jederzeit erneut hinzugef\u00FCgt werden \u2014 sie werden dann frisch geklont.'
      },
      {
        id: 'target-map',
        title: 'Zielkarte',
        content: `
<p>
  Die <strong>Zielkarte</strong> h\u00E4lt fest, welche Anwendungen (Ziele) Sitzungen und gesch\u00FCtzte L\u00E4ufe ber\u00FChren d\u00FCrfen.
  Sie ist die Datei <code>targets.toml</code> im Wurzelverzeichnis des Repositorys, dieselbe Datei, die die Harness-CLI
  und externe Coding-Agenten lesen. Klicken Sie bei einem Repository auf <strong>Zielkarte</strong>, um sie in einem
  Formular zu bearbeiten; Kenntnisse des Dateiformats sind nicht n\u00F6tig.
</p>
<h4>Felder je Ziel</h4>
<ul>
  <li><strong>Name</strong> &mdash; Buchstaben, Ziffern, <code>_</code> und <code>-</code>.</li>
  <li><strong>Technologie</strong> (<code>web</code>, <code>database</code>, <code>api</code>, &hellip;),
      <strong>Library</strong> und <strong>Zugangsweg</strong>.</li>
  <li><strong>Erlaubte Adressen</strong>, eine je Zeile: <code>host</code>, <code>host:port</code> oder eine URL;
      <code>*</code> steht f\u00FCr einen Teil eines Hostnamens (<code>*.shop.test</code>); <code>file:PFAD</code> nennt eine
      SQLite-Datei im Repository.</li>
  <li><strong>Namen von Geheimnissen</strong> &mdash; nur die <em>Namen</em> von Umgebungsvariablen, nie ihre Werte. Die
      Werte setzen Sie als geheime Variablen der Umgebung, in der die Tests laufen.</li>
  <li><strong>Schreibende Anweisungen erlauben</strong> &mdash; f\u00FCr ein Datenbankziel, etwa zum Aufr\u00E4umen.</li>
</ul>
<p>
  <strong>Speichern</strong> (Rolle Editor auf dem Repository; andere k\u00F6nnen das Formular lesen) pr\u00FCft die ganze Karte mit
  dem Lader der Harness und schreibt sie als nicht committete \u00C4nderung in die Arbeitskopie, wie eine Bearbeitung im
  Explorer. Eine ung\u00FCltige Karte wird mit dem Grund abgelehnt (zum Beispiel
  <em>shop.addresses: 'http://' is not an address</em>), und nichts wird geschrieben. Kommentare einer von Hand
  geschriebenen Datei bleiben nicht erhalten; das Formular warnt vor dem Speichern, und wer targets.toml im Explorer bearbeitet, beh\u00E4lt sie. Schl\u00E4gt der Assistent vor, die Karte zu ersetzen, wird das einzeln freigegeben.
</p>
<h4>Was eine Karte mit L\u00E4ufen macht</h4>
<ul>
  <li>Solange ein Repository eine Zielkarte hat, sind seine L\u00E4ufe <strong>gesch\u00FCtzt</strong>: Bevor ein Library-Keyword
      l\u00E4uft, wird die Adresse, die es ber\u00FChrt, gegen die Karte gepr\u00FCft; ein Keyword, das eine nicht aufgef\u00FChrte Adresse
      erreicht, beendet den Lauf und nennt Keyword und Adresse. Ohne Karte sind L\u00E4ufe nicht gesch\u00FCtzt.</li>
  <li>Der <strong>Docker</strong>-Runner lehnt einen Lauf ab, dessen Verzeichnis eine Zielkarte enth\u00E4lt (der Container
      kann den Schutz nicht laden); nutzen Sie den Subprozess-Runner.</li>
  <li>Sitzungen des Assistenten brauchen eine Zielkarte und bleiben in ihr; ebenso die unbeaufsichtigte Reparatur.</li>
</ul>`,
        tip: 'Das erste Ziel schaltet den Laufschutz f\u00FCr das Repository ein: F\u00FChren Sie jede Adresse auf, die Ihre bestehenden Tests erreichen, sonst enden deren L\u00E4ufe abgelehnt.'
      }
    ]
  },
  {
    id: 'explorer',
    title: 'Explorer',
    icon: '\u{1F50D}',
    subsections: [
      {
        id: 'explorer-overview',
        title: 'Dateibaum-Navigation',
        content: `
<p>
  Der <strong>Explorer</strong> bietet einen Dateimanager f\u00FCr Ihre
  Repository-Inhalte. Links wird der Dateibaum als aufklappbare
  Verzeichnisstruktur dargestellt, rechts der Inhalt der ausgew\u00E4hlten Datei.
</p>
<p>
  Der <code>.git</code>-Ordner von Git wird nie aufgelistet und kann \u00FCber den Explorer weder gelesen noch geschrieben werden.
</p>
<ul>
  <li>W\u00E4hlen Sie zun\u00E4chst ein Repository aus der Dropdown-Liste oben</li>
  <li>Klicken Sie auf Ordner, um sie auf- oder zuzuklappen</li>
  <li>Klicken Sie auf eine Datei, um sie im Editor-Bereich zu \u00F6ffnen</li>
  <li>Im Kopfbereich des Dateibaums wird die <strong>Gesamtanzahl der Testf\u00E4lle</strong> \u00FCber alle <code>.robot</code>-Dateien angezeigt. Verzeichnisse zeigen zudem ein Badge mit ihrer individuellen Testanzahl.</li>
</ul>
<p>
  <code>.robot</code>-Dateien werden durch ein spezielles Symbol hervorgehoben
  und bieten zus\u00E4tzliche Funktionen wie das direkte Ausf\u00FChren einzelner Tests.
</p>
<h4>Localhost-Funktionen</h4>
<p>
  Wenn Sie RoboScope \u00FCber <code>localhost</code> aufrufen, stehen zus\u00E4tzliche Funktionen zur Verf\u00FCgung:
</p>
<ul>
  <li><strong>Projektordner \u00F6ffnen</strong> &mdash; Ein Ordner-Button im Kopfbereich des Dateibaums \u00F6ffnet das Projektverzeichnis im System-Dateibrowser (Finder, Windows Explorer oder Nautilus).</li>
  <li><strong>Im Dateibrowser \u00F6ffnen</strong> &mdash; Jedes Verzeichnis im Baum hat einen Ordner-Button, um es direkt im Dateibrowser zu \u00F6ffnen.</li>
  <li><strong>Absoluter Pfad</strong> &mdash; Bei ausgew\u00E4hlten Dateien wird der vollst\u00E4ndige Dateisystempfad unterhalb der Breadcrumb-Navigation angezeigt.</li>
</ul>`
      },
      {
        id: 'explorer-file-operations',
        title: 'Dateien erstellen, umbenennen & l\u00F6schen',
        content: `
<p>
  \u00DCber das Kontextmen\u00FC (Rechtsklick) oder die Toolbar-Buttons k\u00F6nnen Sie
  Dateien und Ordner verwalten:
</p>
<table>
  <thead>
    <tr><th>Aktion</th><th>Beschreibung</th><th>Rolle</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Neue Datei</strong></td>
      <td>Erstellt eine neue Datei im aktuellen Verzeichnis</td>
      <td>Editor+</td>
    </tr>
    <tr>
      <td><strong>Neuer Ordner</strong></td>
      <td>Erstellt ein neues Unterverzeichnis</td>
      <td>Editor+</td>
    </tr>
    <tr>
      <td><strong>Umbenennen</strong></td>
      <td>Benennt die ausgew\u00E4hlte Datei oder den Ordner um</td>
      <td>Editor+</td>
    </tr>
    <tr>
      <td><strong>L\u00F6schen</strong></td>
      <td>Entfernt die Datei oder den Ordner (mit Best\u00E4tigung)</td>
      <td>Editor+</td>
    </tr>
  </tbody>
</table>
<p>
  \u00C4nderungen werden direkt im lokalen Repository-Verzeichnis auf dem Server
  gespeichert. Beachten Sie, dass diese \u00C4nderungen <em>nicht</em> automatisch
  in das Remote-Repository zur\u00FCckgeschrieben werden.
</p>`
      },
      {
        id: 'explorer-editor',
        title: 'CodeMirror-Editor',
        content: `
<p>
  Beim \u00D6ffnen einer Datei wird rechts ein vollwertiger Code-Editor
  (basierend auf <em>CodeMirror</em>) angezeigt. Er bietet:
</p>
<ul>
  <li><strong>Syntax-Highlighting</strong> f\u00FCr Robot Framework, Python, YAML, JSON und weitere Formate</li>
  <li><strong>Zeilennummern</strong> f\u00FCr einfache Orientierung</li>
  <li><strong>Automatische Einr\u00FCckung</strong> passend zum Dateityp</li>
  <li><strong>Suchen & Ersetzen</strong> mit Tastenkombination <code>Ctrl+F</code> / <code>Cmd+F</code></li>
</ul>
<p>
  \u00C4nderungen werden \u00FCber den <strong>Speichern</strong>-Button oder mit
  <code>Ctrl+S</code> / <code>Cmd+S</code> persistiert.
</p>`,
        tip: 'Der Editor erkennt .robot-Dateien und hebt Keywords, Variablen und Testf\u00E4lle farblich hervor.'
      },
      {
        id: 'flow-editor',
        title: 'Visueller Flow-Editor',
        content: `
<p>
  F\u00FCr <code>.robot</code>-Dateien bietet der Editor einen dritten Tab namens <strong>Flow</strong>
  (neben \u201EVisual Editor\u201C und \u201ECode\u201C). Dieser Tab stellt Ihre Testf\u00E4lle als
  interaktiven <strong>knotenbasierten Graphen</strong> mit Vue Flow dar.
</p>
<h4>Knotentypen</h4>
<ul>
  <li><strong>Start-/End-Knoten</strong> &mdash; Runde Knoten, die Anfang und Ende jedes Flows markieren. Der Start-Knoten zeigt den Testfall- bzw. Keyword-Namen; per Klick \u00F6ffnet sich ein Section-Settings-Panel mit <strong>+ [&hellip;]</strong>-Buttons f\u00FCr jede noch nicht angef\u00FCgte Einstellung.</li>
  <li><strong>Keyword-Knoten</strong> (blau) &mdash; Repr\u00E4sentieren Keyword-Aufrufe. Klicken Sie auf einen Knoten, um seine Argumente im Detail-Panel rechts zu sehen.</li>
  <li><strong>Kontrollstruktur-Knoten</strong> (gestrichelter Rand) &mdash; Repr\u00E4sentieren Kontrollstrukturen wie <code>IF</code>, <code>FOR</code>, <code>WHILE</code> und <code>TRY/EXCEPT</code>. Farbcodiert nach Typ (Amber f\u00FCr IF, Violett f\u00FCr FOR/WHILE, Teal f\u00FCr TRY, Rot f\u00FCr EXCEPT). Edge-Labels zeigen Verzweigungsbedingungen (true/false).</li>
  <li><strong>RETURN-Knoten</strong> (gr\u00FCn, &uarr;-Glyph) &mdash; Markiert den R\u00FCckgabepunkt einer Keyword-Definition. Jeder R\u00FCckgabewert wird als Value-Chip dargestellt; per Klick lassen sich im <strong>R\u00FCckgabewerte</strong>-Panel Zellen hinzuf\u00FCgen / entfernen.</li>
  <li><strong>Seitennotizen</strong> (gestrichelter Rand, kursive Vorschau) &mdash; Testfall- bzw. Keyword-Einstellungen, links neben dem Start-Knoten gerendert. Siehe n\u00E4chster Abschnitt.</li>
</ul>
<h4>Keyword-Palette</h4>
<p>
  Eine einklappbare Seitenleiste links auf der Flow-Canvas bietet eine <strong>Keyword-Palette</strong>
  mit f\u00FCnf Kategorien: BuiltIn, Collections, String, Browser und Control. M\u00F6glichkeiten:
</p>
<ul>
  <li><strong>Suche</strong> &mdash; Keywords \u00FCber das Suchfeld nach Namen filtern.</li>
  <li><strong>Klick zum Ausw\u00E4hlen</strong> &mdash; Klicken Sie auf ein Keyword, um es auszuw\u00E4hlen (oben in der Palette erscheint eine \u201EHinzuf\u00FCgen\u201C-Leiste), dann klicken Sie auf <strong>+</strong>, um es nach dem aktuell ausgew\u00E4hlten Knoten einzuf\u00FCgen.</li>
  <li><strong>Inline-Dokumentation</strong> &mdash; Die \u201EHinzuf\u00FCgen\u201C-Leiste zeigt die Dokumentation des ausgew\u00E4hlten Keywords und dessen Herkunft &mdash; einen Bibliotheksnamen oder den Dateipfad bei einem Keyword aus Ihrem eigenen Repository. Selbst definierte Keywords zeigen hier ihren <code>[Documentation]</code>-Text.</li>
  <li><strong>Drag &amp; Drop</strong> &mdash; Ziehen Sie ein Keyword aus der Palette auf die Canvas, um es pr\u00E4zise zu platzieren.</li>
</ul>
<h4>Kontrollstrukturen (IF/ELSE, TRY/EXCEPT, Schleifen)</h4>
<p>
  Die Kategorie <strong>Control</strong> der Palette erm\u00F6glicht es, Robot-
  Framework-Kontrollfluss aufzubauen, ohne Code zu schreiben. F\u00FCgen Sie ein
  Element auf dieselbe Weise wie ein Keyword hinzu (ausw\u00E4hlen &rarr;
  <strong>+</strong> oder per Drag &amp; Drop auf die Canvas):
</p>
<ul>
  <li><strong>IF / ELSE</strong>, <strong>FOR-Schleife</strong>,
      <strong>WHILE-Schleife</strong> und <strong>TRY / EXCEPT</strong> f\u00FCgen
      jeweils in einem Schritt einen vollst\u00E4ndigen, g\u00FCltigen Block mit
      passendem <code>END</code> ein. Ein <code>TRY</code> wird als
      <code>TRY &rarr; EXCEPT &rarr; END</code> ger\u00FCstet, sodass es sofort
      lauff\u00E4hig ist (ein nacktes <code>TRY&hellip;END</code> ist in Robot
      Framework ein Syntaxfehler).</li>
  <li>Um einen Block zu erweitern, w\u00E4hlen Sie den Knoten aus, von dem aus Sie
      verzweigen m\u00F6chten, und f\u00FCgen <strong>ELSE IF</strong>,
      <strong>ELSE</strong>, <strong>EXCEPT</strong> oder
      <strong>FINALLY</strong> hinzu &mdash; die neue Klausel wird an Ort und
      Stelle, innerhalb des Blocks, eingef\u00FCgt.</li>
  <li><strong>VAR</strong>, <strong>RETURN</strong>, <strong>BREAK</strong> und
      <strong>CONTINUE</strong> sind ebenfalls verf\u00FCgbar.</li>
</ul>
<p>
  W\u00E4hlen Sie einen <code>EXCEPT</code>-Knoten aus, um im Detail-Panel sein
  Fehler-Muster und die Capture-Variable (<code>AS \${error}</code>) zu
  bearbeiten. Wechseln Sie jederzeit zum Code-Tab, um den generierten
  <code>.robot</code>-Text zu sehen &mdash; die Struktur und ihre
  <code>END</code>-Marker bleiben beim Round-Trip originalgetreu erhalten.
</p>
<h4>Synchronisation</h4>
<p>
  Alle drei Editor-Tabs (Visual Editor, Code, Flow) teilen sich dasselbe Datenmodell.
  \u00C4nderungen in einem Tab werden sofort in den anderen reflektiert. Beispielsweise wird
  das Hinzuf\u00FCgen eines Keyword-Knotens im Flow-Tab sowohl das Visual-Editor-Formular
  als auch den rohen <code>.robot</code>-Code aktualisieren.
</p>`,
        tip: 'Nutzen Sie die MiniMap in der unteren rechten Ecke der Flow-Canvas, um in gro\u00DFen Test-Suites zu navigieren. Das Controls-Panel erm\u00F6glicht Zoom und Ansichtsanpassung.'
      },
      {
        id: 'flow-editor-settings',
        title: 'Testfall- &amp; Keyword-Einstellungen (Seitennotizen)',
        content: `
<p>
  In Robot Framework lassen sich an einen Testfall <strong><code>[&hellip;]</code>-
  Einstellungen</strong> anh\u00E4ngen (<code>[Documentation]</code>, <code>[Tags]</code>,
  <code>[Setup]</code>, <code>[Teardown]</code>, <code>[Template]</code>,
  <code>[Timeout]</code>) und an eine Keyword-Definition dieselben plus
  <code>[Arguments]</code>. Der Flow-Editor zeigt jede gef\u00FCllte Einstellung
  als eigene <strong>Seitennotiz</strong>, vertikal gestapelt links vom
  Start-Knoten und \u00FCber eine gestrichelte Kante verbunden.
</p>
<p>
  Klicken Sie auf den <strong>Start</strong>-Knoten, um den Testfall oder das Keyword umzubenennen und Einstellungen hinzuzufügen.
</p>
<p>
  Jede Seitennotiz zeigt ein Label wie <code>[Tags]</code> und eine kurze
  kursive Vorschau des Werts (mehrzeilige Dokumentation wird auf zwei Zeilen
  geclamped, damit eine lange <code>[Documentation]</code> die Notiz darunter
  nicht verdr\u00E4ngt). Klicken Sie eine Seitennotiz an, um ein typabh\u00E4ngiges
  Detail-Panel zu \u00F6ffnen:
</p>
<ul>
  <li><strong>[Documentation]</strong> &mdash; mehrzeiliges Textfeld. Mehrzeiliger
  Text wird beim Speichern als <code>...</code>-Folgezeilen in der
  <code>.robot</code>-Datei abgelegt.</li>
  <li><strong>[Tags]</strong> / <strong>[Arguments]</strong> &mdash;
  komma-separierte Eingabe. <code>${'${name}'}=default</code> ist eine
  g\u00FCltige Argument-Spec; <code>${'@{name}'}</code> funktioniert f\u00FCr Varargs.</li>
  <li><strong>[Setup]</strong> / <strong>[Teardown]</strong> &mdash; Keyword-
  Name, der vor / nach dem Body l\u00E4uft. \u00DCberschreibt das Suite-Level Test
  Setup / Teardown nur f\u00FCr diesen Testfall.</li>
  <li><strong>[Template]</strong> (nur Testf\u00E4lle) &mdash; macht den Body zu
  einer datengetriebenen Schleife, in der jede Zeile ein Aufruf des Template-
  Keywords mit der Zeile als Argumente ist.</li>
  <li><strong>[Timeout]</strong> &mdash; maximale Laufzeit, danach wird
  abgebrochen (z. B. <code>30s</code>, <code>5 minutes</code>).</li>
</ul>
<h4>Einstellung hinzuf\u00FCgen</h4>
<p>
  Klicken Sie auf den Start-Knoten, um das <strong>Testfall-Einstellungen</strong>-
  bzw. <strong>Keyword-Einstellungen</strong>-Panel zu \u00F6ffnen. F\u00FCr jeden Typ,
  der noch nicht angef\u00FCgt ist, erscheint ein <strong>+ [&hellip;]</strong>-
  Button; klick \u2014 und die Seitennotiz erscheint mit gedimmtem
  \u201Eklicken zum Bearbeiten\u201C-Platzhalter, bereit zur Eingabe. Sobald jede
  Einstellung gef\u00FCllt ist, f\u00E4llt das Panel auf einen Hinweis zur\u00FCck, der auf
  die Seitennotizen verweist.
</p>
<h4>Einstellung entfernen</h4>
<p>
  \u00D6ffnen Sie das Detail-Panel der Seitennotiz und nutzen Sie den
  <strong>&times;</strong>-Button im Header. Die Seitennotiz verschwindet
  vom Canvas, sobald der zugrundeliegende Wert geleert ist.
</p>
<p>
  Eingaben werden lokal gepuffert und erst bei <strong>blur</strong> in das
  Form zur\u00FCckgeschrieben &mdash; Tippen feuert keinen Deep-Watcher pro
  Tastendruck mehr ab, das Panel bleibt w\u00E4hrend mehrteiliger Eingaben
  ge\u00F6ffnet.
</p>`,
        tip: 'Eine Seitennotiz ist nur eine Visualisierung der zugrundeliegenden [Documentation] / [Tags] / etc.-Zeile \u2014 der Round-Trip-Serialisierer produziert immer die kanonische .robot-Syntax, eine im Flow-Tab bearbeitete und gespeicherte Datei sieht also identisch aus zu einer von Hand geschriebenen.'
      },
      {
        id: 'explorer-search',
        title: 'Dateisuche',
        content: `
<p>
  Am oberen Rand des Explorers befindet sich ein Suchfeld, mit dem Sie
  Dateien innerhalb des ausgew\u00E4hlten Repositories suchen k\u00F6nnen.
  Die Suche filtert den Dateibaum in Echtzeit nach dem eingegebenen
  Suchbegriff.
</p>
<p>
  Die Suche durchsucht sowohl Dateinamen als auch Verzeichnisnamen.
  Treffer werden im Dateibaum hervorgehoben.
</p>`
      },
      {
        id: 'explorer-run-tests',
        title: 'Einzelne Tests ausf\u00FChren',
        content: `
<p>
  Bei ge\u00F6ffneten <code>.robot</code>-Dateien k\u00F6nnen Sie einzelne
  Testf\u00E4lle direkt aus dem Explorer heraus starten:
</p>
<ol>
  <li>\u00D6ffnen Sie eine <code>.robot</code>-Datei im Editor</li>
  <li>Die erkannten Testf\u00E4lle werden aufgelistet</li>
  <li>Klicken Sie auf das <strong>Ausf\u00FChren</strong>-Symbol neben einem Testfall</li>
  <li>Der Run wird gestartet und Sie k\u00F6nnen den Fortschritt auf der Ausf\u00FChrungs-Seite verfolgen</li>
</ol>
<p>
  Alternativ k\u00F6nnen Sie die gesamte Datei ausf\u00FChren, indem Sie den
  <strong>Alle ausf\u00FChren</strong>-Button in der Toolbar verwenden.
</p>`,
        tip: 'F\u00FCr die Testausf\u00FChrung ist mindestens die Rolle Runner erforderlich.'
      }
    ]
  },
  // ─── 5. Recorder ──────────────────────────────────────────────────
  {
    id: 'recorder',
    title: 'Recorder',
    icon: '\uD83D\uDD34',
    subsections: [
      {
        id: 'recorder-overview',
        title: 'Was ist der Recorder?',
        content: `
<p>
  Der <strong>RoboScope Recorder</strong> erm\u00F6glicht es, Browser-Interaktionen aufzuzeichnen und
  automatisch <code>.robot</code>-Testdateien zu generieren. Es gibt zwei Aufnahmemethoden:
</p>
<ul>
  <li><strong>Recorder v2 (empfohlen)</strong> &mdash; \u00D6ffnen Sie den Launcher \u00FCber den
  Sidebar-Eintrag <em>Recorder</em> oder direkt aus der Explorer-Toolbar \u00FCber den Button
  <em>Recorder v2</em> (der Explorer-Button w\u00E4hlt das aktuelle Repository vor). Der Launcher
  bietet eine Transport-Auswahl (Web / Desktop&nbsp;Windows), ein optionales Feld <em>URL \u00F6ffnen</em>,
  damit der gesteuerte Browser direkt zur Startseite navigiert (nur <code>http://</code> /
  <code>https://</code> sind erlaubt &mdash; leer lassen f\u00FCr <code>about:blank</code>),
  \u00F6ffnet eine kontrollierte Browser-Sitzung und streamt jede erfasste Aktion \u00FCber
  Server-Sent Events in die Live-Schrittliste &mdash; inklusive Selektor-Kandidaten pro Schritt.</li>
  <li><strong>Chrome-Erweiterung</strong> &mdash; Installieren Sie die RoboScope Recorder-Erweiterung, um
  direkt in Ihrem eigenen Browser aufzunehmen. Aktionen werden bei bestehender Verbindung \u00FCber die API an RoboScope weitergeleitet.
  Der fr\u00FChere In-App-Recorder-Button in der Explorer-Toolbar wurde entfernt; Chrome-Erweiterung-Workflows sind
  nicht betroffen, da sie direkt mit dem Backend sprechen.</li>
</ul>
<h4>Aufnahme-Ablauf</h4>
<ol>
  <li>Starten Sie eine Aufnahme (In-App oder \u00FCber die Erweiterung)</li>
  <li>Interagieren Sie mit der zu testenden Webanwendung</li>
  <li>Stoppen Sie die Aufnahme &mdash; RoboScope generiert eine <code>.robot</code>-Datei</li>
  <li>\u00DCberpr\u00FCfen, bearbeiten und speichern Sie den generierten Test in Ihrem Projekt</li>
</ol>`,
        tip: 'Der In-App-Recorder funktioniert ohne Browser-Erweiterung. Er \u00F6ffnet das Chromium einer Ihrer Testumgebungen oder ein installiertes Chrome oder Edge. Die Chrome-Erweiterung ist n\u00FCtzlich, wenn Sie in einem Browser aufnehmen m\u00F6chten, in dem Sie bereits angemeldet sind.'
      },
      {
        id: 'recorder-checks',
        title: 'Prüfungen und Passwörter',
        content: `
<p>Mit einem Rechtsklick auf ein Element im Recorder-Browser fügen Sie Schritte hinzu, für die es keine Mausgeste gibt. Das Menü ist englisch:</p>
<ul>
  <li><strong>Check</strong> (Prüfen) &mdash; der Text ist oder enthält etwas, das Element ist sichtbar, ein Kästchen ist angehakt. Der aktuelle Text ist vorgeschlagen und lässt sich ändern.</li>
  <li><strong>Wait</strong> (Warten) &mdash; bis das Element verschwunden ist oder die Seite geladen hat.</li>
  <li><strong>Do</strong> (Ausführen) &mdash; Maus hierher bewegen, zum Element scrollen, eine Taste drücken, ein Bildschirmfoto machen.</li>
</ul>
<h4>Passwörter</h4>
<p>Was Sie in ein Passwortfeld tippen, wird <strong>nie aufgezeichnet</strong>. Im Test steht <code>Type Secret    …    %PASSWORD</code>: Legen Sie in der Umgebung eine Variable <code>PASSWORD</code> an (Umgebungen &gt; Variablen) und markieren Sie sie als geheim. Alle Passwortfelder einer Aufnahme verwenden diesen Namen; vergeben Sie im Editor eigene Namen, wenn es verschiedene Passwörter sind.</p>`,
        tip: 'Ein Test ohne Prüfung zeigt nur, dass sich die Seite bedienen ließ, nicht dass sie das Richtige anzeigt.'
      },
      {
        id: 'recorder-desktop',
        title: 'Eine Windows-Anwendung aufzeichnen',
        content: `
<p>Wählen Sie im Launcher <em>Desktop (Windows)</em>, um statt einer Webseite ein Windows-Programm aufzuzeichnen. RoboScope findet die Elemente mit <strong>PlatynUI</strong> und schreibt einen Test für dessen Library.</p>
<ul>
  <li><strong>Programm</strong> wird gestartet und allein aufgezeichnet, z. B. <code>notepad.exe</code>. Leer lassen, um alle Fenster außer Ihrem Browser aufzuzeichnen.</li>
  <li>Aufgezeichnet werden Klicks (links, rechts, doppelt), das Mausrad, Text und Tastenkürzel wie <code>&lt;Ctrl+S&gt;</code>. Ziehen mit der Maus nicht.</li>
  <li><strong>Passwörter werden nie aufgezeichnet.</strong> Der Test tippt <code>%{PASSWORD}</code>: Setzen Sie diese Umgebungsvariable für den Lauf.</li>
  <li>Das geht nur in einem Browser an dem Computer, auf dem RoboScope läuft, unter Windows: Die Aufnahme sieht Maus und Tastatur dieses Computers. Als Administrator gestartete Programme lassen sich nicht aufzeichnen.</li>
</ul>
<h4>Den aufgezeichneten Test ausführen</h4>
<p>Die Umgebung braucht <code>robotframework-platynui</code> (Umgebungen &gt; Pakete oder die Library-Prüfung). RoboScope installiert die Version, die zum Recorder passt; sie ist eine Vorabversion und braucht Python 3.12. Der Test bewegt die echte Maus: Der Desktop muss entsperrt sein, und niemand sollte ihn währenddessen benutzen.</p>
<pre><code>*** Settings ***
Library           PlatynUI.BareMetal
Library           Process

*** Test Cases ***
Recording 21
    [Teardown]    Terminate All Processes    kill=True
    Start Process    notepad.exe
    Pointer Click    /app:Application[@Name="notepad"]//Edit[@Id="15"]
    Keyboard Type    /app:Application[@Name="notepad"]//Edit[@Id="15"]    Hello</code></pre>`,
        tip: 'Warten Sie auf „Aufnahme läuft — bediene die Anwendung“, bevor Sie beginnen; frühere Schritte werden nicht aufgezeichnet.'
      },
      {
        id: 'recorder-anatomy',
        title: 'Aufbau der generierten .robot-Datei',
        content: `
<p>
  Web-Aufnahmen werden zu einer eigenst\u00E4ndigen <code>.robot</code>-Datei mit einem
  <strong>Variables-Block</strong> f\u00FCr den Headless-Schalter und einem Browser-Library-
  Bootstrap, der f\u00FCr reale Webseiten optimiert ist.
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
    Click    text=Anmelden
    ...</code></pre>
<h4>Warum <code>\${HEADLESS}</code> als Variable</h4>
<p>
  So kann zwischen sichtbarem und Headless-Modus gewechselt werden, ohne den Test
  selbst anzufassen \u2014 einfach beim Aufruf \u00FCberschreiben:
  <code>robot --variable HEADLESS:true tests/&lt;datei&gt;.robot</code>. Default ist
  <code>false</code> (sichtbarer Browser), passend zum interaktiven Aufnahmekontext.
</p>
<h4>Warum <code>wait_until=domcontentloaded</code></h4>
<p>
  Playwrights Default <code>wait_until="load"</code> wartet auf jede Subressource
  (Werbung, Tracker, sp\u00E4t geladene <code>&lt;script&gt;</code>-Tags). Auf realen
  Seiten passiert das oft nicht innerhalb der 10 s Browser-Library-Timeout \u2014 der
  Test schl\u00E4gt fehl, obwohl die Seite optisch fertig ist.
  <code>domcontentloaded</code> reicht: das DOM ist geparst, jeder folgende Click /
  Type Text / Scroll To Element findet sein Ziel.
</p>
<h4>Bearbeiten im visuellen Editor</h4>
<p>
  Im Detail-Panel des Flow-Editors gibt es neben jedem typisierten Eingabefeld
  (Checkbox / Zahl / Auswahl) einen kleinen <code>{}</code>-Button, der den Slot
  in eine Texteingabe umschaltet \u2014 n\u00FCtzlich, um eine Variable wie
  <code>\${HEADLESS}</code> in einem Bool-Parameter zu setzen oder Werte einzugeben,
  die der Recorder nicht erkennen konnte.
</p>`
      },
      {
        id: 'recorder-selector-verification',
        title: 'Selektor-Verifikation &amp; Shadow DOM',
        content: `
<p>
  Jede aufgenommene Aktion erh\u00E4lt eine Liste von Selektor-Kandidaten &mdash;
  <code>data-testid</code>, <code>role + name</code>, <code>text</code>,
  <code>css</code> (id, Klasse, parent-scoped), <code>xpath</code> und eine
  Shadow-DOM-aware <code>host &gt;&gt; inner</code>-Kette wo passend.
  RoboScope rankt sie so, dass der aktive Kandidat die Strict-Mode-Regel
  von Playwright bei Replay \u00FCbersteht.
</p>
<h4>Sichtbarkeits-bewusste Eindeutigkeit</h4>
<p>
  Beim Capture l\u00F6st der Verifier jeden Kandidaten gegen die Live-Seite in
  einem einzigen <code>evaluate_all</code>-Roundtrip auf und liefert
  <code>{ total, visible, actionable }</code>:
</p>
<ul>
  <li><strong>actionable = 1</strong> &mdash; Gold; genau ein
  sichtbarer + klickbarer Treffer.</li>
  <li><strong>visible = 1</strong> &mdash; verifiziert, kleine
  Strafe (-5); Element ist sichtbar aber deaktiviert
  (z. B. read-only Input).</li>
  <li><strong>visible &ge; 2</strong> &mdash; Multi-Match; in eine
  strategie-spezifische <code>:nth-match(1)</code> /
  <code>... &gt;&gt; nth=0</code>-Form umgeschrieben, damit Strict-
  Mode-Replay trotzdem genau ein Element trifft. Strafe -15, sodass
  ein Parent-kontextualisierter Alternativ-Kandidat vorbeizieht,
  wenn vorhanden.</li>
  <li><strong>visible = 0, total &ge; 1</strong> &mdash; Element ist
  versteckt; nur als Notnagel behalten (-25), damit ein sp\u00E4terer
  Auto-Heal es ausprobieren kann, aber jede sichtbare Alternative
  gewinnt.</li>
  <li><strong>total = 0</strong> &mdash; Selektor zeigt auf nichts,
  f\u00E4llt raus.</li>
</ul>
<h4>Parent-Kontext-Disambiguierung</h4>
<p>
  Ein nacktes <code>button.submit-btn</code>, das jeden Submit-Button
  auf der Seite trifft, ist die h\u00E4ufigste Strict-Mode-Failure-Quelle
  bei Replay. Die CSS-Strategie emittiert daher zus\u00E4tzlich eine
  Vorfahren-gescopte Variante, sobald ein Vorfahre eine stabile id /
  data-testid tr\u00E4gt &mdash; z. B.
  <code>#checkout-form button.submit-btn</code> &mdash; mit
  Quality-Bonus +10 gegen\u00FCber der nackten Klassen-Kette. Der
  Verifier bevorzugt sie, wann immer sie disambiguiert.
</p>
<h4>Shadow DOM</h4>
<p>
  Das Capture-Skript nutzt f\u00FCr jedes Event
  <code>ev.composedPath()[0]</code>, damit ein Klick in einer Open
  Shadow Root das *echte* angeklickte Element erfasst, nicht den
  Host im Light-DOM. Der Vorfahren-Walk \u00FCberquert Shadow-Grenzen
  \u00FCber den Host-Knoten; jeder Vorfahre tr\u00E4gt ein
  <code>is_shadow_host</code>-Flag.
</p>
<p>
  Lebt das erfasste Element in einer (oder mehreren) Open Shadow
  Roots, emittiert die Synthese einen Playwright-chained
  <code>&lt;host-selector&gt; &gt;&gt; &lt;inner&gt;</code>-Kandidaten
  (z. B. <code>my-dialog &gt;&gt; [data-testid=&quot;save-btn&quot;]</code>).
  Das durchst\u00F6\u00DFt die Shadow-Grenze explizit &mdash; sich auf
  Playwrights implizites Piercing zu verlassen ist Engine-abh\u00E4ngig
  und auf Browser-Library / RF-Runner-Seite leicht falsch
  konfigurierbar. Closed Shadow Roots bleiben f\u00FCr Userspace-JS
  undurchsichtig, deshalb fallen Closed-Root-Elemente auf den
  erfassten Host-Selektor zur\u00FCck.
</p>`,
        tip: 'In der Recorder-UI bedeutet ein gr\u00FCnes \u2713 neben einem Selektor, dass er auf der Live-Seite genau ein sichtbares + klickbares Element aufl\u00F6st. Mehrere Kandidaten erscheinen nach Rang sortiert \u2014 der Picker erlaubt, auf einen anderen umzuschalten, falls die Auto-Wahl nicht passt.'
      },
      {
        id: 'recorder-extension',
        title: 'Chrome-Erweiterung',
        content: `
<p>
  Die <strong>RoboScope Recorder</strong> Chrome-Erweiterung zeichnet Interaktionen direkt
  in Ihrem Browser auf &mdash; kein separates Browser-Fenster n\u00F6tig. Besonders n\u00FCtzlich
  f\u00FCr Seiten, die eine Authentifizierung erfordern, da Sie bereits angemeldet sind.
</p>
<h4>Installation</h4>
<ol>
  <li>Im RoboScope-Repository das Verzeichnis <code>extension/</code> finden</li>
  <li><code>chrome://extensions</code> in Chrome oder einem Chromium-basierten Browser \u00F6ffnen</li>
  <li><strong>Entwicklermodus</strong> aktivieren (Schalter oben rechts)</li>
  <li><strong>Entpackte Erweiterung laden</strong> klicken und den Ordner <code>extension/</code> ausw\u00E4hlen</li>
  <li>Das RoboScope-Recorder-Symbol erscheint in der Browser-Toolbar</li>
</ol>
<h4>Verbindung mit RoboScope</h4>
<ol>
  <li>Rechtsklick auf das Erweiterungs-Symbol und <strong>Optionen</strong> w\u00E4hlen</li>
  <li><strong>Server-URL</strong> eingeben (z.B. <code>http://localhost:8000</code>)</li>
  <li>Einen <strong>API-Token</strong> eingeben (erstellen unter Einstellungen &rarr; API-Tokens)</li>
  <li><strong>Verbindung testen</strong> klicken zur \u00DCberpr\u00FCfung</li>
  <li>Das Ziel-<strong>Projekt</strong> aus dem Dropdown ausw\u00E4hlen</li>
  <li><strong>Speichern</strong> klicken</li>
</ol>
<p>
  Nach erfolgreicher Verbindung erscheint ein gr\u00FCner Indikator im Erweiterungs-Popup.
  Alle aufgezeichneten Aktionen werden automatisch an Ihre RoboScope-Instanz weitergeleitet.
</p>`,
        tip: 'Die Erweiterung funktioniert auch im Standalone-Modus ohne RoboScope-Verbindung &mdash; sie generiert .robot-Dateien lokal zum Herunterladen.'
      },
      {
        id: 'recorder-extension-usage',
        title: 'Erweiterung verwenden',
        content: `
<p>
  Klicken Sie auf das Erweiterungs-Symbol, um das Popup zu \u00F6ffnen:
</p>
<ol>
  <li><strong>Aufnehmen</strong> klicken, um Aktionen auf der aktuellen Seite zu erfassen</li>
  <li>Mit der Seite interagieren &mdash; Klicks, Texteingaben und Auswahlen werden erfasst</li>
  <li><strong>Stopp</strong> klicken, um die Aufnahme zu beenden und das Skript zu generieren</li>
  <li><strong>Kopieren</strong> oder <strong>Herunterladen</strong> verwenden, um die generierte <code>.robot</code>-Datei zu speichern</li>
</ol>
<h4>Weitere Funktionen</h4>
<ul>
  <li><strong>Pause / Fortsetzen</strong> &mdash; Aufnahme vor\u00FCbergehend unterbrechen ohne erfasste Aktionen zu verlieren</li>
  <li><strong>Seite scannen</strong> &mdash; Aktuelle Seite nach allen interaktiven Elementen durchsuchen und Locator generieren</li>
  <li><strong>XPath-Konsole</strong> &mdash; XPath-Ausdr\u00FCcke mit visueller Hervorhebung auf der Seite validieren</li>
  <li><strong>Vorlagen</strong> &mdash; Vorgefertigte Skript-Vorlagen einf\u00FCgen (Login-Flow, Formular, Navigation)</li>
  <li><strong>Einstellungen</strong> &mdash; Ziel-Bibliothek (Browser / SeleniumLibrary), Syntax (RPA / Testing) und Sprache w\u00E4hlen</li>
</ul>
<h4>Ziel-Bibliothek</h4>
<table>
  <thead>
    <tr><th>Bibliothek</th><th>Keywords</th><th>Anwendungsfall</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Browser</strong></td>
      <td><code>Click</code>, <code>Fill Text</code>, <code>Select Options By</code></td>
      <td>Modernes Playwright-basiertes Testen</td>
    </tr>
    <tr>
      <td><strong>SeleniumLibrary</strong></td>
      <td><code>Click Element</code>, <code>Input Text</code>, <code>Select From List By Value</code></td>
      <td>Legacy Selenium-basiertes Testen</td>
    </tr>
  </tbody>
</table>`
      }
    ]
  },

  {
    id: 'execution',
    title: 'Ausf\u00FChrung',
    icon: '\u25B6\uFE0F',
    subsections: [
      {
        id: 'execution-new-run',
        title: 'Neuen Run starten',
        content: `
<p>
  Um einen neuen Testlauf zu starten, klicken Sie auf
  <strong>Neuer Run</strong> auf der Ausf\u00FChrungs-Seite. Im Dialog
  konfigurieren Sie:
</p>
<table>
  <thead>
    <tr><th>Feld</th><th>Beschreibung</th><th>Pflicht</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Repository</strong></td>
      <td>Das Repository, aus dem Tests ausgef\u00FChrt werden sollen</td>
      <td>Ja</td>
    </tr>
    <tr>
      <td><strong>Zielpfad</strong></td>
      <td>Datei oder Verzeichnis relativ zum Repository-Root (z.\u202FB. <code>tests/login.robot</code>)</td>
      <td>Ja</td>
    </tr>
    <tr>
      <td><strong>Timeout</strong></td>
      <td>Maximale Laufzeit in Sekunden (Standard: 3600)</td>
      <td>Nein</td>
    </tr>
  </tbody>
</table>
<p>
  Nach dem Start wird der Run in die Warteschlange eingereiht. Da RoboScope mit
  einem einzelnen Worker arbeitet (<code>max_workers=1</code>), werden Runs
  nacheinander in FIFO-Reihenfolge abgearbeitet.
</p>
<h4>Pending-Aktivit\u00E4ts-Panel</h4>
<p>
  Solange ein Run den Status <code>pending</code> hat, zeigt das Run-Detail-Panel
  eine gelbe <em>Pending-Activity</em>-Box, die erkl\u00E4rt, <strong>warum</strong> er noch nicht startet:
</p>
<ul>
  <li><strong>Wartet hinter N Run(s)</strong> &mdash; ein oder mehrere fr\u00FChere Runs belegen noch
  den Executor-Slot. Die Box aktualisiert die Position alle paar Sekunden.</li>
  <li><strong>Warten auf Docker-Image-Build f\u00FCr &lt;Umgebung&gt;</strong> &mdash; die zugeordnete Umgebung
  baut gerade ihr Image. Der aktuelle Build-Log-Auszug wird direkt im Panel angezeigt, damit
  der Fortschritt sichtbar bleibt, ohne die Seite zu wechseln. Der Link <em>Umgebungen \u00F6ffnen</em>
  f\u00FChrt zum vollst\u00E4ndigen Log auf der Umgebungen-Seite.</li>
  <li><strong>Run wird vorbereitet\u2026</strong> &mdash; kurzer \u00DCbergangszustand, der normalerweise innerhalb
  weniger Sekunden nach <code>running</code> wechselt.</li>
</ul>`,
        tip: 'Wenn Auto-Sync aktiviert ist, wird das Repository vor der Ausf\u00FChrung automatisch auf den neuesten Stand gebracht.'
      },
      {
        id: 'execution-advanced-config',
        title: 'Erweiterte Ausführungskonfiguration',
        content: `
<p>
  Über Repository und Zielpfad hinaus bietet der Ausführungsdialog optionale
  Einstellungen dafür, <em>wie</em> Robot Framework ausgeführt wird. Einige stehen
  allen zur Verfügung; die mächtigeren Hebel sind durch Feature-Flags geschützt,
  die zuerst von einer Administratorin oder einem Administrator aktiviert werden müssen.
</p>
<h4>Tags ein-/ausschließen per Auswahlliste</h4>
<p>
  Mit den Feldern <strong>Tags einschließen</strong> und <strong>Tags ausschließen</strong>
  lässt sich nur eine Teilmenge der Tests ausführen. RoboScope durchsucht die Suites
  des Repositorys nach allen deklarierten Tags (<code>[Tags]</code>,
  <code>Test Tags</code>, <code>Force Tags</code>, <code>Default Tags</code>,
  <code>Keyword Tags</code>) und bietet sie als Auswahlliste an, sodass man sich keine
  Namen merken muss. Ein noch nicht erkannter Tag kann weiterhin frei eingetippt werden.
</p>
<h4>Erweiterte Argumente &amp; Variablen (durch Admin freigeschaltet)</h4>
<p>
  Aktiviert ein Administrator das Feature-Flag <code>executionAdvancedArgs</code>,
  erscheint für Nutzer ab der Rolle <strong>Editor</strong> ein Bereich
  <strong>Erweitert</strong>. Er bietet einen <strong>Variablen</strong>-Editor
  (Schlüssel/Wert, übergeben als <code>--variable KEY:VALUE</code>) sowie ein
  freies <strong>Robot-Argumente</strong>-Feld für unbedenkliche Zusatz-Flags wie
  <code>--randomize all</code>.
</p>
<p>
  Aus Sicherheitsgründen prüft RoboScope jedes Argument vor der Ausführung. Flags,
  die Ausgabepfade steuern (<code>--outputdir</code>, <code>--log</code>,
  <code>--report</code>, …) sowie alles, was Code laden oder ausführen kann
  (<code>--listener</code>, <code>--pythonpath</code>, <code>--variablefile</code>,
  <code>--argumentfile</code>, <code>--prerunmodifier</code>, …) werden abgelehnt —
  einschließlich ihrer Kurzformen und Abkürzungen. Argumente werden immer als Liste
  übergeben, niemals über eine Shell, und jede erweiterte Ausführung wird im
  Audit-Log protokolliert.
</p>
<h4>PreRunModifier &amp; datengetriebene Tests (durch Admin freigeschaltet)</h4>
<p>
  Zwei weitere Hebel liegen hinter eigenen, standardmäßig deaktivierten Flags:
  <code>executionPreRunModifierUserCode</code> (nur Admin — wendet eigenen
  Modifier-Code an, der das Suite-Modell vor der Ausführung verändert) und
  <code>executionDataDriver</code> (erzeugt Testfälle zur Laufzeit aus einer
  CSV-Datenquelle gegen einen <code>[Template]</code>-Test). Beide sind
  standardmäßig aus und für Power-User gedacht.
</p>
<h4>Verwandt</h4>
<ul>
  <li><strong>Suite-Init-Dateien</strong> — die <code>__init__.robot</code> einer
  Suite kann im Editor bearbeitet werden; RoboScope warnt, wenn sie einen
  <code>*** Test Cases ***</code>-Abschnitt deklariert, den Robot Framework in einer
  Init-Datei verbietet. Siehe <em>Explorer</em>.</li>
  <li><strong>Langname &amp; strukturelle Id</strong> — der vollständige
  <code>Suite.Sub.Test</code>-Langname und die strukturelle Id (z.&nbsp;B.
  <code>s1-t1</code>) jedes Tests werden schreibgeschützt in der Berichtsdetailansicht
  angezeigt. Siehe <em>Berichte</em>.</li>
</ul>`,
        tip: 'Der Bereich „Erweitert“ bleibt ausgeblendet, solange sein Feature-Flag nicht aktiviert ist — RoboScope zeigt nie ein Bedienelement, das man nicht nutzen kann. Ein Administrator kann die Flags unter Einstellungen → Features umschalten.'
      },
      {
        id: 'execution-modifiers',
        title: 'Ausführungs-Modifier & Code-Lade-Hebel',
        content: `
<p>
  Über einfache Argumente hinaus kann RoboScope <strong>Ausführungs-Modifier</strong> und zwei
  repo-beschränkte Code-Lade-Hebel anwenden. Das sind <strong>kuratierte Kanäle</strong>, keine
  Umgehung der Sicherheits-Deny-Liste: Das Freitext-Argumentfeld weist Code-Lade-Flags weiterhin
  für alle ab, auch für Administratoren.
</p>
<h4>Modifier vor vs. nach der Ausführung</h4>
<p>Ein Robot-Framework-Modifier ist eine Python-Klasse, die das Testmodell verändert:</p>
<ul>
  <li><strong>Pre-Run-Modifier</strong> (<code>--prerunmodifier</code>) laufen <em>vor</em> der
  Ausführung gegen das Suite-/Testmodell — z.&nbsp;B. Tags hinzufügen, Tests umbenennen oder filtern.</li>
  <li><strong>Post-Run-Modifier</strong> (<code>--prerebotmodifier</code>) laufen <em>nach</em> der
  Ausführung gegen das Ergebnismodell — der richtige Hook, um <strong>Ergebnisse an Ihr
  Testmanagement zu übergeben</strong> oder einen eigenen Report zu erzeugen.</li>
</ul>
<h4>Live-Listener</h4>
<p>
  Ein <strong>Listener</strong> (z.&nbsp;B. <code>roboscope_live_progress</code>) erhält live,
  ereignisweise Callbacks <em>während</em> der Ausführung (Start/Ende jedes Tests, Log-Meldungen),
  statt das Modell einmalig zu verändern. Mit einem Listener streamen Sie Ergebnisse an ein
  Dashboard oder Testmanagement, <em>während der Lauf fortschreitet</em> — im Gegensatz zum
  Post-Run-Modifier, der einmal nach dem Lauf wirkt. Eigene Listener registrieren sich über
  dasselbe Registry und dieselben Vertrauensstufen, laufen neben RoboScopes eingebauten Listenern
  und ersetzen sie nie.
</p>
<h4>Drei Vertrauensstufen</h4>
<p>RoboScope bietet Modifier und Listener nur aus einem geprüften Registry an, nie als frei getippten Klassenpfad:</p>
<ul>
  <li><strong>Integriert</strong> — von RoboScope mitgeliefert und geprüft. Für Editoren verfügbar.</li>
  <li><strong>Organisation</strong> — von Ihrem Betreiber per Backend-Konfiguration registriert
  (siehe unten). Zur Deploy-Zeit vertraut, daher ebenfalls für Editoren verfügbar.</li>
  <li><strong>Benutzercode</strong> — ein beliebiger Klassenpfad zur Laufzeit. Nur Admin, hinter
  einem eigenen Feature-Flag und einer ausdrücklichen &bdquo;führt beliebigen Code aus&ldquo;-Zustimmung.</li>
</ul>
<h4>Eigene Modifier der Organisation registrieren (Betreiber)</h4>
<p>
  Ein Betreiber fügt eigene Modifier ausschließlich per <strong>Backend-Konfiguration</strong>
  hinzu (nie über die UI), über einen der beiden Wege:
</p>
<ol>
  <li><strong>Python-Entry-Point</strong> — ein Paket bereitstellen, das die
  <code>roboscope.modifiers</code>-Entry-Point-Gruppe exponiert; in die Backend-Umgebung
  installieren, dann registriert es sich beim Start selbst.</li>
  <li><strong>Konfigurationsdatei</strong> — <code>ROBOSCOPE_MODIFIERS_CONFIG</code> auf eine
  JSON/TOML-Datei mit Einträgen <code>{key, class_path, kind, label}</code> zeigen lassen.</li>
</ol>
<p>
  Jede registrierte Klasse wird beim Start validiert; ein fehlerhafter Eintrag wird protokolliert
  und übersprungen (nie ein Boot-Fehler). Beispiel-Eintrag für einen Ergebnisse&rarr;TMS-Sync:
</p>
<pre><code>{
  "modifiers": [
    {
      "key": "tms_sync",
      "class_path": "mycompany.roboscope.TmsSync",
      "kind": "prerebot",
      "label": "Ergebnisse an TMS senden"
    }
  ]
}</code></pre>
<p>Nach der Registrierung erscheint <em>Ergebnisse an TMS senden</em> im Post-Run-Picker des Ausführungsdialogs.</p>
<h4>Repo-beschränkte Code-Lade-Hebel (Admin)</h4>
<p>Zwei weitere, nur für Admins, jeweils hinter eigenem Feature-Flag und ausdrücklicher Zustimmung:</p>
<ul>
  <li><strong>Python-Pfad</strong> (<code>--pythonpath</code>) — ein repo-relatives Verzeichnis zum
  Import-Pfad hinzufügen (z.&nbsp;B. für eine eigene Bibliothek).</li>
  <li><strong>Variablendatei</strong> (<code>--variablefile</code>) — Variablen aus einer
  Repository-Datei laden.</li>
</ul>
<p>Beide sind <strong>auf den Repository-Baum beschränkt</strong> — ein Pfad, der ihn verlässt, wird abgewiesen.</p>`,
        tip: 'Modifier und die Code-Lade-Hebel greifen auf dem Docker-Runner möglicherweise nicht: In der Backend-Umgebung installierte Klassen sind im Test-Container nicht importierbar. Nutzen Sie dafür den Subprocess-Runner.'
      },
      {
        id: 'execution-status-table',
        title: 'Run-Status-Tabelle',
        content: `
<p>
  Die Haupttabelle zeigt alle Testl\u00E4ufe mit folgenden Spalten:
</p>
<ul>
  <li><strong>Status</strong> \u2014 Farbiger Badge: <code>pending</code> (grau), <code>running</code> (blau), <code>passed</code> (gr\u00FCn), <code>failed</code> (rot), <code>error</code> (orange), <code>cancelled</code> (grau), <code>timeout</code> (gelb)</li>
  <li><strong>Repository</strong> \u2014 Name des verwendeten Repositories</li>
  <li><strong>Zielpfad</strong> \u2014 Ausgef\u00FChrte Datei oder Verzeichnis</li>
  <li><strong>Gestartet</strong> \u2014 Zeitpunkt des Run-Starts</li>
  <li><strong>Dauer</strong> \u2014 Bisherige oder endg\u00FCltige Laufzeit</li>
  <li><strong>Aktionen</strong> \u2014 Details anzeigen, Abbrechen, Wiederholen</li>
</ul>
<p>
  Die Tabelle aktualisiert sich \u00FCber WebSocket in Echtzeit \u2014 laufende Runs
  wechseln ihren Status ohne Neuladen der Seite.
</p>`
      },
      {
        id: 'execution-details',
        title: 'Run-Details & Ausgabe',
        content: `
<p>
  Klicken Sie auf einen Run, um die Detailansicht zu \u00F6ffnen. Hier sehen Sie:
</p>
<ul>
  <li><strong>Metadaten</strong> \u2014 Repository, Zielpfad, Timeout, gestartet von, Start-/Endzeit</li>
  <li><strong>stdout</strong> \u2014 Die Standardausgabe des Robot-Framework-Prozesses (Live-Streaming bei laufenden Runs)</li>
  <li><strong>stderr</strong> \u2014 Fehlermeldungen und Warnungen</li>
</ul>
<p>
  Bei laufenden Runs wird die Ausgabe per WebSocket in Echtzeit aktualisiert.
  Die Konsole scrollt automatisch zum Ende, sofern Sie nicht manuell
  nach oben gescrollt haben.
</p>`
      },
      {
        id: 'execution-cancel-retry',
        title: 'Abbrechen & Wiederholen',
        content: `
<p>
  Laufende und wartende Runs k\u00F6nnen \u00FCber verschiedene Wege gesteuert werden:
</p>
<h4>Einzelnen Run abbrechen</h4>
<p>
  Klicken Sie auf das <strong>Abbrechen</strong>-Symbol in der Aktionsspalte.
  Der zugeh\u00F6rige Subprozess wird tats\u00E4chlich beendet (nicht nur markiert), sodass
  Ressourcen sofort freigegeben werden. Der Run erh\u00E4lt den Status <code>cancelled</code>.
</p>
<h4>Alle Runs abbrechen</h4>
<p>
  Der Button <strong>Alle abbrechen</strong> bricht s\u00E4mtliche laufenden und
  wartenden Runs auf einmal ab. Diese Funktion steht Benutzern mit der
  Rolle <em>Runner</em> oder h\u00F6her zur Verf\u00FCgung.
</p>
<h4>Run wiederholen</h4>
<p>
  \u00DCber den <strong>Wiederholen</strong>-Button wird ein neuer Run mit identischen
  Parametern (Repository, Zielpfad, Timeout) gestartet. Der urspr\u00FCngliche
  Run bleibt im Verlauf erhalten.
</p>
<h4>Automatische Wiederholungen</h4>
<p>
  <strong>Wiederholungen bei Fehlschlag</strong> im Run-Dialog (0&ndash;3) f\u00FChrt den
  <em>gesamten</em> Run automatisch erneut aus, wenn er mit <code>failed</code> oder
  <code>timeout</code> endet &mdash; nicht nur die fehlgeschlagenen Tests. Erfolgreiche,
  abgebrochene und fehlerhafte (<code>error</code>) Runs werden nie wiederholt. Jeder Versuch
  erscheint als eigener Run mit eigenem Report (&bdquo;Versuch n von m&ldquo;). Mit erweiterten
  Optionen sind Wiederholungen nicht verf\u00FCgbar.
</p>`,
        tip: 'Abgebrochene Runs erzeugen keine Reports. Wenn der Prozess bereits Teilergebnisse geschrieben hat, werden diese nicht verarbeitet.'
      },
      {
        id: 'execution-scheduled-runs',
        title: 'Geplante Ausführungen',
        content: `
<p>
  Der Tab <strong>Zeitpläne</strong> auf der Ausführungsseite startet ein Repository-Ziel automatisch
  nach einem Cron-Ausdruck (fünf Felder: <code>Minute Stunde Tag Monat Wochentag</code>, z.&nbsp;B.
  <code>0 2 * * 1-5</code> für 02:00 an Werktagen). Ungültige Ausdrücke werden beim Speichern abgelehnt.
</p>
<ul>
  <li><strong>Zeitzone</strong> &mdash; die Cron-Felder werden in der Zeitzone des <strong>Servers</strong> ausgewertet.
      Die Spalten <strong>Letzter Lauf</strong> und <strong>Nächster Lauf</strong> zeigen die lokale Zeit Ihres Browsers.</li>
  <li><strong>Takt</strong> &mdash; der Server prüft einmal pro Minute auf fällige Zeitpläne; eine Ausführung startet also etwa innerhalb einer Minute.</li>
  <li><strong>Keine Überlappung</strong> &mdash; läuft die vorherige Ausführung des Zeitplans noch (<code>pending</code> oder <code>running</code>),
      wird der Termin übersprungen und der Zeitplan wartet auf den nächsten.</li>
  <li><strong>Läuft als Ersteller</strong> &mdash; eine geplante Ausführung wird im Namen des Benutzers gestartet, der den Zeitplan angelegt hat.
      Ist dieser deaktiviert oder gelöscht oder existiert das Repository nicht mehr, wird nichts gestartet.</li>
  <li><strong>Verpasste Termine</strong> &mdash; war der Server offline, startet ein überfälliger Zeitplan nach dem Neustart <strong>einmal</strong>; verpasste Termine werden nicht nachgeholt.</li>
  <li><strong>Nur einfache Ausführungen</strong> &mdash; geplante Ausführungen nutzen Repository, Ziel, Branch, Umgebung, Runner und Tag-Filter.
      Variablen oder erweiterte Argumente/Modifier werden nie übernommen.</li>
</ul>
<p>
  <strong>Jetzt ausführen</strong> (&#9889;) startet sofort eine Ausführung aus einem Zeitplan, auch wenn er pausiert ist,
  und ändert den nächsten geplanten Termin nicht. Dafür ist mindestens die Rolle <strong>Runner</strong> auf dem Repository nötig;
  Zeitpläne anlegen und bearbeiten erfordert <strong>Editor</strong>.
</p>`
      },
      {
        id: 'secret-masking',
        title: 'Maskierung geheimer Werte',
        content: `
<p>
  Die Werte von Umgebungsvariablen, die als <strong>geheim</strong> markiert sind (ab vier Zeichen), und die
  Hosting-Tokens der Repositorys werden überall durch <code>***</code> ersetzt, wo man die Ergebnisse eines Laufs lesen kann:
</p>
<ul>
  <li>Nach einem Lauf, ob Subprocess oder Docker, in jeder Textdatei seiner Ausgabe und in ihren Dateinamen (ein nach
      einem Geheimnis benanntes Bildschirmfoto wird umbenannt, der Verweis im Log folgt); <code>output.xml</code>, <code>log.html</code> und
      <code>report.html</code> werden aus der maskierten Ausgabe neu erzeugt, und die für Reports und Statistik
      gespeicherten Ergebnisse stammen daraus.</li>
  <li>In den Lauf- und Report-Ansichten, Downloads und Exporten, auch für früher gespeicherte Läufe.</li>
  <li>In der <strong>Live-Ausgabe</strong> eines laufenden Tests, bevor sie einen Browser erreicht.</li>
</ul>
<p>
  Die Ausgabe eines Laufs zu lesen braucht die Leserolle auf seinem Repository.
</p>
<h4>Grenzen</h4>
<ul>
  <li>Der Inhalt von Bildschirmfotos und anderen Binärdateien wird nicht maskiert: Ein auf einer Seite sichtbares
      Geheimnis bleibt im Bild (es gibt keine Texterkennung). Halten Sie Geheimnisse vom Bildschirm fern, wenn ein Test
      ein Bildschirmfoto macht, etwa indem Sie es vor der Eingabe eines Passworts aufnehmen. Eine Datei, deren
      maskierter Name nicht vergeben werden kann (schon von einer anderen Datei belegt, oder unter Windows, wo
      <code>*</code> in Namen nicht erlaubt ist), wird entfernt statt umbenannt.</li>
  <li>Ausgabe, die vor dieser Version gespeichert wurde oder bevor eine Variable als geheim markiert war, wird beim
      Auslesen maskiert; um sie auch gespeichert zu maskieren (einschließlich der komprimierten Daten in
      <code>log.html</code>), ruft ein Administrator <code>POST /api/v1/audit/masking/run</code> auf.</li>
  <li>Eine Datei, die der Docker-Container in einem Ordner hinterlassen hat, den der Server nicht beschreiben kann, wird
      nur beim Auslesen maskiert.</li>
  <li>Erkannt wird nur der gespeicherte Wert selbst: Ein Geheimnis mit weniger als vier Zeichen, ein kodiertes (etwa
      Base64), geteiltes oder vom Test umgeformtes wird nicht maskiert, ebenso wenig ein Wert in einer Variablen, die
      nicht als geheim markiert ist.</li>
</ul>
<p>
  Der <strong>Assistent</strong> maskiert weiter, bevor etwas das Modell oder die gespeicherte Unterhaltung erreicht: jedes
  Geheimnis der Instanz (alle Umgebungen, Webhook-Signatur-Geheimnisse, Anbieter-Schlüssel, Hosting-Tokens) und
  Zugangsdaten in URLs. Ein Lauf, Trockenlauf oder eine Sitzung, die der Assistent startet, bekommt von der Umgebung
  des Servers nur, was nötig ist (PATH, HOME, Gebietsschema, die Insecure-TLS-Variablen), dazu die Variablen der
  Umgebung (setzen Sie einen Proxy wie <code>HTTPS_PROXY</code> dort: der des Servers wird nicht weitergegeben);
  ein gewöhnlicher Lauf bekommt nie RoboScopes <code>SECRET_KEY</code> oder <code>DATABASE_URL</code>.
</p>`
      }
    ]
  },
  {
    id: 'reports',
    title: 'Reports',
    icon: '\u{1F4CB}',
    subsections: [
      {
        id: 'reports-list',
        title: 'Report-Liste',
        content: `
<p>
  Die Report-Seite zeigt alle verf\u00FCgbaren Testergebnisse in einer
  \u00FCbersichtlichen Tabelle. F\u00FCr jeden Report werden angezeigt:
</p>
<ul>
  <li><strong>Status-Badge</strong> \u2014 Gesamtergebnis (passed/failed)</li>
  <li><strong>Repository & Zielpfad</strong> \u2014 Herkunft des Runs</li>
  <li><strong>Tests bestanden / fehlgeschlagen</strong> \u2014 Numerische Zusammenfassung</li>
  <li><strong>Dauer</strong> \u2014 Gesamtlaufzeit</li>
  <li><strong>Erstellt am</strong> \u2014 Zeitstempel</li>
</ul>
<p>
  Die Liste kann nach Status gefiltert und nach jeder Spalte sortiert werden.
  Ein Klick auf einen Report \u00F6ffnet die Detailansicht.
</p>`
      },
      {
        id: 'reports-detail',
        title: 'Report-Detail',
        content: `
<p>
  Die Detailansicht eines Reports gliedert sich in drei Tabs:
</p>
<h4>Tab 1: Zusammenfassung</h4>
<p>
  KPI-Karten (Gesamttests, bestanden, fehlgeschlagen, Dauer), eine Tabelle der
  fehlgeschlagenen Tests mit Fehlermeldungen und eine Tabelle aller Testergebnisse
  mit Status, Suite, Dauer und Tags. Ein Klick auf einen Testnamen navigiert zur
  <strong>Test-Historie</strong> des jeweiligen Tests.
</p>
<h4>Tab 2: Detailbericht</h4>
<p>
  Eine interaktive Baumansicht der gesamten Testausf\u00FChrung &mdash; \u00E4hnlich wie Robot Frameworks
  <code>log.html</code>, aber direkt in RoboScope integriert. Die <code>output.xml</code> wird
  geparst und als aufklappbare Hierarchie von Suiten, Tests und Keywords dargestellt.
</p>
<p>Funktionen des Detailbericht-Tabs:</p>
<ul>
  <li><strong>Toolbar</strong> &mdash; <em>Alle aufklappen</em> / <em>Alle zuklappen</em> Buttons
      zum schnellen \u00D6ffnen oder Schlie\u00DFen aller Baumknoten, sowie ein <em>Status-Filter</em>
      Dropdown (Alle, Nur bestanden, Nur fehlgeschlagen).</li>
  <li><strong>Suite-Statistiken</strong> &mdash; Jeder Suite-Header zeigt Pass/Fail-Z\u00E4hler
      (z.\u202FB. &#10003; 5 &#10007; 2) neben der Dauer an.</li>
  <li><strong>Keyword-Zeitstempel</strong> &mdash; Keywords zeigen ihre Startzeit im Format
      <code>HH:MM:SS.sss</code> f\u00FCr pr\u00E4zise Zeitanalysen.</li>
  <li><strong>Nachrichten-Log</strong> &mdash; Die Nachrichten jedes Keywords werden mit Zeitstempel,
      Log-Level (INFO, WARN, FAIL, DEBUG) und Nachrichtentext angezeigt, farblich nach Level codiert.</li>
  <li><strong>Inline-Screenshots</strong> &mdash; In Nachrichten eingebettete Robot-Framework-Screenshots
      (z.\u202FB. von SeleniumLibrary) werden inline als Bilder gerendert. Bildquellen werden automatisch
      zum Report-Assets-Endpunkt aufgel\u00F6st.</li>
  <li><strong>Tags & Argumente</strong> &mdash; Test-Tags werden als farbige Chips angezeigt,
      Keyword-Argumente erscheinen beim Aufklappen eines Keyword-Knotens.</li>
  <li><strong>Fehlerhervorhebung</strong> &mdash; Fehlgeschlagene Tests zeigen ihre Fehlermeldung
      in einem rot hervorgehobenen Bereich zur schnellen Identifikation.</li>
</ul>
<h4>Tab 3: HTML Report</h4>
<p>
  Der von Robot Framework generierte HTML-Report wird in einem eingebetteten
  Frame dargestellt, mit einer Toolbar f\u00FCr Navigation (zur\u00FCck zur Zusammenfassung)
  und Neuladen. Dieser enth\u00E4lt die vollst\u00E4ndige interaktive Ansicht mit Suiten-,
  Test- und Keyword-Details.
</p>`,
        tip: 'Nutzen Sie den Detailbericht-Tab f\u00FCr detailliertes Debugging mit Keyword-Zeiten und Screenshots. Der Status-Filter hilft, sich schnell auf Fehlschl\u00E4ge zu konzentrieren.'
      },
      {
        id: 'reports-download',
        title: 'ZIP-Download',
        content: `
<p>
  Jeder Report kann als ZIP-Archiv heruntergeladen werden. Das Archiv enth\u00E4lt:
</p>
<ul>
  <li><code>report.html</code> \u2014 Der HTML-Report</li>
  <li><code>log.html</code> \u2014 Das detaillierte Log</li>
  <li><code>output.xml</code> \u2014 Die maschinenlesbare Ausgabe</li>
  <li>Gegebenenfalls weitere Artefakte (Screenshots etc.)</li>
</ul>
<p>
  Klicken Sie auf den <strong>Download</strong>-Button in der Report-Detail-
  oder der Report-Listen-Ansicht.
</p>
<p>
  Zur Auswertung in einer Tabellenkalkulation oder zur Übergabe an ein Testmanagement-Tool
  gibt es daneben <strong>CSV exportieren</strong> und <strong>JSON exportieren</strong>. Beide enthalten
  eine Zeile pro Test (Suite, Testname, Langname, Status, Dauer, Tags, Start/Ende und Fehlermeldung).
  CSV-Zellen, die mit <code>=</code>, <code>+</code>, <code>-</code> oder <code>@</code> beginnen,
  erhalten ein vorangestelltes Apostroph, damit Tabellenkalkulationen sie nicht als Formel ausführen.
  <strong>JUnit exportieren</strong> lädt <code>report_&lt;id&gt;_xunit.xml</code> herunter, die xUnit-Ausgabe
  von Robot Framework selbst (per <code>rebot</code> konvertiert), die Jenkins, GitLab und Azure DevOps
  in ihren Test-Dashboards anzeigen.
</p>`,
        tip: 'Die ZIP-Datei eignet sich ideal zum Archivieren oder Teilen von Ergebnissen mit Teammitgliedern, die keinen RoboScope-Zugang haben.'
      },
      {
        id: 'reports-delete-all',
        title: 'Reports l\u00F6schen',
        content: `
<p>
  Einen einzelnen Report samt Dateien l\u00F6schen Sie \u00FCber <strong>Report l\u00F6schen</strong> im
  Detailbereich eines Laufs (Seite Ausf\u00FChrung) oder in der Report-Detailansicht. Daf\u00FCr ist die
  Rolle <em>Editor</em> im Repository des Reports n\u00F6tig (hochgeladene Archive: globale Rolle
  <em>Editor</em>). Der zugeh\u00F6rige Lauf bleibt erhalten.
</p>
<p>
  Administratoren k\u00F6nnen \u00FCber den Button <strong>Alle l\u00F6schen</strong>
  s\u00E4mtliche Reports auf einmal entfernen. Vor der L\u00F6schung erscheint ein
  Best\u00E4tigungsdialog.
</p>
<p>
  <strong>Achtung:</strong> Diese Aktion l\u00F6scht alle Report-Dateien und
  Datenbankeintr\u00E4ge unwiderruflich. Laden Sie wichtige Reports vorher als
  ZIP herunter.
</p>
<p>
  <strong>Berechtigung:</strong> Nur Benutzer mit der Rolle <em>Admin</em>
  k\u00F6nnen <strong>Alle l\u00F6schen</strong> ausf\u00FChren.
</p>`
      },
      {
        id: 'ai-failure-analysis',
        title: 'KI-Fehleranalyse',
        content: `
<p>
  Wenn ein Report fehlgeschlagene Tests enth\u00E4lt, wird im Zusammenfassungs-Tab
  unten eine <strong>KI-Fehleranalyse</strong>-Karte angezeigt. Diese Funktion nutzt
  einen konfigurierten LLM-Anbieter, um Testfehler automatisch zu analysieren und
  Ursachen sowie L\u00F6sungsvorschl\u00E4ge zu liefern.
</p>
<h4>Voraussetzungen</h4>
<ul>
  <li>Mindestens ein <strong>KI-Anbieter</strong> muss unter
      <strong>Einstellungen &gt; KI-Anbieter</strong> konfiguriert sein (erfordert Admin-Rolle).</li>
  <li>Der Report muss mindestens einen fehlgeschlagenen Test enthalten.</li>
</ul>
<h4>Verwendung</h4>
<ol>
  <li>Navigieren Sie zu einem Report mit fehlgeschlagenen Tests. Die Analyse-Karte ist an <strong>zwei Stellen</strong> verf\u00FCgbar:
      <ul>
        <li><strong>Reports-Seite</strong> &mdash; Klicken Sie auf einen Report f\u00FCr die Detailansicht.</li>
        <li><strong>Ausf\u00FChrungs-Seite</strong> &mdash; Klicken Sie auf einen abgeschlossenen Run, um das Detail-Panel zu \u00F6ffnen.</li>
      </ul>
  </li>
  <li>Scrollen Sie nach unten zur <strong>KI-Fehleranalyse</strong>-Karte im Zusammenfassungs-Tab.</li>
  <li>Klicken Sie auf <strong>Fehler analysieren</strong>. Die Analyse dauert je nach Anzahl
      der Fehler und LLM-Anbieter typischerweise 10&ndash;30 Sekunden.</li>
  <li>Nach Abschluss wird die Analyse als formatiertes Markdown angezeigt:
      <ul>
        <li><strong>Ursachenanalyse</strong> &mdash; Diagnose pro Fehler</li>
        <li><strong>Mustererkennung</strong> &mdash; gemeinsame Themen \u00FCber Fehler hinweg</li>
        <li><strong>L\u00F6sungsvorschl\u00E4ge</strong> &mdash; konkrete Code- oder Konfigurations\u00E4nderungen</li>
        <li><strong>Priorit\u00E4tsranking</strong> &mdash; CRITICAL / HIGH / MEDIUM / LOW</li>
      </ul>
  </li>
</ol>
<h4>Zust\u00E4nde</h4>
<ul>
  <li><strong>Kein Anbieter</strong> &mdash; Wenn kein KI-Anbieter konfiguriert ist, wird ein
      Hinweis auf die Einstellungsseite angezeigt.</li>
  <li><strong>Laden</strong> &mdash; W\u00E4hrend der LLM-Verarbeitung wird ein Spinner angezeigt.</li>
  <li><strong>Fehler</strong> &mdash; Bei fehlgeschlagener Analyse (z.\u202FB. API-Ratenlimit) wird die
      Fehlermeldung mit einem Wiederholen-Button angezeigt.</li>
  <li><strong>Abgeschlossen</strong> &mdash; Das Analyseergebnis wird mit Token-Z\u00E4hler und einem
      Button zur erneuten Analyse dargestellt.</li>
</ul>
<h4>Ausgabesprache</h4>
<p>
  Die Analyse wird in der <strong>aktuell in der Oberfl\u00E4che gew\u00E4hlten
  Sprache</strong> (EN/DE/FR/ES/ZH) erzeugt &mdash; Flie\u00DFtext, \u00DCberschriften
  und Zusammenfassung werden lokalisiert, w\u00E4hrend Code, Robot-Framework-
  Keywords, Dateipfade und die vorgeschlagenen Patches wortw\u00F6rtlich erhalten
  bleiben, damit sie g\u00FCltig bleiben.
</p>
<h4>Vorgeschlagene Patches &amp; Ein-Klick-Korrektur</h4>
<p>
  Wenn eine Korrektur konkret genug ist, stellt die Analyse sie als
  Unified-Diff-<strong>Patch</strong> unterhalb des Flie\u00DFtexts dar und zeigt
  die betroffene Datei an. F\u00FCr jeden Patch k\u00F6nnen Sie:
</p>
<ul>
  <li><strong>Automatisch beheben</strong> &mdash; wendet den Patch direkt auf
      die Datei im Repository an. Die \u00C4nderung wird <em>kontextbasiert</em>
      angewendet (die Zeilennummern des Diffs sind nur Richtwerte) und wird
      <strong>abgelehnt</strong>, wenn die umgebenden Zeilen nicht mehr zur
      aktuellen Datei passen &mdash; so kann ein veralteter Patch niemals
      stillschweigend einen Test besch\u00E4digen. Pr\u00FCfen Sie zuerst das Diff; das
      Anwenden ist eine explizite Ein-Klick-Aktion.</li>
  <li><strong>Patch kopieren</strong> &mdash; kopiert das Unified-Diff in die
      Zwischenablage zur manuellen Anwendung in Ihrem Editor.</li>
</ul>
<p>
  Die Analyse ist auf die Ausf\u00FChrung beschr\u00E4nkt, f\u00FCr die sie erzeugt wurde:
  Beim \u00D6ffnen eines anderen Runs wird dessen eigene Analyse angezeigt (oder
  noch keine), niemals ein veraltetes Ergebnis eines zuvor betrachteten Runs.
</p>
<p>
  Die Analyse l\u00E4uft als Hintergrund-Job und blockiert keine anderen Operationen.
  Jede Analyse ist ein unabh\u00E4ngiger LLM-Aufruf &mdash; eine erneute Analyse kann
  unterschiedliche Ergebnisse liefern.
</p>
<h4>rf-mcp Wissensanreicherung</h4>
<p>
  Wenn der <strong>rf-mcp-Server</strong> l\u00E4uft (konfiguriert unter Einstellungen &gt; Robot Framework Knowledge),
  wird die Analyse automatisch mit Robot-Framework-Keyword-Dokumentation angereichert.
  Das System extrahiert Keyword-Namen aus Fehlermeldungen (z.\u202FB. \u201ENo keyword with name
  \u2018Click Element\u2019 found\u201C) und schl\u00E4gt deren Dokumentation \u00FCber rf-mcp nach.
  So erh\u00E4lt das LLM genaue Keyword-Signaturen und Nutzungsbeispiele, was zu
  pr\u00E4ziseren L\u00F6sungsvorschl\u00E4gen f\u00FChrt.
</p>`,
        tip: 'Die KI-Analyse funktioniert am besten mit aussagekr\u00E4ftigen Fehlermeldungen. Wenn Ihre Tests eigene Failure-Messages verwenden, kann das LLM spezifischere L\u00F6sungsvorschl\u00E4ge liefern. Aktivieren Sie den rf-mcp-Server f\u00FCr noch bessere Ergebnisse.'
      }
    ]
  },
  {
    id: 'statistics',
    title: 'Statistiken',
    icon: '\u{1F4C8}',
    subsections: [
      {
        id: 'statistics-overview',
        title: '\u00DCbersicht',
        content: `
<p>
  Die Statistik-Seite bietet vertiefte Analysen \u00FCber Ihre Testergebnisse
  hinweg. Sie hilft dabei, Trends zu erkennen, problematische Tests zu
  identifizieren und die Gesamtqualit\u00E4t der Testautomatisierung zu bewerten.
</p>
<p>
  Alle Diagramme und Kennzahlen reagieren auf die gew\u00E4hlten Filter und
  aktualisieren sich dynamisch.
</p>`
      },
      {
        id: 'statistics-filters',
        title: 'Zeitraum- & Repository-Filter',
        content: `
<p>
  Am oberen Rand stehen zwei Filter zur Verf\u00FCgung:
</p>
<h4>Zeitraum-Filter</h4>
<p>
  W\u00E4hlen Sie den Auswertungszeitraum aus folgenden Optionen:
</p>
<ul>
  <li><strong>7 Tage</strong> \u2014 Letzte Woche</li>
  <li><strong>14 Tage</strong> \u2014 Letzte zwei Wochen</li>
  <li><strong>30 Tage</strong> \u2014 Letzter Monat (Standard)</li>
  <li><strong>90 Tage</strong> \u2014 Letztes Quartal</li>
  <li><strong>1 Jahr</strong> \u2014 Letztes Jahr</li>
</ul>
<h4>Repository-Filter</h4>
<p>
  Filtern Sie die Statistiken nach einem bestimmten Repository oder lassen
  Sie <em>Alle Repositories</em> ausgew\u00E4hlt, um aggregierte Daten zu sehen.
</p>`
      },
      {
        id: 'statistics-kpis',
        title: 'KPI-Karten & Erfolgsquote',
        content: `
<p>
  Die KPI-Karten auf der Statistik-Seite zeigen detailliertere Kennzahlen als
  auf dem Dashboard:
</p>
<ul>
  <li><strong>Gesamte Runs</strong> \u2014 Anzahl der Runs im gew\u00E4hlten Zeitraum</li>
  <li><strong>Erfolgsquote</strong> \u2014 Prozentsatz der bestandenen Runs</li>
  <li><strong>\u00D8 Laufzeit</strong> \u2014 Durchschnittliche Ausf\u00FChrungsdauer</li>
  <li><strong>Fehlgeschlagene Tests</strong> \u2014 Gesamtzahl einzigartiger fehlgeschlagener Tests</li>
</ul>
<h4>Erfolgsquote \u00FCber Zeit</h4>
<p>
  Ein Balkendiagramm zeigt die t\u00E4gliche Erfolgsquote f\u00FCr den gew\u00E4hlten
  Zeitraum. Die X-Achse stellt die Daten dar, die Y-Achse den Prozentsatz
  (0\u2013100\u202F%); per Hover \u00FCber einen Balken erscheint der exakte Wert und die
  Anzahl der Runs. Die Achse ist eine durchgehende Zeitleiste: jeder
  Kalendertag im Zeitraum erh\u00E4lt dieselbe Slot-Breite, und Tage ohne
  Ausf\u00FChrungen werden als leere L\u00FCcke (eine schwache Grundlinie, kein
  Balken) dargestellt statt zusammengefasst zu werden \u2014 so spiegelt der
  Abstand zwischen den Balken die tats\u00E4chlich verstrichene Zeit wider und
  macht Regressionen oder Verbesserungen leicht erkennbar.
</p>`
      },
      {
        id: 'statistics-trends',
        title: 'Pass/Fail-Trend',
        content: `
<p>
  Das Pass/Fail-Trend-Diagramm stellt als gestapeltes Balkendiagramm
  die t\u00E4gliche Verteilung von bestandenen und fehlgeschlagenen Runs dar.
</p>
<ul>
  <li><strong>Gr\u00FCne Balken</strong> \u2014 Anzahl bestandener Runs pro Tag</li>
  <li><strong>Rote Balken</strong> \u2014 Anzahl fehlgeschlagener Runs pro Tag</li>
</ul>
<p>
  Dieses Diagramm hilft dabei, Spitzen von Fehlschl\u00E4gen zu identifizieren
  und mit Ereignissen (Deployments, Code-\u00C4nderungen) zu korrelieren.
</p>`
      },
      {
        id: 'statistics-flaky',
        title: 'Flaky-Test-Erkennung',
        content: `
<p>
  Die Flaky-Test-Erkennung identifiziert Tests, die ein instabiles Verhalten
  aufweisen \u2014 also abwechselnd bestehen und fehlschlagen, ohne dass sich der
  Testcode ge\u00E4ndert hat.
</p>
<p>
  Ein Test gilt als <em>flaky</em>, wenn er im gew\u00E4hlten Zeitraum sowohl
  Pass- als auch Fail-Ergebnisse hatte. Die Tabelle zeigt:
</p>
<table>
  <thead>
    <tr><th>Spalte</th><th>Beschreibung</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Testname</strong></td><td>Vollqualifizierter Name des Tests</td></tr>
    <tr><td><strong>Pass-Rate</strong></td><td>Anteil der erfolgreichen L\u00E4ufe</td></tr>
    <tr><td><strong>Wechsel</strong></td><td>Anzahl der Status-Wechsel (Pass \u2192 Fail oder umgekehrt)</td></tr>
    <tr><td><strong>Gesamtl\u00E4ufe</strong></td><td>Anzahl der L\u00E4ufe im Zeitraum</td></tr>
  </tbody>
</table>`,
        tip: 'Flaky Tests untergraben das Vertrauen in die Testautomatisierung. Priorisieren Sie deren Stabilisierung, um verl\u00E4ssliche Ergebnisse zu erhalten.'
      },
      {
        id: 'statistics-refresh',
        title: 'Aktualisieren & Datenaktualit\u00E4t',
        content: `
<p>
  Statistikdaten k\u00F6nnen veralten, wenn neue Testl\u00E4ufe abgeschlossen werden.
  Ein Hinweis-Banner erscheint oben auf der Seite, wenn die Daten seit l\u00E4ngerer
  Zeit nicht aktualisiert wurden.
</p>
<h4>Manuelles Aktualisieren</h4>
<p>
  Klicken Sie auf den <strong>Aktualisieren</strong>-Button, um alle KPI-Karten,
  Diagramme und Tabellen mit den neuesten Daten neu zu laden.
</p>
<h4>\u00DCbersicht & Tiefenanalyse</h4>
<p>
  Die Statistik-Seite ist in zwei Tabs unterteilt:
</p>
<ul>
  <li><strong>\u00DCbersicht</strong> \u2014 KPI-Karten, Erfolgsquoten-Chart, Pass/Fail-Trend und Flaky-Test-Erkennung.</li>
  <li><strong>Tiefenanalyse</strong> \u2014 On-Demand-Analyse von Keyword-Analytik, Testqualit\u00E4t, Wartungsindikatoren und Quellcode-Analyse. W\u00E4hlen Sie KPIs aus und starten Sie eine Analyse f\u00FCr tiefere Einblicke.</li>
</ul>
<h4>Quellcode-Analyse (Neu)</h4>
<p>
  Wenn ein Projekt ausgew\u00E4hlt ist, stehen zwei zus\u00E4tzliche KPIs in der Kategorie <em>Quellcode-Analyse</em> zur Verf\u00FCgung:
</p>
<ul>
  <li><strong>Quellcode-Testanalyse</strong> \u2014 Analysiert Ihre <code>.robot</code>-Quelldateien direkt: Testf\u00E4lle pro Datei, durchschnittliche Zeilen und Keyword-Schritte pro Test, meistverwendete Keywords und Datei\u00FCbersicht.</li>
  <li><strong>Quellcode-Bibliotheksimporte</strong> \u2014 Zeigt, welche Robot-Framework-Bibliotheken in Ihren <code>.robot</code>- und <code>.resource</code>-Dateien importiert werden, wie viele Dateien jede Bibliothek nutzen und deren Verteilung.</li>
</ul>
<p>
  Diese KPIs funktionieren unabh\u00E4ngig von Ausf\u00FChrungsreports \u2014 sie analysieren die Quelldateien auf der Festplatte, sodass Sie Einblicke erhalten, noch bevor Tests ausgef\u00FChrt werden.
</p>
<h4>Bibliotheksverteilung (Korrektur)</h4>
<p>
  Der KPI <em>Bibliotheksverteilung</em> (in der Kategorie Keyword-Analyse) l\u00F6st Bibliotheksnamen f\u00FCr bekannte Robot-Framework-Keywords nun korrekt auf. Zuvor wurden viele Keywords als \u201EUnknown\u201C angezeigt, da die <code>output.xml</code> nicht immer das Library-Attribut enth\u00E4lt. Das System verwendet jetzt ein integriertes Mapping von \u00FCber 500 Keywords zu ihren Bibliotheken (BuiltIn, Collections, SeleniumLibrary, Browser, RequestsLibrary etc.).
</p>`,
        tip: 'Nutzen Sie die Tiefenanalyse, um Keyword-Laufzeiten, Assertion-Dichte und Fehlermuster in Ihren Testsuiten zu untersuchen. W\u00E4hlen Sie ein Projekt, um die Quellcode-Analyse-KPIs zu aktivieren.'
      }
    ]
  },
  // ─── 7.5 Self-Healing & Resilienz ─────────────────────────────────
  {
    id: 'self-healing',
    title: 'Self-Healing & Resilienz',
    icon: '🩹',
    subsections: [
      {
        id: 'self-healing-overview',
        title: 'Wie Self-Healing funktioniert',
        content: `
<p>
  Tests driften. Ein Entwickler benennt <code>id=submit</code> in <code>id=submit-btn</code> um
  oder verpackt einen Button in ein neues <code>&lt;form&gt;</code> &mdash; und jeder Test der
  den alten Locator referenziert, bricht. RoboScopes Self-Healing-Library wiederholt
  fehlgeschlagene Selektoren zur Laufzeit gegen den Live-DOM: der Test besteht, und
  RoboScope protokolliert den Swap zur späteren Überprüfung.
</p>
<h4>Opt-in pro Keyword</h4>
<p>
  Self-Healing ist nicht automatisch. Sie importieren die Library und schreiben die
  gehealte Variante statt des einfachen Browser-Keywords:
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
<h4>Drei Fallback-Stufen, in Reihenfolge</h4>
<ol>
  <li><strong>Sidecar-Lookup</strong> &mdash; wenn die <code>.robot</code>-Datei eine geschwisterliche
  <code>&lt;name&gt;.rbs.json</code> vom Recorder v2 hat, konsultiert RoboScope die
  rangsortierte Kandidatenliste aus der Aufnahme.</li>
  <li><strong>Strategie-Transposition</strong> &mdash; <code>id=submit</code> probiert
  <code>[data-testid=submit]</code>, <code>text=submit</code>, <code>css=input#submit</code>,
  <code>role=button[name="submit"]</code>. Jeder Kandidat wird gegen den Live-DOM via
  <code>Get Element Count</code> verifiziert &mdash; Nicht-Unique / Null-Treffer werden verworfen.</li>
  <li><strong>DOM-Walk-Fingerprint</strong> &mdash; letzte Instanz. Wenn die Aufnahme einen
  Element-Fingerprint gespeichert hat (Tag + ID + Testid + Klassen + Rolle + Text +
  Ahnen-Kette), durchsucht RoboScope die interaktiven Elemente auf der Live-Seite und
  wählt den besten Multi-Signal-Ähnlichkeitstreffer oberhalb eines Konfidenz-Schwellenwerts.</li>
</ol>`,
        tip: 'Self-Healing feuert nur bei selektor-bezogenen Fehlern (Element not found, Locator-Timeout). Assertion-Fehler und andere Fehler werden unverändert weitergereicht — RoboScope weigert sich, eine echte Regression mit einem stillen Swap zu übertünchen.'
      },
      {
        id: 'self-healing-safety',
        title: 'Sicherheitskonzept',
        content: `
<p>
  Zur Laufzeit auf das falsche Element zu klicken ist schlimmer als zu scheitern.
  Jede Heal-Operation durchläuft vier Schutzschichten:
</p>
<ul>
  <li><strong>Budget pro Test</strong> &mdash; standardmäßig maximal drei Heals pro Test. Ein
  Test der mehr als drei Swaps braucht, ist zu weit driftet; RoboScope reicht dann den
  Original-Fehler weiter statt ihn zu übermalen.</li>
  <li><strong>Konfidenz-Schwellenwert</strong> &mdash; jeder Kandidat hat einen
  Qualitäts-Score (<code>testid</code> schlägt <code>aria</code> schlägt <code>text</code>
  schlägt reines XPath). Mutierende Keywords (<code>Heal Click</code>,
  <code>Heal Fill Text</code> usw.) brauchen 0.7+; Read-Only-Proben 0.5+.</li>
  <li><strong>Retry-Budget pro Aufruf</strong> &mdash; eine Alternative, dann Abbruch.</li>
  <li><strong>Suspect-Klassifizierung</strong> &mdash; nach dem Run werden Heals mit dem
  Testresultat aus der <code>output.xml</code> abgeglichen. Bestanden &rarr; <em>bestätigt</em>;
  fehlgeschlagen &rarr; <em>verdächtig</em> (der Swap hat möglicherweise das falsche
  Element getroffen). Nur bestätigte Heals bieten einen Apply-Patch-Button.</li>
</ul>
<h4>Escape-Hatch: der <code>no-heal</code>-Tag</h4>
<p>
  Strikte CI-Läufe können Healing pro Test deaktivieren, indem sie den
  <code>no-heal</code>-Tag setzen. Die <code>Heal *</code>-Keywords delegieren dann ohne
  Retry direkt an das zugrunde liegende Browser-Keyword.
</p>`,
        tip: 'Default-Schwellenwerte, Budgets und der Sidecar-Pfad sind allesamt als Library-Import-Argumente konfigurierbar — kein Monkey-Patching.'
      },
      {
        id: 'self-healing-report',
        title: 'Heal-Report im Run-Detail',
        content: `
<p>
  Jedes erfolgreiche Heal wird an <code>&lt;output_dir&gt;/heal_audit.jsonl</code> angehängt
  &mdash; mit Zeitstempel, Keyword, Original-Selektor, gehealtem Selektor, Konfidenz und
  Quelle. Das Run-Detail-Panel parst diese Datei und rendert eine kompakte Karte
  <strong>Selbstgeheilte Selektoren</strong> pro Run.
</p>
<ul>
  <li><strong>🩹 Bestätigt</strong> &mdash; der Test ist nach dem Heal durchgelaufen. Die
  Karte bietet <em>Patch kopieren</em> und <em>Patch anwenden</em> (nur Editor+).</li>
  <li><strong>⚠️ Verdächtig</strong> &mdash; der Test ist nach dem Heal fehlgeschlagen.
  Der Swap wird protokolliert, aber <em>kein</em> Patch-Button angeboten.</li>
</ul>
<h4>Apply-Patch-Sicherheit</h4>
<p>
  Der Endpoint schreibt den Patch atomar (Temp-Datei + Rename), weist verdächtige /
  out-of-bounds / Viewer-Aufrufe ab, weigert sich zu schreiben wenn die Original-Selektor-Zeile
  in der Zieldatei fehlt oder mehrdeutig ist, und ist idempotent.
</p>`,
      },
      {
        id: 'self-healing-diagnosis',
        title: 'Selektor-Diagnose bei fehlgeschlagenen Runs',
        content: `
<p>
  Nicht jeder Run nutzt <code>RoboScopeHeal</code>. Für fehlgeschlagene Runs die <em>nicht</em>
  geheilt haben (oder trotz Heal gescheitert sind), hilft RoboScope trotzdem: es scannt
  die Run-Ausgabe auf gängige Locator-Fehler-Signaturen und schlägt jede in der
  Aufnahme-Sidecar nach. Eine <strong>Selektor-Diagnose</strong>-Karte zeigt den fehlerhaften
  Selektor und rangsortierte Alternativen &mdash; ein Klick zum Kopieren.
</p>`,
      },
      {
        id: 'self-healing-rate-kpi',
        title: 'Heal-Rate-KPI',
        content: `
<p>
  Healing ist ein vorauslaufender Indikator. Eine steigende Heal-Rate bedeutet, dass die
  Test-Suite gegen die Anwendung driftet. Die Stats-Übersicht macht das Signal via
  <strong>🩹 Selbstgeheilte Selektoren</strong>-Karte sichtbar: Große Zahl für Total-Heals,
  Unterzeile mit Run-Anteil, Badges für bestätigt vs verdächtig, Sparkline über den Zeitraum.
</p>`,
        tip: 'Achten Sie auf die Verdächtig-Spalte. Ein anhaltender Strom von Verdächtigen bedeutet, dass die Heuristiken für Ihre Codebasis falsch sind — bitte ein Issue melden.'
      },
      {
        id: 'flaky-quarantine',
        title: 'Flaky-Test-Quarantäne',
        content: `
<p>
  Ein Test der beim selben Commit mal besteht und mal fehlschlägt, ist <em>flaky</em>.
  RoboScope erkennt diese automatisch in der <strong>Flaky-Tests</strong>-Tabelle auf der
  Statistik-Seite. Mit <strong>Quarantäne</strong> werden solche Tests aktiv übersprungen.
</p>
<h4>Test als quarantänisiert markieren</h4>
<ul>
  <li>Öffnen Sie <strong>Statistik</strong>, scrollen Sie zur Flaky-Tests-Tabelle.</li>
  <li>Editor+-Nutzer sehen einen <strong>Stumm schalten</strong>-Button. Klick → Test wird
  für das Repository als quarantänisiert gespeichert.</li>
  <li>Die Zeile bekommt ein <strong>🔕 In Quarantäne</strong>-Badge und sortiert sich oben ein.</li>
</ul>
<h4>Laufzeit-Effekt</h4>
<p>
  Beim nächsten Run für das Repository registriert RoboScope einen Robot-Framework-Listener,
  der passende Testnamen via <code>BuiltIn().skip()</code> als SKIP markiert &mdash; nicht als FAIL.
  CI-Zusammenfassungen ertrinken nicht mehr in bekanntem Flaky-Rauschen.
</p>`,
        tip: 'Quarantäne ist für existierende Einträge immer aktiv. Aufheben via gleichem Button.'
      },
      {
        id: 'self-healing-ai-patches',
        title: 'KI-generierte Patch-Vorschläge',
        content: `
<p>
  Beim Ausführen von <strong>Fehler analysieren</strong> auf einem Report wird das LLM
  zusätzlich zur Prosa-Analyse gebeten, Unified-Diff-Patches zu liefern, wann immer der Fix
  konkret genug ist. Eine <strong>Patch-Vorschläge</strong>-Sektion erscheint unter der
  Markdown-Analyse mit Diff-Vorschau pro Datei und <em>Patch kopieren</em>-Button.
</p>
<p>
  Diese Patches sind <em>Vorschläge</em> &mdash; werden nie automatisch angewendet. Die
  RoboScope-App verändert Ihr Repository nur, wenn Sie den Diff selbst einfügen oder den
  Apply-Patch-Button für <strong>bestätigte</strong> Laufzeit-Heals nutzen.
</p>`,
        tip: 'Mehrdeutige Fehler (Flaky-Timing, Infrastruktur-Probleme) erzeugen nie einen Patch-Block.'
      },
    ],
  },
  {
    id: 'environments',
    title: 'Umgebungen',
    icon: '\u2699\uFE0F',
    subsections: [
      {
        id: 'environments-overview',
        title: '\u00DCbersicht',
        content: `
<p>
  Unter <strong>Umgebungen</strong> verwalten Sie die Python-Laufzeitumgebungen,
  in denen Ihre Robot-Framework-Tests ausgef\u00FChrt werden. Jede Umgebung ist
  ein isoliertes <em>Virtual Environment</em> (venv) mit eigenen Paketen
  und Umgebungsvariablen.
</p>
<p>
  So k\u00F6nnen Sie verschiedene Projekte mit unterschiedlichen Bibliotheksversionen
  parallel betreiben, ohne dass es zu Konflikten kommt.
</p>`
      },
      {
        id: 'environments-create',
        title: 'Umgebung erstellen',
        content: `
<p>
  Klicken Sie auf <strong>Neue Umgebung</strong> und geben Sie einen
  aussagekr\u00E4ftigen Namen ein (z.\u202FB. <code>projekt-a-rf7</code>).
  RoboScope erstellt daraufhin ein neues Python-venv im konfigurierten
  Verzeichnis (<code>~/.roboscope/venvs/</code>).
</p>
<p>
  Hat ein Projekt noch keine Umgebung, zeigt der Editor <strong>Umgebung automatisch einrichten</strong>: Ein Klick erstellt die Standard-Umgebung mit Robot Framework und den wichtigsten Bibliotheken und ordnet sie dem Projekt zu.
</p>
<p>
  Nach der Erstellung ist das venv sofort verf\u00FCgbar und kann mit Paketen
  best\u00FCckt werden. Robot Framework wird <em>nicht</em> automatisch
  installiert \u2014 f\u00FCgen Sie es bei Bedarf manuell hinzu.
</p>
<p>
  <strong>Berechtigung:</strong> Mindestens <em>Editor</em> erforderlich.
</p>`
      },
      {
        id: 'environments-python-source',
        title: 'Python-Quelle: eigener Interpreter oder importiertes venv',
        content: `
<p>
  Beim Anlegen einer Umgebung legen Sie fest, woher ihr Python kommt:
</p>
<ul>
  <li><strong>Neue virtuelle Umgebung</strong> (Standard): RoboScope erstellt und verwaltet ein
  <code>uv</code>-venv unter <code>VENVS_DIR</code>.</li>
  <li><strong>RoboScopes eigene Python-Umgebung</strong>: Tests laufen mit dem Interpreter, in dem
  RoboScope selbst gestartet wurde. Es wird kein zusätzliches venv angelegt; alle mit RoboScope
  gelieferten Bibliotheken (Robot Framework, Browser, RoboScopeHeal, …) stehen sofort bereit. Hier
  installierte Pakete teilt sich die Umgebung mit RoboScope, daher ist Deinstallieren gesperrt.</li>
  <li><strong>Bestehende virtuelle Umgebung importieren</strong>: RoboScope nutzt ein venv, das auf
  dem Server bereits existiert (der Ordner mit <code>bin/python</code>, unter Windows
  <code>Scripts\\python.exe</code>). Die Python-Version wird automatisch erkannt.</li>
</ul>
<p>
  Die beiden letzten Optionen erfordern die Rolle <strong>Admin</strong>. RoboScope löscht ein
  importiertes venv oder den eigenen Interpreter nie: Beim Löschen der Umgebung wird sie nur aus
  RoboScope entfernt. Die Umgebungskarte zeigt ein Badge <em>RoboScope-Python</em> bzw.
  <em>Importiertes venv</em>.
</p>`
      },
      {
        id: 'environments-packages',
        title: 'Pakete installieren',
        content: `
<p>
  Im Bereich <strong>Pakete</strong> einer Umgebung k\u00F6nnen Sie
  Python-Pakete installieren und verwalten:
</p>
<h4>Beliebte RF-Bibliotheken</h4>
<p>
  Eine vorkuratierte Liste g\u00E4ngiger Robot-Framework-Bibliotheken steht
  zur Schnellinstallation bereit:
</p>
<ul>
  <li><code>robotframework</code> \u2014 Kern-Framework</li>
  <li><code>robotframework-browser</code> \u2014 Browser-Automatisierung (Playwright, erfordert Node.js + <code>rfbrowser init</code>)</li>
  <li><code>robotframework-browser-batteries</code> \u2014 Browser-Automatisierung (Playwright, eigenst\u00E4ndig, kein Node.js n\u00F6tig, empfohlen)</li>
  <li><code>robotframework-seleniumlibrary</code> \u2014 Selenium-basierte Webtests</li>
  <li><code>robotframework-requests</code> \u2014 HTTP/REST-API-Tests</li>
  <li><code>robotframework-datadriver</code> \u2014 Datengetriebene Tests</li>
  <li><code>robotframework-databaselibrary</code> \u2014 Datenbank-Tests</li>
</ul>
<p>
  <strong>Hinweis:</strong> Es kann jeweils nur eine Browser-Library-Variante installiert sein.
  Ein Konflikt wird automatisch erkannt und Sie werden gebeten, die andere Variante zuerst zu deinstallieren.
</p>
<h4>Browser-Library Init-Status</h4>
<p>
  Bei <code>robotframework-browser</code> (Standard) wird der Initialisierungsstatus angezeigt:
  &#x2705; \u201EBrowser initialisiert\u201C oder &#x26A0;&#xFE0F; \u201Erfbrowser init erforderlich\u201C mit einem Button zum manuellen Ausl\u00F6sen.
  Die <code>batteries</code>-Variante zeigt immer &#x2705;, da sie eigenst\u00E4ndig ist.
</p>
<h4>PyPI-Suche</h4>
<p>
  \u00DCber das Suchfeld k\u00F6nnen Sie beliebige Pakete aus dem Python Package
  Index (PyPI) suchen und installieren. Geben Sie den Paketnamen ein,
  w\u00E4hlen Sie die gew\u00FCnschte Version und klicken Sie auf
  <strong>Installieren</strong>.
</p>`,
        tip: 'Installieren Sie immer eine konkrete Version (z. B. robotframework==7.1), um reproduzierbare Testergebnisse sicherzustellen.'
      },
      {
        id: 'environments-variables',
        title: 'Umgebungsvariablen',
        content: `
<p>
  Jede Umgebung kann mit eigenen Umgebungsvariablen konfiguriert werden.
  Diese werden beim Starten eines Runs an den Robot-Framework-Prozess
  \u00FCbergeben.
</p>
<p>
  Typische Anwendungsf\u00E4lle:
</p>
<ul>
  <li><code>BROWSER</code> \u2014 Standard-Browser f\u00FCr Webtests (z.\u202FB. <code>chromium</code>, <code>firefox</code>)</li>
  <li><code>BASE_URL</code> \u2014 Basis-URL der zu testenden Anwendung</li>
  <li><code>API_KEY</code> \u2014 Authentifizierungs-Token f\u00FCr API-Tests</li>
  <li><code>HEADLESS</code> \u2014 Ob der Browser im Headless-Modus laufen soll</li>
</ul>
<p>
  Verwaltet werden die Variablen auf der Seite <strong>Umgebungen</strong>: Umgebung aufklappen
  und den Abschnitt <strong>Variablen</strong> nutzen (ab Rolle Editor). Mit
  <strong>Variable hinzuf\u00FCgen</strong> legen Sie einen Eintrag an, mit
  <strong>Bearbeiten</strong> \u00E4ndern und mit <strong>L\u00F6schen</strong> entfernen Sie ihn.
  Namen m\u00FCssen g\u00FCltige Umgebungsvariablen-Namen sein (Buchstaben, Ziffern, Unterstriche).
  Namen, die die Python-Umgebung brechen oder fremden Code laden w\u00FCrden \u2014 etwa
  <code>PATH</code>, <code>VIRTUAL_ENV</code>, <code>PYTHONPATH</code>, <code>PYTHONHOME</code>,
  <code>LD_PRELOAD</code> oder <code>DYLD_*</code> \u2014 werden abgelehnt.
</p>
<p>
  Jeder Run mit dieser Umgebung erh\u00E4lt die Variablen als Prozess-Umgebungsvariablen \u2014 lokal
  wie im Docker-Container. In einer Suite lesen Sie sie als <code>%{BASE_URL}</code>, z.\u202FB.
  <code>Should Be Equal    %{BASE_URL}    https://staging</code>. Hat eine Run-Variable
  (<code>ROBOT_&lt;Name&gt;</code> in Docker) denselben Namen, gewinnt die Run-Variable.
  Der Flow-Editor prüft jedes <code>%{NAME}</code> gegen die Umgebung des Repositorys (seine
  eigene, sonst die Standard-Umgebung) und markiert nicht definierte Namen orange — nur eine
  Warnung, denn die Server-Umgebung kann sie dennoch bereitstellen.
</p>
<p>
  Markieren Sie eine Variable als <strong>Geheim</strong>, um sie verschl\u00FCsselt zu speichern.
  Geheime Werte werden nie wieder angezeigt; beim Bearbeiten ein leeres Feld lassen, um den
  gespeicherten Wert zu behalten. Entschl\u00FCsselt wird erst beim Start eines Runs.
</p>`
      },
      {
        id: 'environments-docker-build',
        title: 'Docker-Build & Image-Aktualit\u00E4t',
        content: `
<h4>Docker-Build-Terminal</h4>
<p>
  Beim Erstellen eines Docker-Images f\u00FCr eine Umgebung streamt RoboScope die Build-Ausgabe
  live in eine <strong>Terminal-Komponente</strong> in der Oberfl\u00E4che. Das Terminal zeigt einen
  pulsierenden Punkt w\u00E4hrend aktiver Builds, scrollt automatisch mit und kann \u00FCber einen
  Ein-/Ausblenden-Schalter minimiert werden.
</p>
<h4>Image-Aktualit\u00E4tserkennung</h4>
<p>
  Nach der Installation oder Entfernung von Paketen kann das Docker-Image veraltet sein.
  RoboScope verfolgt, wann Pakete zuletzt ge\u00E4ndert (<code>packages_changed_at</code>) und
  wann das Image zuletzt gebaut wurde (<code>docker_image_built_at</code>). Wenn sich Pakete
  seit dem letzten Build ge\u00E4ndert haben, erscheint ein <strong>gelbes Warnbanner</strong>
  in den Ausf\u00FChrungs- und Explorer-Ansichten mit der Aufforderung, das Image neu zu bauen.
</p>
<p>
  Klicken Sie auf <strong>Neu bauen</strong>, um einen neuen Docker-Build zu starten.
</p>
<h4>Browser-Library-Initialisierung</h4>
<p>
  Bei Verwendung von <code>robotframework-browser</code> pr\u00FCft RoboScope automatisch, ob
  die <code>node_modules</code> der Browser-Library nach der Installation korrekt initialisiert
  sind. Falls eine Initialisierung n\u00F6tig ist, zeigt die Oberfl\u00E4che den Status
  <strong>Initialisierung</strong> an, und eine Vorab-Pr\u00FCfung stellt sicher, dass die
  Browser-Library vor der Testausf\u00FChrung bereit ist.
</p>
<h4>Eigenes Dockerfile &amp; eigenes Image</h4>
<p>
  Öffne im Docker-Bereich <strong>Dockerfile (ansehen / bearbeiten)</strong>, um das generierte
  Dockerfile zu ändern, oder lade mit <strong>Datei importieren…</strong> dein eigenes (gespeichert
  wird es erst mit <strong>Dockerfile speichern</strong>). Ein gespeichertes Dockerfile ersetzt das
  generierte bei allen folgenden Builds und wird mit dem Badge <strong>Angepasstes Dockerfile</strong>
  markiert; <strong>Auf generiertes zurücksetzen</strong> kehrt zum paketbasierten Dockerfile zurück.
  Mit gespeichertem Dockerfile braucht ein Build keine Pakete in der Umgebung. Die Datei muss mit einer
  <code>FROM</code>-Anweisung beginnen (davor sind nur <code>ARG</code>-Zeilen erlaubt) und ist auf 100 KB begrenzt.
</p>
<p>
  Unter <strong>Eigenes Image verwenden</strong> kannst du eine bestehende Image-Referenz eintragen
  (z. B. <code>registry.example.com/team/rf-image:1.0</code>). Sie wird als <strong>Eigenes Image</strong>
  markiert, gilt nie als veraltet und wird beim ersten Lauf gepullt, falls sie lokal fehlt. Ein erneuter
  RoboScope-Build (oder <strong>Zurück zum von RoboScope gebauten Image</strong>) schaltet wieder auf ein
  verwaltetes Image um.
</p>
<p>
  <strong>Vertrag für eigene Images und Dockerfiles:</strong> Der Container wird mit dem Befehl
  <code>python -m robot --outputdir /output …</code> gestartet, mit dem Arbeitsverzeichnis
  <code>/workspace</code> (dein Repository, schreibgeschützt eingebunden) und <code>/output</code>
  (beschreibbar, für die Ergebnisse). Das Image muss daher ein <code>python</code> im <code>PATH</code>
  mit installiertem <code>robotframework</code> bereitstellen, dazu alle Bibliotheken, die deine Tests
  importieren. Setze keinen <code>ENTRYPOINT</code>, der den Befehl verschluckt. Dockerfile speichern und
  Image wählen erfordern dieselbe Berechtigung wie ein Build und sind bei deaktivierter Paketverwaltung
  nicht verfügbar.
</p>`
      },
      {
        id: 'environments-clone-delete',
        title: 'Klonen & L\u00F6schen',
        content: `
<p>
  Bestehende Umgebungen k\u00F6nnen geklont werden, um schnell Varianten zu
  erstellen:
</p>
<ul>
  <li><strong>Klonen</strong> \u2014 Erstellt eine Kopie der Umgebung mit allen installierten Paketen und Variablen. Das neue venv erh\u00E4lt einen eigenen Namen.</li>
  <li><strong>L\u00F6schen</strong> \u2014 Entfernt die Umgebung inklusive aller Pakete und Variablen. Dieser Vorgang kann nicht r\u00FCckg\u00E4ngig gemacht werden.</li>
</ul>
<p>
  Bevor eine Umgebung gel\u00F6scht wird, pr\u00FCfen Sie, ob noch Repositories
  oder Runs auf sie verweisen. Andernfalls k\u00F6nnte es bei zuk\u00FCnftigen
  Ausf\u00FChrungen zu Fehlern kommen.
</p>`,
        tip: 'Klonen eignet sich hervorragend, um eine stabile Umgebung zu sichern, bevor Sie Paket-Updates testen.'
      }
    ]
  },
  {
    id: 'settings',
    title: 'Einstellungen',
    icon: '\u{1F527}',
    subsections: [
      {
        id: 'settings-overview',
        title: '\u00DCbersicht',
        content: `
<p>
  Der Bereich <strong>Einstellungen</strong> ist ausschlie\u00DFlich f\u00FCr
  Administratoren zug\u00E4nglich und dient der Verwaltung von Benutzern und
  Systemkonfigurationen.
</p>
<p>
  In der Navigation wird der Men\u00FCpunkt nur angezeigt, wenn der angemeldete
  Benutzer die Rolle <em>Admin</em> besitzt.
</p>
<h4>Wie Einstellungen angezeigt werden</h4>
<p>
  Die Reiter <strong>Allgemein</strong> und <strong>KI &amp; Assistent</strong> gruppieren die Einstellungen nach
  Thema: Zuerst kommt jeweils der Funktionsschalter, darunter, was von ihm abhängt (wer ihn nutzen darf, seine
  Grenzen); die Schalter, die Code in Läufe laden, stehen zuletzt. Jede Einstellung hat einen Namen und eine kurze
  Beschreibung; ihr technischer Schlüssel (zum Beispiel <code>features.assistant</code>) steht klein darunter, weil
  die API und diese Dokumentation ihn verwenden. Ein Funktionsschalter nennt außerdem seine Umgebungsvariable (zum
  Beispiel <code>ROBOSCOPE_FEATURE_ASSISTANT</code>); ein so gesetzter Schalter lässt sich hier nicht ändern.
  Einstellungen <em>Wer … darf</em> sind Rollenauswahlen.
</p>`
      },
      {
        id: 'settings-user-management',
        title: 'Benutzerverwaltung',
        content: `
<p>
  Die Benutzertabelle zeigt alle registrierten Konten mit folgenden Angaben:
</p>
<ul>
  <li><strong>Name</strong> \u2014 Anzeigename des Benutzers</li>
  <li><strong>E-Mail</strong> \u2014 Login-Adresse</li>
  <li><strong>Rolle</strong> \u2014 Zugewiesene Berechtigungsstufe</li>
  <li><strong>Status</strong> \u2014 Aktiv oder deaktiviert</li>
  <li><strong>Erstellt am</strong> \u2014 Registrierungsdatum</li>
</ul>
<h4>Neuen Benutzer erstellen</h4>
<p>
  Klicken Sie auf <strong>Benutzer hinzuf\u00FCgen</strong> und f\u00FCllen Sie
  das Formular aus:
</p>
<ol>
  <li><strong>Name</strong> \u2014 Vor- und Nachname</li>
  <li><strong>E-Mail</strong> \u2014 Muss eindeutig sein</li>
  <li><strong>Passwort</strong> \u2014 Mindestens 6 Zeichen</li>
  <li><strong>Rolle</strong> \u2014 Viewer, Runner, Editor oder Admin</li>
</ol>`
      },
      {
        id: 'settings-roles',
        title: 'Rollenzuweisung',
        content: `
<p>
  Die Rolle eines Benutzers kann jederzeit \u00FCber das Bearbeiten-Formular
  ge\u00E4ndert werden:
</p>
<ol>
  <li>Klicken Sie auf das <strong>Bearbeiten</strong>-Symbol neben dem Benutzer</li>
  <li>W\u00E4hlen Sie die neue Rolle aus dem Dropdown</li>
  <li>Speichern Sie die \u00C4nderung</li>
</ol>
<p>
  Die neue Rolle wird sofort wirksam. Beim n\u00E4chsten API-Aufruf des
  betroffenen Benutzers wird das aktualisierte Rechte-Set gepr\u00FCft.
</p>
<p>
  <strong>Hinweis:</strong> Ein Admin kann sich selbst nicht herabstufen.
  Es muss immer mindestens ein aktiver Administrator im System verbleiben.
</p>`
      },
      {
        id: 'settings-activate-deactivate',
        title: 'Benutzer aktivieren & deaktivieren',
        content: `
<p>
  Anstatt Benutzer zu l\u00F6schen, k\u00F6nnen sie deaktiviert werden. Deaktivierte
  Benutzer:
</p>
<ul>
  <li>K\u00F6nnen sich nicht mehr anmelden</li>
  <li>Behalten ihre historischen Daten (Runs, Reports)</li>
  <li>K\u00F6nnen jederzeit wieder aktiviert werden</li>
</ul>
<p>
  Schalten Sie den Status-Toggle in der Benutzertabelle um, um einen
  Benutzer zu aktivieren oder zu deaktivieren.
</p>`,
        tip: 'Deaktivieren statt L\u00F6schen ist empfehlenswert, da so die Nachvollziehbarkeit gewahrt bleibt (z. B. wer welchen Run gestartet hat).'
      },
      {
        id: 'settings-delete-user',
        title: 'Benutzer l\u00F6schen',
        content: `
<p>
  Falls ein Benutzerkonto vollst\u00E4ndig entfernt werden soll, klicken Sie
  auf das <strong>L\u00F6schen</strong>-Symbol und best\u00E4tigen Sie den Vorgang.
</p>
<p>
  Beachten Sie:
</p>
<ul>
  <li>Das L\u00F6schen ist <strong>unwiderruflich</strong></li>
  <li>Referenzen in bestehenden Runs und Reports bleiben als verwaiste Eintr\u00E4ge erhalten</li>
  <li>Der aktuell angemeldete Benutzer kann nicht gel\u00F6scht werden</li>
  <li>Der letzte verbleibende Admin kann nicht gel\u00F6scht werden</li>
</ul>`
      },
      {
        id: 'settings-password-reset',
        title: 'Passwort zur\u00FCcksetzen',
        content: `
<p>
  Administratoren k\u00F6nnen das Passwort eines Benutzers direkt \u00FCber die
  Benutzerverwaltung zur\u00FCcksetzen:
</p>
<ol>
  <li>Navigieren Sie zu <strong>Einstellungen \u2192 Benutzer</strong>.</li>
  <li>Klicken Sie auf den Button <strong>Passwort zur\u00FCcksetzen</strong> in der entsprechenden Zeile.</li>
  <li>Geben Sie das neue Passwort ein (mindestens 6 Zeichen).</li>
  <li>Klicken Sie auf <strong>Passwort setzen</strong>.</li>
</ol>
<p>
  Die \u00C4nderung wird sofort wirksam. Bestehende Sitzungen des Benutzers
  bleiben aktiv, aber beim n\u00E4chsten Login wird das neue Passwort ben\u00F6tigt.
</p>`,
        tip: 'Kommunizieren Sie das neue Passwort auf einem sicheren Kanal an den Benutzer.'
      },
      {
        id: 'api-tokens',
        title: 'API-Tokens',
        content: `
<p>
  Der Tab <strong>API-Tokens</strong> in den Einstellungen erm\u00F6glicht Administratoren, Tokens f\u00FCr
  CI/CD-Pipelines und Service-Accounts zu erstellen. Tokens bieten programmatischen Zugriff auf
  die RoboScope-API ohne interaktive Anmeldung.
</p>
<h4>Token erstellen</h4>
<ol>
  <li>Navigieren Sie zu <strong>Einstellungen &gt; API-Tokens</strong>.</li>
  <li>Klicken Sie auf <strong>Token erstellen</strong>.</li>
  <li>Geben Sie einen <strong>Namen</strong> ein (z.\u00A0B. \u201EJenkins Pipeline\u201C).</li>
  <li>W\u00E4hlen Sie eine <strong>Rolle</strong> &mdash; entweder <em>Runner</em> (kann Runs ausl\u00F6sen) oder <em>Editor</em> (kann zus\u00E4tzlich Dateien und Einstellungen \u00E4ndern).</li>
  <li>Optional: Legen Sie ein <strong>Ablaufdatum</strong> fest. Tokens ohne Ablaufdatum bleiben g\u00FCltig, bis sie widerrufen werden.</li>
  <li>Klicken Sie auf <strong>Erstellen</strong>. Das Token wird einmalig angezeigt &mdash; kopieren Sie es sofort.</li>
</ol>
<h4>Token verwenden</h4>
<p>
  F\u00FCgen Sie das Token im <code>Authorization</code>-Header Ihrer HTTP-Anfragen ein:
</p>
<p><code>Authorization: Bearer rbs_...</code></p>
<p>
  Alle Tokens verwenden das Pr\u00E4fix <code>rbs_</code> zur einfachen Identifikation. Der Token-Wert
  wird als SHA-256-Hash in der Datenbank gespeichert &mdash; er kann nach der Erstellung nicht wiederhergestellt werden.
</p>
<h4>Token widerrufen</h4>
<p>
  Klicken Sie auf den <strong>Widerrufen</strong>-Button neben einem Token, um es sofort
  ung\u00FCltig zu machen. Widerrufene Tokens k\u00F6nnen nicht wiederhergestellt werden.
</p>`,
        tip: 'Verwenden Sie kurzlebige Tokens mit Ablaufdatum f\u00FCr CI/CD-Pipelines, um das Sicherheitsrisiko zu minimieren. Erstellen Sie separate Tokens f\u00FCr jede Pipeline oder jeden Dienst.'
      },
      {
        id: 'outbound-webhooks',
        title: 'Ausgehende Webhooks',
        content: `
<p>
  Der Tab <strong>Webhooks</strong> in den Einstellungen erm\u00F6glicht die Konfiguration
  ausgehender HTTP-Benachrichtigungen, die bei Testlauf-Ereignissen gesendet werden.
  Dies ist n\u00FCtzlich f\u00FCr die Integration mit Chat-Tools (Slack, Teams),
  \u00DCberwachungssystemen oder eigenen Dashboards.
</p>
<h4>Webhook erstellen</h4>
<ol>
  <li>Navigieren Sie zu <strong>Einstellungen &gt; Webhooks</strong>.</li>
  <li>Klicken Sie auf <strong>Webhook hinzuf\u00FCgen</strong>.</li>
  <li>Geben Sie die <strong>Ziel-URL</strong> ein (f\u00FCr Produktion sollte HTTPS verwendet werden).</li>
  <li>Geben Sie optional ein <strong>Secret</strong> f\u00FCr die HMAC-SHA256-Signierung ein.</li>
  <li>W\u00E4hlen Sie die <strong>Ereignisse</strong> aus, die Sie abonnieren m\u00F6chten:
    <code>run.started</code>, <code>run.passed</code>, <code>run.failed</code>,
    <code>run.error</code>, <code>run.cancelled</code>, <code>run.timeout</code>, <code>repair.finished</code>.
  </li>
  <li>Klicken Sie auf <strong>Speichern</strong>.</li>
</ol>
<h4>Payload-Signaturen</h4>
<p>
  Wenn ein Secret konfiguriert ist, enth\u00E4lt jede Zustellung einen
  <code>X-RoboScope-Signature</code>-Header mit einer HMAC-SHA256-Signatur des Request-Bodys.
  Verifizieren Sie diese Signatur auf der Empf\u00E4ngerseite, um sicherzustellen, dass die
  Nachricht von RoboScope stammt und nicht manipuliert wurde.
</p>
<h4>Zustellungsprotokoll &amp; Wiederholungen</h4>
<p>
  RoboScope f\u00FChrt ein Zustellungsprotokoll f\u00FCr jeden Webhook mit Statuscodes, Zeitstempeln
  und Antwort-Bodies. Fehlgeschlagene Zustellungen werden bis zu 3-mal mit exponentiellem
  Backoff wiederholt. Nutzen Sie den <strong>Test-Ping</strong>-Button, um die Konnektivit\u00E4t
  zu \u00FCberpr\u00FCfen, bevor Sie sich auf den Webhook verlassen.
</p>`,
        tip: 'Verwenden Sie den Test-Ping-Button nach dem Erstellen eines Webhooks, um zu \u00FCberpr\u00FCfen, ob Ihr Endpunkt Payloads korrekt empf\u00E4ngt.'
      },
      {
        id: 'git-webhook-trigger',
        title: 'Git-Webhook-Trigger',
        content: `
<p>
  RoboScope kann automatisch Testl\u00E4ufe ausl\u00F6sen, wenn Code in ein Git-Repository gepusht wird.
  Der Tab <strong>Webhooks</strong> in den Einstellungen zeigt eine <strong>Eingangs-Webhook-URL</strong>
  an, die Sie in Ihren GitHub- oder GitLab-Repository-Einstellungen konfigurieren k\u00F6nnen.
</p>
<h4>Einrichtung</h4>
<ol>
  <li>Kopieren Sie die Eingangs-Webhook-URL aus <strong>Einstellungen &gt; Webhooks</strong>.</li>
  <li>Gehen Sie in Ihrer Git-Hosting-Plattform (GitHub oder GitLab) zu den Webhook-Einstellungen Ihres Repositories.</li>
  <li>F\u00FCgen Sie die RoboScope-URL als neuen Webhook hinzu.</li>
  <li>W\u00E4hlen Sie <strong>Push-Events</strong> als Ausl\u00F6ser.</li>
  <li>Speichern Sie die Webhook-Konfiguration.</li>
</ol>
<h4>Funktionsweise</h4>
<p>
  Wenn ein Push-Event empfangen wird, gleicht RoboScope die eingehende <code>git_url</code>
  mit konfigurierten Projekten ab (mit oder ohne <code>.git</code>-Suffix). Der Branch-Name
  wird aus der <code>refs/heads/...</code>-Referenz extrahiert und automatisch ein
  <code>ExecutionRun</code> f\u00FCr das passende Projekt auf dem gepushten Branch erstellt.
</p>`,
        tip: 'Stellen Sie sicher, dass Ihre RoboScope-Instanz von Ihrer Git-Hosting-Plattform erreichbar ist. F\u00FCr GitHub muss die Webhook-URL \u00F6ffentlich zug\u00E4nglich sein.'
      },
      {
        id: 'audit-log',
        title: 'Audit-Log',
        content: `
<p>
  Der Tab <strong>Audit-Log</strong> in den Einstellungen bietet eine umfassende Aufzeichnung
  aller Schreiboperationen (POST, PUT, PATCH, DELETE), die in RoboScope durchgef\u00FChrt wurden.
  Dies ist essenziell f\u00FCr Compliance, Sicherheits\u00FCberwachung und Fehlersuche.
</p>
<h4>Was wird protokolliert</h4>
<p>
  Jeder Audit-Log-Eintrag erfasst:
</p>
<ul>
  <li><strong>Zeitstempel</strong> &mdash; Wann die Aktion stattfand.</li>
  <li><strong>Benutzer</strong> &mdash; Wer die Aktion ausgef\u00FChrt hat (Benutzername).</li>
  <li><strong>Aktion</strong> &mdash; Die HTTP-Methode und der Endpunkt (z.\u00A0B. POST /runs).</li>
  <li><strong>Ressource</strong> &mdash; Typ und ID der betroffenen Ressource.</li>
  <li><strong>IP-Adresse</strong> &mdash; Die Client-IP-Adresse.</li>
  <li><strong>Details</strong> &mdash; Zus\u00E4tzlicher Kontext als JSON (z.\u00A0B. ge\u00E4nderte Felder).</li>
</ul>
<h4>Filtern &amp; Export</h4>
<p>
  Verwenden Sie die Filteroptionen, um Eintr\u00E4ge nach Aktionstyp, Ressourcentyp oder Benutzer
  einzugrenzen. Die paginierte Tabelle unterst\u00FCtzt die Navigation durch gro\u00DFe Log-Mengen.
  Klicken Sie auf <strong>CSV exportieren</strong>, um die gefilterten Eintr\u00E4ge f\u00FCr externe
  Analyse oder Archivierung herunterzuladen.
</p>
<h4>Aufbewahrungsrichtlinien</h4>
<p>
  Ein Hintergrund-Scheduler l\u00E4uft alle 24 Stunden, um Aufbewahrungsrichtlinien durchzusetzen.
  Reports und Runs, die \u00E4lter als die konfigurierte <code>report_retention_days</code>-Einstellung
  sind, werden automatisch gel\u00F6scht. Administratoren k\u00F6nnen die Aufbewahrungsdurchsetzung
  auch manuell \u00FCber <strong>Einstellungen &gt; Audit-Log &gt; Aufbewahrung ausf\u00FChren</strong> ausl\u00F6sen.
</p>`,
        tip: 'Exportieren Sie Audit-Logs regelm\u00E4\u00DFig f\u00FCr Compliance-Zwecke. Der CSV-Export enth\u00E4lt alle Felder und ber\u00FCcksichtigt aktive Filter.'
      },
      {
        id: 'secrets-encryption',
        title: 'Secrets-Verschl\u00FCsselung',
        content: `
<p>
  Umgebungsvariablen k\u00F6nnen als <strong>Secret</strong> markiert werden, um sensible Werte
  wie API-Schl\u00FCssel, Passw\u00F6rter und Tokens zu sch\u00FCtzen. Secret-Variablen werden im
  Ruhezustand mit Fernet-symmetrischer Verschl\u00FCsselung verschl\u00FCsselt, abgeleitet vom
  <code>SECRET_KEY</code> der Anwendung.
</p>
<h4>Variable als Secret markieren</h4>
<ol>
  <li>Navigieren Sie zu <strong>Umgebungen</strong> und w\u00E4hlen Sie eine Umgebung aus.</li>
  <li>Im Abschnitt <strong>Variablen</strong> f\u00FCgen Sie eine Variable hinzu oder bearbeiten eine bestehende.</li>
  <li>Aktivieren Sie den <strong>Secret</strong>-Schalter, um die Verschl\u00FCsselung zu aktivieren.</li>
  <li>Speichern Sie die Variable. Der Wert wird sofort verschl\u00FCsselt.</li>
</ol>
<h4>Funktionsweise</h4>
<ul>
  <li>Secret-Werte werden als verschl\u00FCsselter Chiffretext in der Datenbank gespeichert.</li>
  <li>Die Oberfl\u00E4che zeigt Secret-Werte als <code>********</code> an &mdash; sie k\u00F6nnen nicht zur\u00FCckgelesen werden.</li>
  <li>Werte werden nur zur Testausf\u00FChrungszeit entschl\u00FCsselt, wenn sie in die Umgebung des Test-Runners injiziert werden.</li>
  <li>Legacy-Klartext-Secrets (erstellt vor Aktivierung der Verschl\u00FCsselung) funktionieren weiterhin durch Graceful Fallback.</li>
</ul>`,
        tip: 'Verwenden Sie in Produktion immer einen starken, einzigartigen SECRET_KEY. Wenn der SECRET_KEY ge\u00E4ndert wird, werden zuvor verschl\u00FCsselte Secrets unlesbar.'
      },
      {
        id: 'insecure-tls',
        title: 'Firmennetzwerke &amp; selbstsignierte Zertifikate',
        content: `
<p>
  Hinter einem Firmen-Proxy, der HTTPS mit einer eigenen Zertifizierungsstelle aufbricht, schlagen
  Paketinstallationen, <code>rfbrowser init</code>, Git-Synchronisationen und PyPI-Abfragen mit
  <em>certificate verify failed</em> / <em>self-signed certificate in certificate chain</em> fehl.
</p>
<h4>Bevorzugt: der Firmen-CA vertrauen</h4>
<p>
  Verweisen Sie vor dem Start von RoboScope auf Ihr CA-Bundle: <code>SSL_CERT_FILE</code> (uv, Python),
  <code>NODE_EXTRA_CA_CERTS</code> (Node.js / Playwright-Download) und <code>GIT_SSL_CAINFO</code> (Git).
</p>
<h4>Notausgang: Vertrauenskette ignorieren</h4>
<p>
  Setzen Sie <code>INSECURE_TLS=true</code> in der <code>.env</code> und starten Sie neu. RoboScope
  schaltet dann die Zertifikatsprüfung für alle Verbindungen ab: uv (venv-Erstellung, Paketinstallation),
  npm und den Playwright-Browser-Download bei <code>rfbrowser init</code>, Git clone/pull/push,
  PyPI-Paketsuche, KI-Anbieter, Webhooks, SSO-Identity-Provider, Docker-Image-Builds und den
  Recorder-Browser. Beim Start wird eine Warnung protokolliert.
</p>`,
        tip: 'INSECURE_TLS deaktiviert jede Zertifikatsprüfung — ein Man-in-the-Middle kann den gesamten Verkehr mitlesen und verändern. Nur in vertrauenswürdigen Netzwerken und auf eigene Gefahr verwenden.'
      },
      {
        id: 'identity-providers',
        title: 'Identity Provider (SSO)',
        content: `
<p>
  RoboScope unterstützt <strong>Single Sign-On (SSO)</strong> über OpenID Connect (OIDC).
  Sobald ein Identity Provider konfiguriert und aktiviert ist, erscheint auf der
  Login-Seite ein entsprechender <strong>Anmelden mit &hellip;</strong>-Button und
  Ihre Nutzer benötigen kein separates RoboScope-Passwort mehr.
</p>
<p>
  Unterstützte Provider-Typen:
</p>
<ul>
  <li><strong>Azure AD / Microsoft Entra ID</strong></li>
  <li><strong>Google Workspace</strong></li>
  <li><strong>GitHub</strong></li>
  <li><strong>Generisch (OIDC)</strong> &mdash; jeder standardkonforme OIDC-Issuer
      (Okta, Keycloak, Auth0, Authentik, &hellip;)</li>
</ul>

<h4>1. Anwendung beim IdP vorbereiten</h4>
<p>
  Registrieren Sie in der Admin-Konsole Ihres IdPs eine neue Webanwendung und
  notieren Sie sich <strong>Client ID</strong> und <strong>Client Secret</strong>.
  Setzen Sie die <strong>Redirect-URI</strong> auf:
</p>
<p><code>https://&lt;ihr-roboscope-host&gt;/auth/sso/callback</code></p>
<p>
  RoboScope zeigt die exakte URL im Konfigurationsformular an (mit Kopier-Button).
  Die Anwendung muss mindestens die Scopes <code>openid profile email</code>
  anfordern dürfen. Für die gruppenbasierte Team-Zuordnung aktivieren Sie
  zusätzlich den <strong>groups</strong>-Claim
  (Azure AD: <em>Tokenkonfiguration</em> &rarr; <em>groups</em>-Claim hinzufügen;
  Keycloak: <em>group membership</em>-Mapper anlegen).
</p>

<h4>2. Provider in RoboScope anlegen</h4>
<ol>
  <li>Öffnen Sie <strong>Admin &gt; Identity Provider</strong> in der Sidebar.</li>
  <li>Klicken Sie auf <strong>Provider hinzufügen</strong>.</li>
  <li>Füllen Sie das Formular aus:
    <ul>
      <li><strong>Name</strong> &mdash; Beschriftung des Login-Buttons (z.&nbsp;B. &bdquo;Firmen-SSO&ldquo;).</li>
      <li><strong>Provider-Typ</strong> &mdash; einer der vier Typen oben.</li>
      <li><strong>Issuer-URL</strong> &mdash; die OIDC-Issuer-/Discovery-Basis-URL.
          Beispiele:
        <ul>
          <li>Azure AD: <code>https://login.microsoftonline.com/&lt;tenant-id&gt;/v2.0</code></li>
          <li>Google: <code>https://accounts.google.com</code></li>
          <li>GitHub: <code>https://token.actions.githubusercontent.com</code> oder Ihr OIDC-Proxy</li>
          <li>Generisch: die URL, unter der <code>/.well-known/openid-configuration</code> bereitgestellt wird</li>
        </ul>
      </li>
      <li><strong>Client ID</strong> &mdash; aus der IdP-Anwendung.</li>
      <li><strong>Client Secret</strong> &mdash; aus der IdP-Anwendung. Wird verschlüsselt gespeichert (Fernet).</li>
      <li><strong>Scopes</strong> &mdash; Standard <code>openid profile email</code>; weitere (z.&nbsp;B. <code>groups</code>, <code>offline_access</code>) als Chips hinzufügen.</li>
      <li><strong>Group-Claim-Name</strong> &mdash; der JWT-Claim, der die Gruppen des Nutzers enthält (Standard <code>groups</code>).</li>
    </ul>
  </li>
</ol>

<h4>3. Dry-Run-Probe ausführen</h4>
<p>
  Bevor der Provider gespeichert werden kann, klicken Sie auf <strong>Dry-Run starten</strong>.
  Die Probe lädt das OIDC-Discovery-Dokument, validiert den JWKS-Endpoint, die
  konfigurierten Scopes und den Group-Claim-Namen. Das Ergebnis wird inline angezeigt:
</p>
<ul>
  <li><strong>Erfolgreich</strong> &mdash; der <strong>Speichern</strong>-Button wird freigeschaltet.</li>
  <li><strong>Fehlgeschlagen</strong> &mdash; klappen Sie die Zeile auf, um zu sehen,
      welcher Check fehlgeschlagen ist (häufigste Ursachen: falsche Issuer-URL,
      ausgehender Netzwerkverkehr blockiert, Scope am IdP nicht freigegeben).</li>
</ul>
<p>
  Wird nach einem erfolgreichen Dry-Run ein Feld geändert, wird die Probe als
  <em>veraltet</em> markiert &mdash; sie muss vor dem Speichern erneut ausgeführt werden.
</p>

<h4>4. Übergabe-Dokument</h4>
<p>
  Nach dem ersten Speichern können Sie auf der Provider-Editierseite ein
  <strong>PDF- oder Markdown-Handoff-Dokument</strong> herunterladen. Es enthält
  alles, was der IdP-Admin braucht (Redirect-URI, benötigte Scopes, Group-Claim)
  und wird in der aktuellen UI-Sprache erzeugt &mdash; nützlich, wenn RoboScope
  und IdP von unterschiedlichen Teams verwaltet werden.
</p>

<h4>5. Erste Anmeldung</h4>
<p>
  Sobald der Provider aktiv ist, zeigt die Login-Seite einen
  <strong>Anmelden mit <em>&lt;Name&gt;</em></strong>-Button. Beim ersten
  SSO-Login wird automatisch ein RoboScope-Benutzerkonto erzeugt und mit dem
  IdP-Subject verknüpft. Existiert bereits ein lokales Passwort-Konto mit
  derselben E-Mail, wird der Nutzer um Bestätigung der Verknüpfung gebeten
  (Consent-Dialog).
</p>

<h4>Gruppen-zu-Team-Zuordnung</h4>
<p>
  Unter <strong>Admin &gt; Teams</strong> können Sie IdP-Gruppennamen auf
  RoboScope-Teams mappen. Bei jedem SSO-Login werden die Team-Mitgliedschaften
  des Nutzers anhand des konfigurierten Group-Claims neu synchronisiert. Mit
  <strong>Teams aus IdP-Gruppen anlegen</strong> auf der Teams-Seite lassen sich
  Mappings aus den bereits beobachteten Gruppen der letzten Logins bootstrappen.
</p>

<h4>Discovery-Cache</h4>
<p>
  OIDC-Discovery-Dokumente werden 24&nbsp;h zwischengespeichert, damit Logins
  schnell bleiben und kurze IdP-Ausfälle abgefedert werden. Die Provider-Liste
  zeigt ein <strong>Stale-Cache-Badge</strong>, wenn der Cache älter als 24&nbsp;h
  ist. Manuelle Aktualisierung über die Provider-Liste.
</p>

<h4>Notfall-Bypass</h4>
<p>
  Ist Ihr IdP nicht erreichbar, kann sich ein Admin weiterhin mit dem lokalen
  Konto <code>admin@roboscope.local</code> (oder einem anderen lokalen
  Passwort-Konto) über den Link <strong>Stattdessen Passwort verwenden</strong>
  auf der Login-Seite anmelden. Dieser Link kann unter
  <strong>Einstellungen &gt; Sicherheit &gt; Passwortformular ausblenden</strong>
  versteckt werden, sobald SSO vollständig ausgerollt ist.
</p>`,
        tip: 'Führen Sie die Dry-Run-Probe immer vor dem Speichern und vor dem Rollout an Endnutzer aus. Sie fängt 90&nbsp;% aller Fehlkonfigurationen (falscher Issuer, fehlender Scope, nicht erreichbarer JWKS) ab, ohne Endnutzer zu beeinträchtigen.'
      },
      {
        id: 'feature-governance',
        title: 'Feature-Governance (Paketverwaltung sperren)',
        content: `<p>Bei einer gemeinsam genutzten oder entfernten Installation, bei der die Python-Umgebungen zentral verwaltet werden, können Sie die <strong>Paketverwaltung</strong> deaktivieren, sodass Endnutzer in der verwalteten Umgebung keine Pakete installieren, deinstallieren oder aktualisieren, keine Docker-Images bauen und kein <code>rfbrowser init</code> ausführen können.</p>
<h4>So deaktivieren Sie die Funktion</h4>
<ul>
  <li><strong>Über die Oberfläche</strong> &mdash; schalten Sie unter <strong>Einstellungen &gt; Allgemein &gt; Paketverwaltung</strong> den Schalter <em>Paketverwaltung erlauben</em> (<code>features.packageManagement</code>) aus.</li>
  <li><strong>Über das Deployment</strong> (harte Sperre) &mdash; setzen Sie die Umgebungsvariable <code>ROBOSCOPE_FEATURE_PACKAGE_MANAGEMENT=false</code> auf dem Server. Diese hat Vorrang vor dem In-App-Schalter und zeigt ihn als 🔒 gesperrt (nicht editierbar) an. Eine Änderung der Umgebungsvariable wird beim nächsten Neustart wirksam.</li>
</ul>
<p>Die Auflösungsreihenfolge ist <strong>Umgebungsvariable &rarr; Datenbank-Einstellung &rarr; Standard (aktiviert)</strong>.</p>
<h4>Was sich ändert, wenn die Funktion deaktiviert ist</h4>
<ul>
  <li>Die Umgebungsseite blendet die Steuerelemente zum Installieren / Deinstallieren / Aktualisieren / Bauen aus und zeigt einen schreibgeschützten Hinweis; die Liste der installierten Pakete bleibt sichtbar.</li>
  <li>Die zugehörigen API-Endpunkte werden serverseitig abgewiesen (HTTP 403) &mdash; die Sperre lässt sich nicht über die API umgehen, und die Blockierung wird im Audit-Log protokolliert.</li>
</ul>
<h4>Mindest-Rolle</h4>
<p>Wenn die Paketverwaltung <em>aktiviert</em> bleibt, können Sie unter den Einstellungen <code>features.packageManagement.role.*</code> weiterhin die für jede Operation erforderliche Mindest-Rolle anheben (Standard <strong>Editor</strong>).</p>`,
        tip: 'Verwenden Sie die Sperre über die Umgebungsvariable (nicht nur den In-App-Schalter) bei Installationen, bei denen Endnutzer Umgebungen niemals anfassen sollen &mdash; sie lässt sich nicht aus der Anwendung heraus ändern.'
      }
    ]
  },
  // ─── 10. KI & Assistent ──────────────────────────────────────────
  {
    id: 'ai-generation',
    title: 'KI & Assistent',
    icon: '🤖',
    subsections: [
      {
        id: 'ai-overview',
        title: 'Überblick',
        content: `
<p>
  RoboScope integriert <strong>Large Language Models (LLMs)</strong> für
  KI-gestützte Funktionen bei der Robot-Framework-Testentwicklung:
</p>
<ul>
  <li><strong>Der Assistent</strong> &mdash; Mit der Anwendung arbeiten und Tests bauen und reparieren, in einer Unterhaltung; siehe das Kapitel <em>Assistent</em>.</li>
  <li><strong>KI-Fehleranalyse</strong> &mdash; Automatische Analyse von Testfehlern in Reports
      mit Ursachenermittlung und Lösungsvorschlägen.</li>
</ul>
<p>
  Alle KI-Funktionen erfordern mindestens einen <strong>LLM-Anbieter</strong> unter
  <strong>Einstellungen &gt; KI &amp; Assistent</strong>.
</p>`
      },
      {
        id: 'ai-providers',
        title: 'LLM-Anbieter konfigurieren',
        content: `
<p>
  Navigiere zu <strong>Einstellungen &gt; KI &amp; Assistent</strong> (Admin-Rolle erforderlich)
  und klicke auf <strong>Anbieter hinzufügen</strong>. RoboScope unterstützt vier Anbietertypen:
</p>
<table>
  <thead>
    <tr><th>Anbieter</th><th>API-Key</th><th>Base URL</th><th>Hinweise</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>OpenAI</strong></td><td>Erforderlich</td><td>Automatisch</td><td>GPT-4.1, GPT-4o, o3, o4-mini</td></tr>
    <tr><td><strong>Anthropic</strong></td><td>Erforderlich</td><td>Automatisch</td><td>Claude Sonnet/Opus 4.6, Haiku 4.5</td></tr>
    <tr><td><strong>OpenRouter</strong></td><td>Erforderlich</td><td>Automatisch</td><td>100+ Modelle verschiedener Anbieter</td></tr>
    <tr><td><strong>Ollama (Lokal)</strong></td><td>Nicht nötig</td><td>Automatisch (localhost:11434)</td><td>Kostenlos, privat, läuft auf deinem Rechner</td></tr>
  </tbody>
</table>
<p>
  Du kannst mehrere Anbieter hinzufügen und einen als <strong>Standard</strong> festlegen.
  Das Modellfeld akzeptiert sowohl vorgeschlagene als auch benutzerdefinierte Modellnamen.
</p>`
      },
      {
        id: 'ai-ollama-setup',
        title: 'Ollama einrichten (Lokales LLM)',
        content: `
<p>
  <strong>Ollama</strong> ermöglicht es, LLMs lokal und kostenlos auszuführen &mdash;
  keine Daten verlassen deinen Computer. So richtest du es ein:
</p>
<ol>
  <li><strong>Ollama installieren</strong> &mdash; Von <code>ollama.com</code> herunterladen
      und installieren.</li>
  <li><strong>Modell herunterladen</strong> &mdash; Im Terminal ausführen:<br />
      <code>ollama pull mistral</code><br />
      Weitere beliebte Modelle: <code>llama3.3</code>, <code>deepseek-r1</code>,
      <code>dolphin-mistral</code>, <code>codellama</code>, <code>qwen3</code>.</li>
  <li><strong>Prüfen, ob es läuft</strong> &mdash; <code>ollama list</code> zeigt
      installierte Modelle. Die API sollte unter <code>http://localhost:11434</code>
      erreichbar sein.</li>
  <li><strong>In RoboScope konfigurieren</strong> &mdash; Einstellungen &gt; KI &amp; Assistent,
      Anbieter hinzufügen:
      <ul>
        <li><strong>Anbietertyp:</strong> Ollama (Lokal)</li>
        <li><strong>Modell:</strong> Exakten Modellnamen aus <code>ollama list</code> eingeben
            (z.B. <code>mistral:latest</code>)</li>
        <li><strong>API-Key:</strong> Leer lassen (automatisch deaktiviert)</li>
        <li><strong>Base URL:</strong> Leer für Standard (<code>http://localhost:11434</code>)</li>
        <li><strong>Als Standard festlegen</strong> aktivieren</li>
      </ul>
  </li>
</ol>
<h4>Fehlerbehebung</h4>
<ul>
  <li><strong>&bdquo;model not found&ldquo;</strong> &mdash; Der Modellname muss exakt mit
      <code>ollama list</code> übereinstimmen (inkl. <code>:latest</code>-Tag).</li>
  <li><strong>Verbindung abgelehnt</strong> &mdash; Stelle sicher, dass Ollama läuft.</li>
  <li><strong>Langsame Generierung</strong> &mdash; Lokale Modelle sind langsamer als Cloud-APIs,
      besonders ohne GPU (30&ndash;120 Sekunden).</li>
</ul>`,
        tip: 'Für beste Ergebnisse verwende Modelle mit mindestens 7B Parametern (z.B. mistral, llama3.1).'
      },
      {
        id: 'ai-tests-in-chat',
        title: 'Der Generieren-Dialog ist entfernt',
        content: `
<p>
  Die Generierung aus einem einzelnen Prompt wurde <strong>entfernt</strong>: Die Dialoge <strong>Generieren</strong> und
  <strong>Spec extrahieren</strong> des Explorers und die Endpunkte dahinter gibt es
  nicht mehr. Tests entstehen in einer Unterhaltung mit dem <strong>Assistenten</strong>, der sich die echte Anwendung
  ansieht, jede Änderung als Diff zeigt und ohne Ihre Freigabe nichts ins Projekt schreibt (siehe
  <em>Tests im Chat bauen und reparieren</em>).
</p>
<p>
  Erhalten bleiben: KI-Fehleranalyse mit ihren Patch-Vorschlägen, Anbieterverwaltung, Keyword-Wissen, der
  <code>.roboscope</code>-Spec-Editor und die Xray-Brücke. Alte Generierungsaufträge bleiben lesbar.
</p>`
      }
    ]
  },

  {
    id: 'advanced',
    title: 'Erweitert',
    icon: '💡',
    subsections: [
      {
        id: 'advanced-websocket',
        title: 'WebSocket-Live-Updates',
        content: `
<p>
  RoboScope nutzt <strong>WebSocket-Verbindungen</strong> f\u00FCr Echtzeit-Updates
  in der Oberfl\u00E4che. Folgende Bereiche profitieren davon:
</p>
<ul>
  <li><strong>Ausf\u00FChrungs-Seite</strong> \u2014 Run-Status wechselt live ohne Neuladen (pending \u2192 running \u2192 passed/failed)</li>
  <li><strong>Run-Details</strong> \u2014 stdout/stderr wird w\u00E4hrend der Ausf\u00FChrung in Echtzeit gestreamt</li>
  <li><strong>Dashboard</strong> \u2014 KPIs aktualisieren sich nach Abschluss eines Runs</li>
</ul>
<p>
  Die WebSocket-Verbindung wird beim Betreten einer Seite automatisch aufgebaut
  und beim Verlassen geschlossen. Bei Verbindungsabbruch versucht der Client
  automatisch, die Verbindung wiederherzustellen.
</p>
<p>
  Das Composable <code>useWebSocket</code> stellt die Verbindungslogik f\u00FCr
  alle Views bereit.
</p>`
      },
      {
        id: 'advanced-shortcuts',
        title: 'Tastenkombinationen',
        content: `
<p>
  RoboScope unterst\u00FCtzt verschiedene Tastenkombinationen f\u00FCr effizientes
  Arbeiten:
</p>
<table>
  <thead>
    <tr><th>Tastenkombination</th><th>Aktion</th><th>Bereich</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><code>Ctrl+S</code> / <code>Cmd+S</code></td>
      <td>Datei speichern</td>
      <td>Explorer-Editor</td>
    </tr>
    <tr>
      <td><code>Ctrl+F</code> / <code>Cmd+F</code></td>
      <td>Suche \u00F6ffnen</td>
      <td>Explorer-Editor</td>
    </tr>
    <tr>
      <td><code>Escape</code></td>
      <td>Modal / Dialog schlie\u00DFen</td>
      <td>\u00DCberall</td>
    </tr>
    <tr>
      <td><code>Ctrl+Enter</code> / <code>Cmd+Enter</code></td>
      <td>Formular absenden</td>
      <td>Dialoge</td>
    </tr>
  </tbody>
</table>
<p>
  Modale Dialoge lassen sich au\u00DFerdem durch Klicken auf den Hintergrund
  (Backdrop) schlie\u00DFen.
</p>`
      },
      {
        id: 'advanced-tips',
        title: 'Tipps f\u00FCr effizientes Arbeiten',
        content: `
<p>
  Die folgenden Empfehlungen helfen Ihnen, RoboScope optimal zu nutzen:
</p>
<h4>Repository-Organisation</h4>
<ul>
  <li>Strukturieren Sie Ihre Tests in logische Unterverzeichnisse (z.\u202FB. <code>tests/api/</code>, <code>tests/ui/</code>)</li>
  <li>Verwenden Sie sprechende Dateinamen f\u00FCr Ihre <code>.robot</code>-Dateien</li>
  <li>Aktivieren Sie Auto-Sync, damit Tests stets aktuell sind</li>
</ul>
<h4>Umgebungen verwalten</h4>
<ul>
  <li>Erstellen Sie separate Umgebungen f\u00FCr verschiedene Projekte</li>
  <li>Pinnen Sie Paketversionen, um reproduzierbare Ergebnisse zu erzielen</li>
  <li>Klonen Sie eine funktionierende Umgebung, bevor Sie Updates durchf\u00FChren</li>
</ul>
<h4>Reports auswerten</h4>
<ul>
  <li>Nutzen Sie die Statistik-Seite, um Trends \u00FCber l\u00E4ngere Zeitr\u00E4ume zu erkennen</li>
  <li>Priorisieren Sie Flaky Tests \u2014 sie verdecken echte Fehler</li>
  <li>Laden Sie wichtige Reports als ZIP herunter, bevor Sie alte Daten bereinigen</li>
</ul>`
      },
      {
        id: 'advanced-troubleshooting',
        title: 'Fehlerbehebung',
        content: `
<p>
  Bei Problemen mit RoboScope k\u00F6nnen die folgenden Schritte helfen:
</p>
<h4>Login schl\u00E4gt fehl</h4>
<ul>
  <li>Pr\u00FCfen Sie, ob das Backend unter <code>http://localhost:8000</code> erreichbar ist</li>
  <li>Stellen Sie sicher, dass die Datenbank migriert wurde (<code>make db-upgrade</code>)</li>
  <li>Setzen Sie das Admin-Passwort zur\u00FCck, indem Sie die Datenbank neu initialisieren</li>
</ul>
<h4>Git-Clone oder Sync fehlgeschlagen</h4>
<ul>
  <li>\u00DCberpr\u00FCfen Sie die Repository-URL auf Tippfehler</li>
  <li>Stellen Sie sicher, dass der Server Zugriff auf das Repository hat (SSH-Key oder HTTPS-Credentials)</li>
  <li>Pr\u00FCfen Sie die Netzwerkverbindung des Servers</li>
</ul>
<h4>Runs bleiben im Status "pending" h\u00E4ngen</h4>
<ul>
  <li>Der Worker verarbeitet jeweils nur einen Run. Warten Sie, bis der aktuelle Run abgeschlossen ist.</li>
  <li>Pr\u00FCfen Sie die Backend-Logs auf Fehler (<code>make docker-logs</code> oder direkte Konsolenausgabe)</li>
  <li>Starten Sie das Backend bei Bedarf neu, um den Task-Executor zur\u00FCckzusetzen</li>
</ul>
<h4>WebSocket-Verbindung bricht ab</h4>
<ul>
  <li>Die Verbindung wird automatisch wiederhergestellt. Laden Sie die Seite manuell neu, falls das nicht funktioniert.</li>
  <li>Pr\u00FCfen Sie, ob ein Reverse Proxy (z.\u202FB. Nginx) WebSocket-Verbindungen korrekt weiterleitet</li>
</ul>`,
        tip: 'Die Swagger-API-Dokumentation unter http://localhost:8000/api/v1/docs ist ein wertvolles Werkzeug zum Debugging von API-Problemen.'
      },
      {
        id: 'advanced-api',
        title: 'API-Zugriff',
        content: `
<p>
  RoboScope stellt eine vollst\u00E4ndige REST-API unter <code>/api/v1/</code> bereit.
  Alle Funktionen der Oberfl\u00E4che sind auch programmatisch nutzbar.
</p>
<h4>Authentifizierung</h4>
<p>
  Die API nutzt JWT-Bearer-Tokens. Fordern Sie ein Token \u00FCber den
  Login-Endpunkt an:
</p>
<p>
  <code>POST /api/v1/auth/login</code> mit <code>{"email": "...", "password": "..."}</code>
</p>
<p>
  Das erhaltene Token senden Sie als <code>Authorization: Bearer &lt;token&gt;</code>
  Header mit jeder Anfrage.
</p>
<h4>Wichtige Endpunkte</h4>
<table>
  <thead>
    <tr><th>Endpunkt</th><th>Beschreibung</th></tr>
  </thead>
  <tbody>
    <tr><td><code>GET /api/v1/repos</code></td><td>Alle Repositories auflisten</td></tr>
    <tr><td><code>POST /api/v1/runs</code></td><td>Neuen Run starten</td></tr>
    <tr><td><code>GET /api/v1/reports</code></td><td>Reports auflisten</td></tr>
    <tr><td><code>GET /api/v1/stats/kpis</code></td><td>KPI-Daten abrufen</td></tr>
  </tbody>
</table>
<p>
  Die vollst\u00E4ndige API-Dokumentation mit allen Endpunkten, Parametern und
  Antwortformaten finden Sie in der interaktiven
  <strong>Swagger UI</strong> unter <code>/api/v1/docs</code>.
</p>`
      },
      {
        id: 'i18n',
        title: 'Sprachunterst&uuml;tzung',
        content: `
<p>
  RoboScope unterst&uuml;tzt mehrere Oberfl&auml;chensprachen:
</p>
<table>
  <thead>
    <tr><th>Code</th><th>Sprache</th></tr>
  </thead>
  <tbody>
    <tr><td><code>en</code></td><td>English (Englisch)</td></tr>
    <tr><td><code>de</code></td><td>Deutsch</td></tr>
    <tr><td><code>fr</code></td><td>Fran&ccedil;ais (Franz&ouml;sisch)</td></tr>
    <tr><td><code>es</code></td><td>Espa&ntilde;ol (Spanisch)</td></tr>
    <tr><td><code>zh</code></td><td>&#20013;&#25991; (Vereinfachtes Chinesisch)</td></tr>
  </tbody>
</table>
<p>
  Zum Wechseln der Sprache nutzen Sie den <strong>Sprachauswähler</strong> in der
  Kopfzeile der Anwendung. Die gew&auml;hlte Sprache wird im Local Storage Ihres
  Browsers gespeichert und bleibt &uuml;ber Sitzungen hinweg erhalten. Alle
  Beschriftungen, Schaltfl&auml;chen und Meldungen passen sich der gew&auml;hlten
  Sprache an. Diese Dokumentation ist in Englisch, Deutsch, Franz&ouml;sisch und
  Spanisch verfasst; ist die Oberfl&auml;che auf Chinesisch eingestellt, wird die
  Dokumentation auf Englisch angezeigt.
</p>`
      },
      {
        id: 'harness-cli',
        title: 'Harness-CLI für Ihren eigenen Coding-Agenten',
        content: `
<p>
  Arbeiten Sie mit einem eigenen Coding-Agenten (Claude Code, GitHub Copilot, Cursor, Codex), gibt die Harness ihm,
  was der Assistent in RoboScope nutzt, als Kommandozeilenwerkzeug <code>roboscope</code> im Paket
  <code>robotframework-roboscope</code>:
</p>
<pre><code>pip install robotframework-roboscope</code></pre>
<p>
  Das Paket erscheint ab dem nächsten CLI-Release auf PyPI; bis es dort verfügbar ist, installieren Sie das Wheel aus
  dem Ordner <code>wheels/</code> der RoboScope-Distribution. Installieren Sie es in das eigene Python-Environment des
  Testprojekts (Python 3.11+, Robot Framework 7.1+) und rufen Sie im Wurzelverzeichnis des Projekts
  <code>roboscope skill</code> auf: Es schreibt die Anweisungen für den Agenten als Claude-Code-Skill und als Abschnitt
  der <code>AGENTS.md</code>.
</p>
<ul>
  <li><code>roboscope targets</code>, <code>facts</code> &mdash; die Zielkarte und die Fakten Ihrer Umgebung.</li>
  <li><code>roboscope session start</code>, <code>step</code>, <code>observe</code> &mdash; einzelne Keywords gegen das
      Ziel und ein Seiten-Digest mit geprüften Locatoren.</li>
  <li><code>roboscope keywords</code>, <code>run</code>, <code>failures</code> &mdash; Keyword-Suche, Lauf und Probelauf
      mit Fehler-Digest.</li>
</ul>
<p>
  Jeder Schritt und jeder Lauf bleibt innerhalb der Zielkarte, Geheimnisse bleiben Namen (<code>%{NAME}</code>) und
  erscheinen als <code>***</code>. Die CLI ruft kein Modell auf und sendet keine Telemetrie. Im <strong>Server-Modus</strong>
  nutzt sie die Team-Umgebungen und Läufe dieses RoboScope-Servers.
</p>`
      }
    ]
  },

  // ─── Rechtliches & Info ─────────────────────────────────────────
  {
    id: 'legal',
    title: 'Rechtliches & Info',
    icon: 'info',
    subsections: [
      {
        id: 'legal-footer',
        title: 'Footer',
        content: `
<p>
  Am unteren Rand jeder Seite befindet sich ein Footer mit folgenden Informationen:
</p>
<ul>
  <li>Der <strong>Copyright-Hinweis</strong> der viadee Unternehmensberatung AG.</li>
  <li>Ein Link zur <strong>viadee.de</strong>-Website.</li>
  <li>Ein Link zum <strong>Impressum</strong>.</li>
</ul>`
      },
      {
        id: 'legal-imprint',
        title: 'Impressum',
        content: `
<p>
  Die <strong>Impressum</strong>-Seite enth\u00E4lt die gesetzlich vorgeschriebenen
  Angaben gem\u00E4\u00DF \u00A7 5 TMG f\u00FCr die <em>viadee Unternehmensberatung AG</em>:
  Firmenadresse, Kontaktdaten, Vorstand, Handelsregistereintrag und
  Umsatzsteuer-Identifikationsnummer.
</p>
<p>
  Erreichbar \u00FCber den Footer-Link oder direkt unter <code>/imprint</code>.
</p>`
      }
    ]
  }
]

export default de
