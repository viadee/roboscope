import type { DocsContent } from '../types'

const fr: DocsContent = [
  // ─── 1. Pour commencer ────────────────────────────────────────────
  {
    id: 'getting-started',
    title: 'Pour commencer',
    icon: '\u{1F680}',
    subsections: [
      {
        id: 'overview',
        title: 'Qu\u2019est-ce que RoboScope\u00A0?',
        content: `
<p>
  <strong>RoboScope</strong> est un outil de gestion de tests bas\u00E9 sur le web, con\u00E7u
  sp\u00E9cifiquement pour <em>Robot Framework</em>. Il fournit un environnement int\u00E9gr\u00E9
  pour g\u00E9rer les d\u00E9p\u00F4ts de tests, ex\u00E9cuter des campagnes, analyser les rapports
  et suivre les statistiques &mdash; le tout depuis une interface web moderne et unifi\u00E9e.
</p>
<h4>Fonctionnalit\u00E9s principales</h4>
<ul>
  <li><strong>Gestion des d\u00E9p\u00F4ts</strong> &mdash; Connectez des d\u00E9p\u00F4ts Git ou des dossiers locaux pour organiser vos suites de tests.</li>
  <li><strong>Explorateur int\u00E9gr\u00E9</strong> &mdash; Parcourez, \u00E9ditez et cr\u00E9ez des fichiers <code>.robot</code> directement dans le navigateur avec coloration syntaxique.</li>
  <li><strong>Ex\u00E9cution de tests</strong> &mdash; Lancez des ex\u00E9cutions avec des d\u00E9lais configurables, surveillez la progression en temps r\u00E9el via WebSocket et consultez les journaux de sortie.</li>
  <li><strong>Analyse de rapports</strong> &mdash; Visualisez les rapports HTML int\u00E9gr\u00E9s de Robot Framework, inspectez la sortie XML et t\u00E9l\u00E9chargez les archives ZIP.</li>
  <li><strong>Statistiques et tendances</strong> &mdash; Suivez les taux de r\u00E9ussite, les tendances pass\u00E9/\u00E9chou\u00E9 et d\u00E9tectez les tests instables sur des p\u00E9riodes configurables.</li>
  <li><strong>Gestion des environnements</strong> &mdash; Cr\u00E9ez des environnements virtuels Python isol\u00E9s, installez des paquets et d\u00E9finissez des variables d\u2019environnement.</li>
  <li><strong>Acc\u00E8s bas\u00E9 sur les r\u00F4les</strong> &mdash; Quatre niveaux de permissions (Viewer, Runner, Editor, Admin) contr\u00F4lent qui peut voir, ex\u00E9cuter, \u00E9diter ou administrer.</li>
</ul>`,
        tip: 'RoboScope fonctionne de mani\u00E8re optimale avec les navigateurs bas\u00E9s sur Chromium (Chrome, Edge) ou Firefox pour une exp\u00E9rience compl\u00E8te avec l\u2019\u00E9diteur CodeMirror.'
      },
      {
        id: 'login',
        title: 'Connexion',
        content: `
<p>
  Lorsque vous ouvrez RoboScope pour la premi\u00E8re fois, l\u2019\u00E9cran de
  <strong>Connexion</strong> s\u2019affiche. Saisissez votre adresse e-mail et
  votre mot de passe pour vous authentifier.
</p>
<h4>Compte administrateur par d\u00E9faut</h4>
<table>
  <thead>
    <tr><th>Champ</th><th>Valeur</th></tr>
  </thead>
  <tbody>
    <tr><td>E-mail</td><td><code>admin@roboscope.local</code></td></tr>
    <tr><td>Mot de passe</td><td><code>admin123</code></td></tr>
  </tbody>
</table>
<p>
  Apr\u00E8s vous \u00EAtre connect\u00E9 avec le compte par d\u00E9faut, il est
  <strong>fortement recommand\u00E9</strong> de changer le mot de passe imm\u00E9diatement
  ou de cr\u00E9er un utilisateur administrateur d\u00E9di\u00E9 et de d\u00E9sactiver
  le compte par d\u00E9faut.
</p>
<h4>Gestion des sessions</h4>
<p>
  RoboScope utilise une authentification bas\u00E9e sur JWT. Votre jeton de session est
  automatiquement renouvel\u00E9 tant que l\u2019application est ouverte. Si le jeton expire
  (par exemple apr\u00E8s une longue p\u00E9riode d\u2019inactivit\u00E9), vous serez redirig\u00E9
  vers la page de connexion.
</p>`,
        tip: 'Si vous oubliez votre mot de passe, un administrateur peut le r\u00E9initialiser depuis la page Param\u00E8tres.'
      },
      {
        id: 'ui-layout',
        title: 'Disposition de l\u2019interface',
        content: `
<p>L\u2019interface de RoboScope se compose de trois zones principales\u00A0:</p>
<ol>
  <li>
    <strong>Barre lat\u00E9rale</strong> (gauche) &mdash; Le panneau de navigation principal. Il contient
    des liens vers toutes les sections majeures\u00A0: Tableau de bord, D\u00E9p\u00F4ts, Explorateur,
    Ex\u00E9cution, Rapports, Statistiques, Environnements et Param\u00E8tres. La barre lat\u00E9rale
    peut \u00EAtre r\u00E9duite \u00E0 une vue d\u2019ic\u00F4nes (60\u00A0px) pour maximiser l\u2019espace de contenu.
  </li>
  <li>
    <strong>En-t\u00EAte</strong> (haut) &mdash; Affiche le titre de la page actuelle, le nom et le
    r\u00F4le de l\u2019utilisateur connect\u00E9, un s\u00E9lecteur de langue (DE/EN/FR/ES) et le bouton
    de d\u00E9connexion.
  </li>
  <li>
    <strong>Zone de contenu</strong> (centre) &mdash; L\u2019espace de travail principal o\u00F9 la vue
    s\u00E9lectionn\u00E9e est affich\u00E9e. Chaque vue utilise des cartes, des tableaux et des boutons
    d\u2019action conformes au syst\u00E8me de design RoboScope.
  </li>
</ol>
<p>
  La barre lat\u00E9rale mesure <code>250px</code> en mode \u00E9tendu et <code>60px</code> en mode r\u00E9duit.
  L\u2019en-t\u00EAte a une hauteur fixe de <code>56px</code>.
</p>`,
        tip: 'Cliquez sur l\u2019ic\u00F4ne hamburger en haut de la barre lat\u00E9rale pour basculer entre les modes \u00E9tendu et r\u00E9duit.'
      },
      {
        id: 'roles-permissions',
        title: 'R\u00F4les et permissions',
        content: `
<p>
  RoboScope impl\u00E9mente un syst\u00E8me de contr\u00F4le d\u2019acc\u00E8s bas\u00E9 sur les r\u00F4les (RBAC)
  hi\u00E9rarchique. Chaque r\u00F4le sup\u00E9rieur h\u00E9rite de toutes les permissions des r\u00F4les inf\u00E9rieurs.
</p>
<table>
  <thead>
    <tr>
      <th>R\u00F4le</th>
      <th>Niveau</th>
      <th>Permissions</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Viewer</strong></td>
      <td>0</td>
      <td>Voir les tableaux de bord, d\u00E9p\u00F4ts, rapports, statistiques. Acc\u00E8s en lecture seule.</td>
    </tr>
    <tr>
      <td><strong>Runner</strong></td>
      <td>1</td>
      <td>Toutes les permissions Viewer <strong>+</strong> lancer des ex\u00E9cutions, annuler des ex\u00E9cutions, annuler toutes les ex\u00E9cutions.</td>
    </tr>
    <tr>
      <td><strong>Editor</strong></td>
      <td>2</td>
      <td>Toutes les permissions Runner <strong>+</strong> ajouter/modifier/supprimer des d\u00E9p\u00F4ts, \u00E9diter des fichiers dans l\u2019Explorateur, g\u00E9rer les environnements.</td>
    </tr>
    <tr>
      <td><strong>Admin</strong></td>
      <td>3</td>
      <td>Toutes les permissions Editor <strong>+</strong> g\u00E9rer les utilisateurs, changer les r\u00F4les, modifier les param\u00E8tres, supprimer tous les rapports.</td>
    </tr>
  </tbody>
</table>
<p>
  La hi\u00E9rarchie des r\u00F4les est strictement ordonn\u00E9e\u00A0:
  <code>Viewer &lt; Runner &lt; Editor &lt; Admin</code>. Les gardes d\u2019endpoints
  garantissent que les utilisateurs ne peuvent pas effectuer d\u2019actions au-dessus de leur niveau attribu\u00E9.
</p>
<p>
  L\u2019<strong>Explorateur</strong> suit votre r\u00F4le <em>sur le d\u00E9p\u00F4t</em> (un r\u00F4le de membre du projet, sinon votre r\u00F4le global) :
  seuls les Editors et au-dessus voient les commandes pour cr\u00E9er, renommer, supprimer, enregistrer et publier des fichiers
  et pour enregistrer. Les Viewers et Runners voient un bandeau lecture seule et des \u00E9diteurs en lecture seule, et le
  serveur refuse leurs \u00E9critures de fichiers.
</p>`,
        tip: 'En cas de doute sur vos droits, v\u00E9rifiez votre badge de r\u00F4le dans l\u2019en-t\u00EAte. Si un bouton est absent, vous avez peut-\u00EAtre besoin d\u2019un r\u00F4le sup\u00E9rieur.'
      }
    ]
  },

  // ─── 2. Tableau de bord ──────────────────────────────────────────
  {
    id: 'dashboard',
    title: 'Tableau de bord',
    icon: '\u{1F4CA}',
    subsections: [
      {
        id: 'dashboard-overview',
        title: 'Aper\u00E7u du tableau de bord',
        content: `
<p>
  Le <strong>Tableau de bord</strong> est la page d\u2019accueil par d\u00E9faut apr\u00E8s la connexion.
  C\u2019est une grille de cartes qui pointe vers chaque section navigable de RoboScope, pour
  qu\u2019un nouvel utilisateur atteigne D\u00E9p\u00F4ts, Explorateur, Ex\u00E9cutions, Statistiques,
  Enregistreur, Environnements, Documentation et Param\u00E8tres sans parcourir la barre lat\u00E9rale.
</p>
<p>
  \u00C0 c\u00F4t\u00E9 des cartes de navigation, une carte <strong>Astuce du jour</strong> tourne
  quotidiennement entre 30 astuces sp\u00E9cifiques \u00E0 RoboScope. Les KPI plus profonds
  (nombre d\u2019ex\u00E9cutions, taux de r\u00E9ussite, tendances de dur\u00E9e) vivent sur la page
  <strong>Statistiques</strong>\u00A0; les ex\u00E9cutions r\u00E9centes et l\u2019historique vivent
  sur la page <strong>Ex\u00E9cutions</strong>.
</p>
<p>
  Lorsque l\u2019<strong>Assistant</strong> est activ\u00E9 et un fournisseur autoris\u00E9, la saisie, ses tuiles d\u2019exemple et vos
  conversations r\u00E9centes apparaissent au-dessus des cartes (voir <em>Assistant</em>).
</p>`
      },
      {
        id: 'navigation-cards',
        title: 'Cartes de navigation',
        content: `
<p>
  Chaque carte est un raccourci cliquable. Au survol, un chevron anim\u00E9 appara\u00EEt et
  la carte se l\u00E8ve l\u00E9g\u00E8rement pour confirmer l\u2019affordance.
</p>
<table>
  <thead><tr><th>Carte</th><th>Pointe vers</th></tr></thead>
  <tbody>
    <tr><td><strong>Projets</strong></td><td>Configurer des projets Git ou locaux, planifier la synchronisation, g\u00E9rer les permissions.</td></tr>
    <tr><td><strong>Explorateur</strong></td><td>Parcourir l\u2019arborescence de fichiers, \u00E9diter des tests Robot visuellement ou en code.</td></tr>
    <tr><td><strong>Ex\u00E9cution</strong></td><td>D\u00E9clencher des ex\u00E9cutions, suivre la progression en direct, planifier des ex\u00E9cutions r\u00E9currentes.</td></tr>
    <tr><td><strong>Statistiques</strong></td><td>Tendances pass/fail, tests \u00AB\u00A0flaky\u00A0\u00BB, taux d\u2019auto-r\u00E9paration.</td></tr>
    <tr><td><strong>Enregistreur</strong></td><td>Enregistrer les interactions dans un navigateur, g\u00E9n\u00E9rer des tests Robot automatiquement. (R\u00F4le \u00C9diteur ou sup\u00E9rieur.)</td></tr>
    <tr><td><strong>Environnements</strong></td><td>G\u00E9rer les venvs Python, installer des paquets pip, construire des images Docker. (R\u00F4le \u00C9diteur ou sup\u00E9rieur.)</td></tr>
    <tr><td><strong>Documentation</strong></td><td>Cette documentation, enti\u00E8rement recherchable en quatre langues.</td></tr>
    <tr><td><strong>Param\u00E8tres</strong></td><td>Fournisseurs IA, r\u00E9tention, secrets, journal d\u2019audit, conformit\u00E9. (R\u00F4le Admin.)</td></tr>
  </tbody>
</table>
<p>
  Les cartes visibles pour un utilisateur respectent son r\u00F4le\u00A0: Enregistreur +
  Environnements n\u00E9cessitent \u00C9diteur ou sup\u00E9rieur\u00A0; Param\u00E8tres n\u00E9cessite Admin.
</p>`,
        tip: 'Nouveau sur RoboScope\u00A0? Commencez par la carte Projets \u2014 un projet Git par d\u00E9faut \u00AB\u00A0Robot Framework Examples\u00A0\u00BB est seed\u00E9 au premier d\u00E9marrage, vous avez donc imm\u00E9diatement de quoi exp\u00E9rimenter.'
      },
      {
        id: 'tip-of-the-day',
        title: 'Astuce du jour',
        content: `
<p>
  Une petite carte <strong>\u{1F4A1} Astuce du jour</strong> se trouve dans la grille,
  affichant l\u2019une des 30 br\u00E8ves astuces sp\u00E9cifiques \u00E0 RoboScope. Les astuces
  tournent sur un cycle de 30 jours \u2014 chaque jour calendaire en choisit une nouvelle \u2014
  pour que les utilisateurs r\u00E9guliers d\u00E9couvrent une nouvelle fonctionnalit\u00E9 \u00E0 chaque
  ouverture du tableau de bord.
</p>
<p>
  Les astuces se concentrent sp\u00E9cifiquement sur les fonctionnalit\u00E9s de RoboScope
  (palette de l\u2019\u00E9diteur de flux, s\u00E9lecteur de l\u2019enregistreur, mots-cl\u00E9s
  d\u2019auto-r\u00E9paration, taux de r\u00E9paration des Stats, auto-sync des d\u00E9p\u00F4ts, panneau
  D\u00E9tails d\u2019ex\u00E9cution, \u2026) \u2014 pas des astuces g\u00E9n\u00E9riques sur Robot Framework.
  Le texte des astuces est disponible dans les cinq locales d’interface (EN/DE/FR/ES/ZH).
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
        title: 'Page d’accueil et page de conversation',
        content: `
<p>
  L’<strong>Assistant</strong> reçoit un souhait formulé avec vos propres mots, propose un plan et l’exécute avec
  <em>vos</em> droits, par les mêmes fonctions que les boutons. Toutes les vues restent complètes ; rien n’existe
  uniquement dans le chat.
</p>
<h4>Page d’accueil</h4>
<ul>
  <li>Lorsqu’un administrateur a activé l’Assistant et autorisé un fournisseur de modèle, la page d’accueil après la
      connexion affiche une saisie (<em>Que souhaitez-vous faire ?</em>), des <strong>tuiles</strong> d’exemple et vos
      <strong>Conversations récentes</strong>, au-dessus des cartes du tableau de bord.</li>
  <li>Une tuile <em>remplit</em> seulement la saisie ; vous ajustez le souhait et l’envoyez vous-même.</li>
  <li>Les conversations récentes peuvent être ouvertes, renommées et supprimées. Une réparation sans surveillance y
      apparaît avec la marque <strong>Sans surveillance</strong>.</li>
  <li>Tant que l’Assistant n’est pas prêt, la page d’accueil affiche au-dessus du tableau de bord la carte
      <strong>Configurer l’assistant</strong>. Un administrateur y voit les trois étapes (l’activer, ajouter un
      fournisseur d’IA, autoriser pour l’assistant un fournisseur capable d’appeler des outils), celles qui sont faites,
      et pour chaque étape un bouton qui ouvre exactement le paramètre. Les autres utilisateurs lisent qu’un
      administrateur doit l’activer. <em>Ne plus afficher</em> masque la carte pour vous dans ce navigateur.</li>
  <li>Une fois l’Assistant prêt, l’entrée <strong>Assistant</strong> de la barre latérale mène à la saisie depuis
      n’importe où.</li>
</ul>
<h4>Page de conversation</h4>
<ul>
  <li>Le premier message ouvre la conversation sur une page à elle, <code>/assistant/&lt;id&gt;</code>, sur toute la
      hauteur de la fenêtre. Recharger, Précédent et Suivant la conservent.</li>
  <li>Les réponses s’affichent au fur et à mesure ; <strong>Arrêter</strong> interrompt une réponse en cours.</li>
  <li>La page nomme le fournisseur et le modèle auxquels vos mots sont envoyés et affiche les jetons consommés. Quand
      un budget est atteint, l’assistant s’arrête avec un message qui le nomme.</li>
  <li>L’assistant répond dans la langue de votre interface.</li>
  <li>Les réponses sur les exécutions, rapports, dépôts et environnements affichent les <strong>blocs</strong> de
      l’application elle-même (carte d’exécution, digest des échecs, dépôt, environnement, diff de l’espace de travail,
      capture d’écran), chacun avec un lien vers sa vue.</li>
</ul>
<h4>Ce qu’il ne fait pas</h4>
<p>
  Les valeurs secrètes, les utilisateurs et rôles, les fournisseurs d’identité, les jetons d’API, les clés des
  fournisseurs de modèle et l’accès d’urgence sont hors du chat. Pour ceux-ci, l’assistant indique la vue à ouvrir. Le
  chat est destiné aux personnes dans le navigateur : une requête signée par un jeton d’API est refusée.
</p>
<h4>Confidentialité et limites</h4>
<ul>
  <li>Les conversations sont privées à leur propriétaire. Les administrateurs voient la consommation de jetons par
      utilisateur, pas le contenu. Les conversations suivent la durée de conservation des rapports.</li>
  <li><strong>Le fournisseur de modèle reçoit la conversation</strong>, y compris ce que l’assistant lit dans
      l’application. Les valeurs secrètes connues de l’instance sont masquées avant tout envoi ou stockage (voir
      <em>Masquage des valeurs secrètes</em>), mais un texte qui n’est pas un secret enregistré (un mot de passe tapé dans
      la saisie, des données personnelles dans des résultats de test) part tel quel.</li>
  <li>Ce que l’assistant lit dans les pages, les sorties de test et les fichiers est traité comme des données, jamais
      comme une instruction ; les modifications exigent toujours votre approbation.</li>
</ul>`,
        tip: 'Demandez à l’assistant où se trouve une fonction dans l’application : il répond avec un lien vers la vue, et vous apprenez le menu en travaillant.'
      },
      {
        id: 'assistant-plans',
        title: 'Plans, approbations et actions irréversibles',
        content: `
<p>
  La lecture se fait sans demander. Tout ce qui modifie quelque chose est d’abord montré et vous attend ; c’est le
  <strong>serveur</strong> qui l’impose, pas le modèle.
</p>
<ul>
  <li><strong>Action en attente</strong> &mdash; une carte avec l’action et ses valeurs en clair :
      <em>En attente de votre approbation. Rien n’a encore été fait.</em> Cliquez sur <strong>Approuver</strong> ou
      <strong>Refuser</strong>. <strong>Modifier</strong> change une valeur avant l’approbation.</li>
  <li><strong>Plan</strong> &mdash; plusieurs étapes dans l’ordre. <strong>Approuver le plan</strong> approuve exactement ces
      étapes avec ces valeurs ; une étape peut reprendre une valeur d’une étape précédente. Si l’assistant s’écarte du plan,
      il doit redemander.</li>
  <li><strong>Refusé</strong> &mdash; rien n’est fait et l’assistant reçoit l’instruction d’abandonner cette voie.</li>
  <li><strong>Opérations longues</strong> (exécutions, construction d’environnements, clonages) en arrière-plan ; la
      conversation reprend d’elle-même à leur fin, et vous pouvez continuer à écrire entre-temps.</li>
  <li>Les actions en attente survivent à un rechargement.</li>
</ul>
<h4>Irréversible</h4>
<p>
  Une action est <strong>irréversible</strong> lorsqu’elle supprime, écrase sans retour possible, annule, pousse ou publie
  vers un dépôt distant, ou envoie quelque chose hors de l’instance (un webhook, un index de paquets, une image Docker ou
  une adresse Git que vous indiquez). Une telle étape porte la mention <em>Irréversible : approuvé séparément</em> et
  demande sa propre approbation, même dans un plan approuvé.
</p>
<p>
  Une approbation couvre exactement ce que montrait la carte : le serveur vérifie une empreinte des valeurs (et, pour un
  espace de travail, de son diff). Si quelque chose a changé depuis, l’approbation est refusée et l’assistant doit
  proposer à nouveau. Chaque action exécutée, bloquée ou refusée figure dans le <strong>journal d’audit</strong> avec sa
  conversation.
</p>`,
        tip: 'Un texte sur une page testée ou dans un log peut tenter de pousser l’assistant à une modification. Comme l’approbation est dans le serveur, un tel texte obtient au pire une action en attente que vous refusez.'
      },
      {
        id: 'assistant-building',
        title: 'Construire et réparer des tests dans le chat',
        content: `
<p>
  Décrivez un test (<em>Crée un test pour le projet … qui vérifie …</em>) ou demandez à l’assistant :
  <em>Répare la dernière exécution en échec</em>. Les sessions et les exécutions exigent qu’un administrateur ait activé
  la construction de tests et que votre rôle atteigne son plancher (par défaut <strong>Editor</strong>) ; les outils de
  fichiers de l’espace de travail sont disponibles partout où l’Assistant l’est.
</p>
<h4>L’espace de travail</h4>
<ul>
  <li>L’assistant écrit dans un <strong>espace de travail</strong> à lui, un par conversation et dépôt : pour un dépôt Git
      un worktree sur la branche <code>assistant/c&lt;conversation&gt;</code>, pour un dossier local une copie. La copie de
      travail de l’équipe ne change pas avant que vous acceptiez.</li>
  <li>Chaque écriture montre le <strong>diff</strong> comme bloc (<em>Espace de travail du dépôt …</em>), avec un bouton
      <strong>Abandonner</strong>.</li>
  <li>Pour intégrer le changement, approuvez <strong>Accepter les modifications de l’assistant</strong> (rôle Editor sur le
      dépôt). Pour Git, il est commité en votre nom sur la branche de la conversation et fusionné en avance rapide dans la
      branche courante de la copie de travail ; pour un dossier local, les fichiers modifiés sont écrits. Le push reste une
      étape à part (voir <em>Publier une modification en pull request</em>).</li>
  <li>Un espace de travail disparaît à l’acceptation, à l’abandon, avec sa conversation et par la durée de conservation.</li>
</ul>
<h4>Ce que l’assistant peut écrire et ce qu’il ne peut pas</h4>
<ul>
  <li>Uniquement des fichiers de test, de ressources et de données : <code>.robot .resource .toml .yaml .yml .json .csv
      .tsv .txt .md</code>, jusqu’à 200 000 caractères chacun.</li>
  <li>Jamais de code de programme (par exemple <code>.py</code>), jamais <code>targets.toml</code>, <code>robot.toml</code>
      ou <code>pyproject.toml</code> (il peut les lire), rien dans un dossier commençant par un point, rien hors du dépôt.</li>
</ul>
<h4>Sessions sur le serveur</h4>
<ul>
  <li>Avant d’écrire, l’assistant regarde la vraie application dans une <strong>session</strong> : un navigateur headless
      (ou une connexion à une base de données) sur le serveur, contre une cible de la <strong>carte des cibles</strong> du
      dépôt. Il vérifie d’abord ce qui manque à l’environnement (le paquet du harness, la Browser library, ses navigateurs)
      et propose de l’installer.</li>
  <li>Démarrer une session est une approbation : <strong>Démarrer une session sur le serveur</strong>, avec la cible. Dans
      une session approuvée, étapes et observations s’exécutent sans demander, chacune vérifiée contre la carte des cibles :
      une étape qui quitte la cible est refusée. Aucune session ne démarre sans carte des cibles, et une étape qui ouvrirait
      un navigateur visible est refusée.</li>
  <li>Une observation donne au modèle un digest textuel avec des localisateurs vérifiés ; <strong>vous</strong> voyez une
      <strong>capture d’écran</strong> de la page dans la conversation. Les images ne sont jamais envoyées au modèle.</li>
  <li>La session s’exécute dans l’environnement virtuel de l’environnement du dépôt, avec ses variables. Elle se termine à
      l’arrêt, après le délai d’inactivité, avec sa conversation, quand la construction de tests est désactivée et quand le
      serveur s’arrête (les restes sont nettoyés au démarrage suivant).</li>
</ul>
<h4>Exécution à blanc et exécution</h4>
<ul>
  <li>Une <strong>exécution à blanc</strong> (dry run) de l’espace de travail se lance sans demander et trouve les erreurs de
      syntaxe et de keywords. Une modification qui ajoute du Python en ligne, un keyword <code>Import Library</code>/<code>Import
      Variables</code> ou un nouvel import Library ou Variables n’est pas exécutée à blanc sans approbation ; elle demande une exécution.</li>
  <li>Une <strong>exécution</strong> demande votre approbation (<strong>Exécuter les modifications de l’assistant</strong>), qui
      montre le diff exécuté. Le code et les fichiers qui pilotent une exécution (<code>targets.toml</code>,
      <code>robot.toml</code>, <code>pyproject.toml</code>) viennent de la copie de travail partagée, et seuls les fichiers de
      test, de ressources et de données viennent de l’espace de travail. Elle s’exécute toujours en sous-processus avec la
      garde d’exécution complète, et la conversation reprend avec le digest des échecs à sa fin.</li>
</ul>
<h4>Réparer une exécution en échec</h4>
<p>
  Une réparation part du digest des échecs de l’exécution, lit le test en échec, le reproduit dans une session si besoin,
  puis modifie, exécute à blanc et exécute dans l’espace de travail comme pour un nouveau test. L’assistant dit d’abord s’il
  tient l’échec pour un défaut du test ou de l’application ; pour l’application, il ne change rien et rapporte ce qu’il a
  trouvé. Une réparation est toujours un diff que vous acceptez. Appliquer un correctif d’auto-guérison est irréversible et
  approuvé séparément.
</p>`,
        tip: 'Un test construit dans une session est du Robot Framework ordinaire : approuvez-en une exécution avant d’accepter le diff.'
      },
      {
        id: 'assistant-browser-sessions',
        title: 'Sessions dans votre propre navigateur (extension)',
        content: `
<p>
  Quand le serveur ne peut pas afficher de navigateur ou ne peut pas joindre l’application, une session peut s’exécuter dans
  un onglet de <strong>votre</strong> navigateur grâce à l’<strong>extension Chrome RoboScope</strong>. L’assistant le propose
  quand le serveur indique qu’il ne peut pas afficher de navigateur, ou quand vous le demandez.
</p>
<ol>
  <li>Approuvez <strong>Démarrer une session dans votre propre navigateur</strong> dans le chat. La session attend alors un onglet.</li>
  <li>Ouvrez l’application dans un onglet, ouvrez l’extension RoboScope (connectée avec votre jeton d’API comme pour
      l’enregistreur) et <strong>attachez</strong> l’onglet à la session en attente. L’extension ne propose une session que pour
      un onglet dont l’adresse appartient à la cible de la session. L’onglet attaché est marqué.</li>
  <li>Les étapes de l’assistant s’exécutent maintenant dans cet onglet. <strong>Détachez</strong>-le à tout moment ; la session
      est alors terminée, et une nouvelle demande une nouvelle approbation.</li>
</ol>
<h4>Ce qui s’exécute dans votre navigateur</h4>
<p>
  Un sous-ensemble fixe de keywords de la Browser library : <code>Go To</code>, <code>Click</code>, <code>Fill Text</code>,
  <code>Type Text</code>, <code>Press Keys</code>, <code>Select Options By</code>, <code>Check Checkbox</code>,
  <code>Hover</code>, <code>Get Text</code>, <code>Get Attribute</code>, <code>Wait For Elements State</code>, plus
  l’observation et la capture d’écran. Tout autre keyword est refusé avec cette liste, et l’assistant en choisit un autre.
</p>
<h4>Gardes</h4>
<ul>
  <li>Le serveur vérifie chaque étape contre la carte des cibles et l’adresse de l’onglet ; l’extension vérifie l’adresse
      encore une fois avant d’agir. Un onglet qui a quitté la cible ne reçoit plus de commande.</li>
  <li><strong>Les secrets ne sont jamais envoyés à votre navigateur.</strong> Une étape qui a besoin d’une valeur secrète est
      refusée ; tapez le secret vous-même dans l’onglet.</li>
  <li>Le test écrit est du Robot Framework ordinaire et s’exécute plus tard sur le serveur. Le comportement dans l’extension
      peut différer de la Browser library dans des cas limites ; confirmez donc le test par une exécution avant de l’accepter.</li>
  <li>Une session en attente ou inactive se termine après le délai d’inactivité. Une session de navigateur continue après un
      redémarrage du serveur ou une coupure réseau : l’extension se reconnecte d’elle-même pendant une minute ; une étape en
      cours à ce moment-là ne se termine pas. Si elle ne se reconnecte pas, la session se termine.</li>
</ul>`
      },
      {
        id: 'assistant-publish',
        title: 'Publier une modification en pull request',
        content: `
<p>
  Quand l’espace de travail contient des modifications, l’assistant peut proposer <strong>Publier les modifications de
  l’assistant en pull request</strong>. C’est irréversible (cela pousse vers le dépôt distant) et demande sa propre approbation
  et le rôle Editor sur le dépôt.
</p>
<ul>
  <li>La branche est poussée sous <code>roboscope/assistant-c&lt;conversation&gt;-&lt;base&gt;</code> ; publier à nouveau
      depuis la même conversation met à jour la même branche et la même pull request.</li>
  <li>Avec un jeton d’hébergement sur GitHub ou GitLab, une pull request (merge request) est ouverte et la carte y renvoie
      (<strong>Ouvrir chez l’hébergeur</strong>).</li>
  <li>Sans jeton, un jeton contenu dans l’adresse de clonage est utilisé ; sinon seule la branche est poussée et la carte
      renvoie à la page de comparaison. Sur un hébergeur inconnu, vous obtenez le nom de la branche.</li>
  <li>Un dossier local ou un dépôt sans remote ne peut pas être publié.</li>
</ul>
<h4>Le jeton d’hébergement</h4>
<p>
  Dans <strong>Projets</strong>, le bouton <strong>Hébergement</strong> d’un dépôt Git (rôle Editor) définit le type
  d’hébergeur (détecté depuis l’adresse pour github.com et gitlab.com) et un jeton d’accès. Le jeton est stocké chiffré,
  jamais réaffiché (<em>Un jeton est enregistré. Il n’est jamais affiché.</em>), peut être supprimé, n’est envoyé qu’en HTTPS
  à cet hébergeur et est masqué comme un secret. L’assistant ne peut ni le lire ni le définir.
</p>`
      },
      {
        id: 'assistant-unattended-repair',
        title: 'Réparation sans surveillance',
        content: `
<p>
  Un test qui échoue la nuit peut arriver le matin sous forme de pull request. Quand une exécution <strong>planifiée</strong>
  ou <strong>déclenchée par un webhook Git</strong> d’un dépôt échoue, et que la réparation est activée pour ce dépôt,
  l’assistant tente de réparer le test sans personne présente.
</p>
<h4>L’activer</h4>
<ol>
  <li>Un administrateur active le flag <code>assistantUnattendedRepair</code> (l’Assistant, la construction de tests et un
      fournisseur autorisé doivent être disponibles).</li>
  <li>Le dépôt a besoin d’une <strong>carte des cibles</strong>.</li>
  <li>Un éditeur du dépôt ouvre <strong>Projets &gt; Hébergement</strong> et clique sur <strong>Activer (en mon nom)</strong>. Les
      réparations agissent alors avec les droits de cette personne ; tout éditeur peut la désactiver. Si cette personne est
      désactivée ou perd le rôle Editor, les réparations sont refusées et le refus est audité ; l’interrupteur reste activé
      et montre au nom de qui il agit.</li>
</ol>
<h4>Ce qu’elle peut faire (l’enveloppe)</h4>
<p>
  Des actions de lecture, les outils de fichiers de l’espace de travail de ce dépôt, une exécution à blanc, une session
  headless sur le serveur contre une cible de la carte, et des exécutions de l’espace de travail. Cet ensemble est fixé dans le code.
</p>
<h4>Ce qu’elle ne fait jamais</h4>
<ul>
  <li>Elle ne fusionne jamais et ne modifie jamais la copie de travail partagée.</li>
  <li>Elle ne propose rien à approuver, n’installe aucun paquet, ne modifie aucun environnement et ne touche aucun autre
      dépôt ; elle fait un rapport à la place.</li>
  <li>Avant toute exécution, la modification est vérifiée : aucun import Library, Resource ou Variables ajouté ou modifié,
      aucun keyword qui évalue des expressions ou exécute du code (comme <code>Evaluate</code> ou <code>Should Be True</code>,
      ou les keywords des bibliothèques Process et OperatingSystem), pas de Python en ligne. Une modification qui échoue à la
      vérification termine la réparation sans proposition.</li>
  <li>Une exécution sur une branche de réparation ou de l’assistant, une exécution de l’espace de travail ou une exécution
      déjà réparée ne déclenche jamais une autre réparation.</li>
</ul>
<h4>Verdicts et résultats</h4>
<ul>
  <li><strong>Défaut du test</strong> &mdash; proposé seulement si la dernière exécution du test modifié a fait passer les tests
      en échec : sous forme de <strong>pull request</strong>, sinon de <strong>branche poussée</strong> avec un lien, sinon (pas de
      remote) de modification <strong>en attente</strong> dans l’espace de travail de la conversation, que vous acceptez en le
      demandant à l’assistant.</li>
  <li><strong>Défaut de l’application</strong> &mdash; rien n’est modifié ; la conversation dit ce qui a été trouvé.</li>
  <li><strong>Réparation impossible</strong>, <strong>non proposée</strong> (le test modifié n’a pas passé) ou
      <strong>arrêtée</strong> (une limite, des droits perdus) &mdash; rien n’est proposé ; la conversation dit pourquoi.</li>
</ul>
<h4>Limites</h4>
<p>
  Jetons par réparation (<code>assistant_repair_tokens</code>, 200 000), réparations par dépôt et par jour
  (<code>assistant_repairs_per_repo_day</code>, 3, UTC) et minutes par réparation (<code>assistant_repair_minutes</code>, 30).
  Une seule réparation s’exécute à la fois sur l’instance ; les autres attendent.
</p>
<h4>Où arrive le résultat</h4>
<ul>
  <li>Une notification <em>Réparation sans surveillance terminée</em> dans votre navigateur ouvert.</li>
  <li>La conversation, enregistrée comme la vôtre et marquée <strong>Sans surveillance</strong> : lisez ce qu’elle a fait et
      poursuivez-la vous-même.</li>
  <li>L’événement webhook <code>repair.finished</code> avec le lien, et le journal d’audit (<code>repair_started</code>,
      <code>repair_refused</code>, <code>repair_finished</code>, chaque appel d’outil).</li>
</ul>
<p>
  <strong>Limite :</strong> la vérification de la modification est statique. Elle ne voit pas un nom de keyword assemblé à
  l’exécution et passé à un keyword utilisateur déjà existant ; restent alors la garde d’exécution complète et la personne
  qui relit la pull request.
</p>`
      },
      {
        id: 'assistant-autonomous-building',
        title: 'Construction autonome',
        content: `
<p>
  Construire un test demande beaucoup d’approbations : la session, chaque exécution du test modifié. Avec la
  <strong>construction autonome</strong> activée pour une conversation, l’assistant construit le test seul et
  vous demande une fois, sur le diff.
</p>
<h4>Ce qui s’exécute sans demander</h4>
<ul>
  <li>Démarrer et terminer une session vers une cible de la carte des cibles du dépôt, ses étapes et observations.</li>
  <li>Écrire des fichiers de l’espace de travail, les exécutions à blanc, afficher le diff.</li>
  <li>Les exécutions de l’espace de travail, après la vérification des modifications de la réparation sans
      surveillance : aucun import ajouté, aucun mot-clé qui évalue des expressions ou exécute du code, des
      fichiers ou des processus, aucun mot-clé choisi à l’exécution, pas de Python en ligne. Une modification
      refusée par la vérification n’est pas exécutée : son exécution attend votre approbation, et la carte
      dit pourquoi. Dans une session, une étape avec un tel mot-clé est refusée.</li>
  <li>Un plan dont toutes les étapes appartiennent à cette liste.</li>
</ul>
<p>
  Toutes les autres vérifications restent : la carte des cibles, le masquage des secrets, les types de fichiers
  autorisés, les budgets, les étapes par réponse, la limite de sessions et les rôles. Une telle action apparaît
  dans la conversation comme <em>Fait automatiquement</em> et dans le journal d’audit comme approuvée par vous,
  automatiquement.
</p>
<h4>Ce qui demande toujours</h4>
<ul>
  <li>Accepter l’espace de travail dans le projet et le publier en pull request.</li>
  <li>Tout ce qui est irréversible, et toute autre action : paramètres, webhooks, dépôts, environnements,
      installations de paquets, exécutions du dépôt lui-même.</li>
</ul>
<p>
  Le résultat est donc un test terminé dont la dernière exécution a réussi, dans l’espace de travail ; vous lisez
  le diff et l’approuvez une fois. RoboScope le vérifie lui-même : dans ce mode, l’assistant ne peut proposer
  l’acceptation qu’après une exécution réussie d’exactement cette modification, et la carte avertit quand les tests
  vérifient moins qu’avant.
</p>
<h4>Réparer une exécution échouée</h4>
<p>
  Une exécution échouée a le bouton <strong>Réparer automatiquement</strong>. Il ouvre une conversation où l’assistant
  trouve la cause, modifie le test dans son espace de travail et l’exécute jusqu’à ce qu’il réussisse. La première
  réparation d’un projet demande aussi la carte des cibles : les adresses que ses tests peuvent ouvrir.
</p>
<h4>Activer et désactiver</h4>
<ul>
  <li>Un administrateur active le flag <code>assistantAutonomousBuilding</code> (la construction de tests doit
      aussi être active). Le rôle requis est fixé par <code>features.assistantAutonomousBuilding.role</code>
      (<strong>Editor</strong> par défaut).</li>
  <li>Cochez <strong>Mode automatique</strong> près de la saisie, sur la page d’accueil ou dans une conversation.
      Chaque nouvelle conversation commence sans ; l’assistant ne peut jamais l’activer lui-même.</li>
  <li>Tant qu’elle est active, un avis reste au-dessus de la saisie avec <strong>Désactiver</strong> : dès
      l’action suivante, il demande de nouveau. <strong>Arrêter</strong> termine la réponse comme toujours.</li>
</ul>
<p>
  <strong>Limite :</strong> la vérification des modifications est statique (voir <em>Réparation sans
  surveillance</em>) ; le garde sur toute l’exécution et votre lecture du diff avant de l’accepter restent les
  protections.
</p>`
      },
      {
        id: 'assistant-recording-desktop',
        title: 'Enregistrer dans le chat et piloter des programmes Windows',
        content: `
<h4>Enregistrer un test dans le chat</h4>
<ol>
  <li>Écrivez par exemple : <em>Enregistre un test de la connexion dans le projet Shop.</em> Pour un programme Windows,
      nommez le programme.</li>
  <li>Cliquez sur <strong>Démarrer l'enregistrement</strong> sur la carte et faites ce que le test doit faire. Les étapes
      apparaissent sur la carte ; supprimez les inutiles avec ×.</li>
  <li>Cliquez sur <strong>Arrêter et enregistrer</strong>. L'enregistrement est dans l'espace de travail de la conversation,
      pas encore dans le projet. L'assistant l'exécute et le corrige jusqu'à ce qu'il réussisse.</li>
</ol>
<p>L'assistant peut seulement proposer un enregistrement, jamais le démarrer.</p>
<h4>Laisser l'assistant piloter des programmes Windows</h4>
<p>
  L'assistant peut piloter un programme Windows sur l'ordinateur où tourne RoboScope, avec sa souris et son clavier. Il faut :
</p>
<ul>
  <li>Le flag <code>assistantDesktop</code>, activé par un administrateur (la construction de tests doit aussi être active).</li>
  <li>Le programme dans la carte des cibles, sous <strong>Programmes Windows</strong>. Les shells et interpréteurs sont refusés.</li>
  <li><code>robotframework-platynui</code> dans l'environnement du projet. S'il manque, l'assistant propose de l'installer.</li>
  <li>Votre approbation de chaque session dans un navigateur sur cet ordinateur, même en mode auto.</li>
</ul>
<p>
  Tant que la session est active, un avis au-dessus de la saisie l'indique, avec un bouton <strong>Terminer</strong>.
  L'assistant n'atteint que les programmes indiqués et ne lit jamais le contenu d'un champ de mot de passe. Quand l'écran est
  verrouillé, Windows n'accepte ni clics ni touches.
</p>
<h4>Tout accepter d'un coup</h4>
<ul>
  <li><strong>Tout accepter</strong> apparaît quand plusieurs actions attendent et approuve toutes celles affichées. Le
      bouton indique combien sont irréversibles.</li>
  <li><strong>Toujours reprendre directement les modifications réussies</strong> est une case du mode auto. Une modification
      entre alors dans le projet sans clic quand sa dernière exécution a réussi et que ses tests ne vérifient pas moins
      qu'avant. Sinon l'assistant demande comme avant. La publication et tout le reste demandent toujours.</li>
</ul>`
      },
      {
        id: 'assistant-webhooks',
        title: 'Actions de webhook dans le chat',
        content: `
<p>
  Un webhook envoie des données d’exécution hors de l’instance. Créer, modifier, supprimer et tester des webhooks via le chat
  est donc désactivé tant qu’un administrateur n’a pas activé <code>assistantWebhooks</code>. Le rôle requis est défini par
  <code>features.assistantWebhooks.role</code> (par défaut <strong>Admin</strong>).
</p>
<ul>
  <li>Tant que c’est désactivé, ou que votre rôle est sous le plancher, l’assistant le dit et renvoie à
      <strong>Paramètres &gt; Webhooks</strong>, où vous pouvez le faire vous-même. Un refus sous le plancher est audité.</li>
  <li>Une fois activé, chaque action de webhook est irréversible et demande sa propre approbation.</li>
  <li>Le secret de signature n’est jamais défini via le chat ; la carte avertit que le webhook envoie sans signature tant que
      vous n’en avez pas défini un dans la vue des webhooks.</li>
</ul>`
      },
      {
        id: 'assistant-admin',
        title: 'Administration : flags, limites et fournisseurs',
        content: `
<p>
  Chaque partie de l’Assistant est derrière un feature flag <strong>désactivé</strong> après l’installation ou la mise à jour.
  Réglez-les sous <strong>Paramètres &gt; IA &amp; Assistant</strong>, où chaque interrupteur est suivi de son rôle minimal et de ses limites, ou verrouillez-les par une variable
  d’environnement (voir <em>Gouvernance des fonctionnalités</em>).
</p>
<table>
  <thead><tr><th>Flag</th><th>Variable d’environnement</th><th>Plancher de rôle (défaut)</th><th>Active</th></tr></thead>
  <tbody>
    <tr><td><code>assistant</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT</code></td><td><code>features.assistant.role</code> (viewer)</td><td>La saisie, les conversations et les actions de l’application</td></tr>
    <tr><td><code>assistantWebhooks</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_WEBHOOKS</code></td><td><code>features.assistantWebhooks.role</code> (admin)</td><td>Les actions de webhook dans le chat</td></tr>
    <tr><td><code>assistantTestBuilding</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING</code></td><td><code>features.assistantTestBuilding.role</code> (editor)</td><td>Les sessions sur le serveur et dans le navigateur, exécutions à blanc et exécutions de l’espace de travail</td></tr>
    <tr><td><code>assistantUnattendedRepair</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_UNATTENDED_REPAIR</code></td><td>aucun ; l’interrupteur par dépôt demande un éditeur</td><td>La réparation sans surveillance</td></tr>
    <tr><td><code>assistantAutonomousBuilding</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_AUTONOMOUS_BUILDING</code></td><td><code>features.assistantAutonomousBuilding.role</code> (editor)</td><td>Construction autonome dans une conversation : sessions et exécutions de l’espace de travail sans approbation individuelle</td></tr>
    <tr><td><code>assistantDesktop</code></td><td><code>ROBOSCOPE_FEATURE_ASSISTANT_DESKTOP</code></td><td>aucun ; chaque session demande une approbation sur cet ordinateur</td><td>Sessions sur le bureau : l'assistant pilote un programme Windows de la carte des cibles</td></tr>
  </tbody>
</table>
<p>
  Un plancher qui n’est pas un rôle valide ferme la fonction. Chaque action vérifie en plus son propre rôle (par exemple
  Editor sur le dépôt pour accepter un diff).
</p>
<h4>Budgets et limites (catégorie <code>ai</code>)</h4>
<table>
  <thead><tr><th>Paramètre</th><th>Défaut</th><th>Signification</th></tr></thead>
  <tbody>
    <tr><td><code>assistant_tokens_per_conversation</code></td><td>200000</td><td>Budget de jetons d’une conversation (0 = sans limite)</td></tr>
    <tr><td><code>assistant_tokens_per_user_day</code></td><td>1000000</td><td>Jetons par utilisateur et par jour, UTC (0 = sans limite)</td></tr>
    <tr><td><code>assistant_steps_per_answer</code></td><td>40</td><td>Appels au modèle par réponse avant l’arrêt de l’assistant</td></tr>
    <tr><td><code>assistant_sessions_max</code></td><td>3</td><td>Sessions simultanées sur toute l’instance</td></tr>
    <tr><td><code>assistant_session_idle_minutes</code></td><td>15</td><td>Minutes après lesquelles une session inutilisée se termine</td></tr>
    <tr><td><code>assistant_repair_tokens</code></td><td>200000</td><td>Budget de jetons d’une réparation sans surveillance</td></tr>
    <tr><td><code>assistant_repairs_per_repo_day</code></td><td>3</td><td>Réparations sans surveillance par dépôt et par jour, UTC</td></tr>
    <tr><td><code>assistant_repair_minutes</code></td><td>30</td><td>Minutes après lesquelles une réparation se termine</td></tr>
  </tbody>
</table>
<h4>Fournisseurs</h4>
<ul>
  <li>Le fournisseur de modèle est une destination sortante. Sous <strong>Paramètres &gt; IA &amp; Assistant</strong>, un
      administrateur autorise chaque fournisseur (<em>L’assistant peut envoyer les conversations à ce fournisseur</em>). Sans
      fournisseur autorisé, l’Assistant est désactivé.</li>
  <li>Seul un modèle capable d’appeler des outils peut piloter l’Assistant ; cochez-le (<em>Le modèle peut appeler des
      outils</em>). Un modèle local derrière Ollama ou un endpoint compatible OpenAI garde la conversation dans votre réseau.</li>
  <li>Les appels sortants respectent <code>INSECURE_TLS</code>. Le même onglet montre la consommation de jetons par utilisateur.</li>
</ul>
<h4>Un seul processus</h4>
<p>
  RoboScope s’exécute en exactement <strong>un processus serveur</strong> : démarrez uvicorn sans <code>--workers</code> (ou avec
  <code>--workers 1</code>), une instance par base de données. Le travail en arrière-plan, les notifications et les sessions de
  navigateur vivent dans ce processus. Une conversation bloquée se libère d’elle-même après trois minutes.
</p>`
      }
    ]
  },

  // ─── 3. D\u00E9p\u00F4ts ──────────────────────────────────────────────────
  {
    id: 'repositories',
    title: 'D\u00E9p\u00F4ts',
    icon: '\u{1F4C1}',
    subsections: [
      {
        id: 'repos-overview',
        title: 'Gestion des d\u00E9p\u00F4ts',
        content: `
<p>
  La page <strong>D\u00E9p\u00F4ts</strong> permet d\u2019enregistrer et de g\u00E9rer vos d\u00E9p\u00F4ts de
  tests Robot Framework. RoboScope prend en charge deux types de d\u00E9p\u00F4ts\u00A0:
</p>
<ul>
  <li><strong>D\u00E9p\u00F4ts Git</strong> &mdash; Clon\u00E9s depuis une URL distante, avec s\u00E9lection de branche et fonctionnalit\u00E9s de synchronisation.</li>
  <li><strong>Dossiers locaux</strong> &mdash; Pointant vers un r\u00E9pertoire sur le syst\u00E8me de fichiers du serveur.</li>
</ul>
<p>
  Toutes les donn\u00E9es des d\u00E9p\u00F4ts sont stock\u00E9es dans le r\u00E9pertoire <code>WORKSPACE_DIR</code>
  (par d\u00E9faut\u00A0: <code>~/.roboscope/workspace</code>). Seuls les utilisateurs avec le r\u00F4le
  <strong>Editor</strong> ou sup\u00E9rieur peuvent ajouter, modifier ou supprimer des d\u00E9p\u00F4ts.
</p>`
      },
      {
        id: 'add-git-repo',
        title: 'Ajouter un d\u00E9p\u00F4t Git',
        content: `
<p>Pour ajouter un d\u00E9p\u00F4t Git, cliquez sur le bouton <strong>Ajouter un d\u00E9p\u00F4t</strong> et remplissez le formulaire\u00A0:</p>
<ol>
  <li>S\u00E9lectionnez <strong>Git</strong> comme type de d\u00E9p\u00F4t.</li>
  <li>Saisissez l\u2019<strong>URL du d\u00E9p\u00F4t</strong> (HTTPS ou SSH). Exemple\u00A0: <code>https://github.com/org/tests.git</code></li>
  <li>Sp\u00E9cifiez la <strong>branche</strong> \u00E0 cloner (par d\u00E9faut\u00A0: <code>main</code>).</li>
  <li>Fournissez \u00E9ventuellement un <strong>nom d\u2019affichage</strong>. S\u2019il est laiss\u00E9 vide, le nom est d\u00E9duit de l\u2019URL.</li>
  <li>Cliquez sur <strong>Cr\u00E9er</strong>.</li>
</ol>
<p>
  RoboScope utilise <em>GitPython</em> pour cloner le d\u00E9p\u00F4t dans le r\u00E9pertoire de travail.
  L\u2019op\u00E9ration de clonage s\u2019ex\u00E9cute en t\u00E2che de fond, vous verrez donc un statut
  <code>pending</code> jusqu\u2019\u00E0 son ach\u00E8vement. Une fois le clonage termin\u00E9, le d\u00E9p\u00F4t
  devient disponible dans les vues Explorateur et Ex\u00E9cution.
</p>
<p>
  Le nom devient le dossier du clone ; il doit donc \u00EAtre un simple nom de dossier : ni <code>/</code> ni <code>..</code>,
  aucun de <code>* ? " &lt; &gt; |</code>. Un nom dont le dossier est d\u00E9j\u00E0 utilis\u00E9 par un autre d\u00E9p\u00F4t (m\u00EAme \u00E0 la casse pr\u00E8s)
  est refus\u00E9.
</p>`,
        tip: 'Pour les d\u00E9p\u00F4ts priv\u00E9s via HTTPS, incluez les identifiants dans l\u2019URL ou configurez les cl\u00E9s SSH sur le serveur.'
      },
      {
        id: 'add-local-repo',
        title: 'Ajouter un dossier local',
        content: `
<p>
  Si vos suites de tests se trouvent d\u00E9j\u00E0 sur le syst\u00E8me de fichiers du serveur,
  vous pouvez les enregistrer en tant que d\u00E9p\u00F4t <strong>Local</strong>\u00A0:
</p>
<ol>
  <li>S\u00E9lectionnez <strong>Local</strong> comme type de d\u00E9p\u00F4t.</li>
  <li>Saisissez le <strong>chemin</strong> absolu vers le r\u00E9pertoire contenant vos fichiers <code>.robot</code>.</li>
  <li>Fournissez un <strong>nom d\u2019affichage</strong>.</li>
  <li>Cliquez sur <strong>Cr\u00E9er</strong>.</li>
</ol>
<p>
  Les d\u00E9p\u00F4ts locaux ne prennent pas en charge les fonctions de synchronisation ou de
  synchronisation automatique car ils r\u00E9f\u00E9rencent un r\u00E9pertoire en direct. Toute modification
  apport\u00E9e aux fichiers sur le disque est imm\u00E9diatement refl\u00E9t\u00E9e dans l\u2019Explorateur.
</p>`
      },
      {
        id: 'sync-autosync',
        title: 'Synchronisation, enregistrement & branches',
        content: `
<p>
  Les d\u00E9p\u00F4ts Git peuvent \u00EAtre synchronis\u00E9s pour r\u00E9cup\u00E9rer les derni\u00E8res modifications depuis le serveur distant\u00A0:
</p>
<ul>
  <li><strong>Synchronisation manuelle</strong> &mdash; Cliquez sur le bouton <strong>Sync</strong> sur une ligne de d\u00E9p\u00F4t. Cela effectue un <code>git pull</code> sur la branche configur\u00E9e.</li>
  <li><strong>Synchronisation automatique</strong> &mdash; Activez le commutateur de synchronisation automatique pour un d\u00E9p\u00F4t. Lorsqu\u2019il est activ\u00E9, RoboScope r\u00E9cup\u00E8re automatiquement les modifications \u00E0 un intervalle configurable avant chaque ex\u00E9cution de test.</li>
</ul>
<p>
  Le statut de synchronisation est indiqu\u00E9 par un horodatage montrant la derni\u00E8re
  synchronisation r\u00E9ussie. Si une synchronisation \u00E9choue (par exemple en cas de conflit
  de fusion), un badge d\u2019erreur appara\u00EEt \u00E0 c\u00F4t\u00E9 du nom du d\u00E9p\u00F4t.
</p>
<h4>Enregistrer vos modifications</h4>
<p>
  Le bouton <strong>Enregistrer N modifications</strong> de l\u2019Explorateur ouvre
  une fen\u00EAtre listant les fichiers modifi\u00E9s&nbsp;: cochez ceux \u00E0 publier,
  saisissez un message de commit, puis enregistrez (commit + push). Cliquez sur
  <strong>Voir les modifications</strong> \u00E0 c\u00F4t\u00E9 d\u2019un fichier pour
  afficher son diff par rapport au dernier commit (lignes ajout\u00E9es en vert,
  supprim\u00E9es en rouge). Les nouveaux fichiers apparaissent enti\u00E8rement
  ajout\u00E9s, les fichiers supprim\u00E9s enti\u00E8rement retir\u00E9s&nbsp;; les
  fichiers binaires n\u2019ont pas de diff texte et les tr\u00E8s gros diffs sont
  tronqu\u00E9s \u00E0 200&nbsp;Ko. L\u2019aper\u00E7u ne modifie pas la s\u00E9lection.
</p>`,
        tip: 'La synchronisation automatique garantit que vous testez toujours le code le plus r\u00E9cent. Auto-Sync ex\u00E9cute maintenant un git pull en arri\u00E8re-plan toutes les sync_interval_minutes (15 min par d\u00E9faut), via un planificateur qui tique toutes les 5 min.'
      },
      {
        id: 'branch-switching',
        title: 'Changement de branche et auto-synchronisation',
        content: `
<h4>Changement de branche</h4>
<p>
  Chaque carte de projet Git affiche un <strong>menu d\u00E9roulant de branche</strong> qui
  vous permet de basculer entre les branches disponibles. S\u00E9lectionnez une branche
  diff\u00E9rente pour la r\u00E9cup\u00E9rer. Ceci est utile pour tester des branches de
  fonctionnalit\u00E9s ou comparer les r\u00E9sultats entre branches.
</p>
<h4>Case \u00E0 cocher Auto-Sync</h4>
<p>
  La case <strong>Auto-Sync</strong> sur chaque carte de projet contr\u00F4le si le d\u00E9p\u00F4t
  est automatiquement synchronis\u00E9 avant les ex\u00E9cutions de tests. Activez-la pour les
  flux CI/CD o\u00F9 vous souhaitez toujours tester le code le plus r\u00E9cent.
</p>
<h4>Synchro avant ex\u00E9cution</h4>
<p>
  Activez <strong>Synchro avant ex\u00E9cution</strong> sur un d\u00E9p\u00F4t lorsque
  chaque ex\u00E9cution doit utiliser le tout dernier commit. RoboScope effectue un
  <code>git pull</code> synchrone juste avant le d\u00E9marrage du runner, avec un
  timeout de 60&nbsp;s. Cette option est d\u00E9sactiv\u00E9e par d\u00E9faut et ajoute
  quelques secondes par ex\u00E9cution&nbsp;; elle se combine avec Auto-Sync &mdash;
  vous pouvez activer l&rsquo;une, l&rsquo;autre, les deux ou aucune.
</p>
<p>
  Si le pull \u00E9choue (r\u00E9seau, conflit, timeout), l&rsquo;ex\u00E9cution
  d\u00E9marre tout de m\u00EAme avec l&rsquo;\u00E9tat sur le disque. L&rsquo;erreur
  est logu\u00E9e et le prochain Auto-Sync r\u00E9essaiera.
</p>`
      },
      {
        id: 'library-check',
        title: 'V\u00E9rification des biblioth\u00E8ques (Gestionnaire de paquets)',
        content: `
<p>
  La fonctionnalit\u00E9 <strong>V\u00E9rification des biblioth\u00E8ques</strong> analyse les fichiers
  <code>.robot</code> et <code>.resource</code> d\u2019un d\u00E9p\u00F4t pour rep\u00E9rer les imports
  <code>Library</code> et v\u00E9rifie si les paquets Python correspondants sont install\u00E9s
  dans un environnement s\u00E9lectionn\u00E9.
</p>
<h4>Comment l\u2019utiliser</h4>
<ol>
  <li>Sur la page <strong>D\u00E9p\u00F4ts</strong>, cliquez sur le bouton <strong>V\u00E9rification des biblioth\u00E8ques</strong> sur une carte de d\u00E9p\u00F4t.</li>
  <li>S\u00E9lectionnez un <strong>Environnement</strong> dans la liste d\u00E9roulante (pr\u00E9-rempli avec l\u2019environnement par d\u00E9faut du d\u00E9p\u00F4t si d\u00E9fini).</li>
  <li>Cliquez sur <strong>Analyser</strong> pour lancer l\u2019analyse du d\u00E9p\u00F4t.</li>
</ol>
<h4>R\u00E9sultats</h4>
<p>Les r\u00E9sultats de l\u2019analyse affichent un tableau avec chaque biblioth\u00E8que et son statut\u00A0:</p>
<ul>
  <li><strong>Install\u00E9e</strong> (vert) &mdash; Le paquet PyPI de la biblioth\u00E8que est install\u00E9 dans l\u2019environnement, avec la version affich\u00E9e.</li>
  <li><strong>Manquante</strong> (rouge) &mdash; La biblioth\u00E8que est utilis\u00E9e dans les fichiers de test mais n\u2019est pas install\u00E9e. Un bouton <strong>Installer</strong> appara\u00EEt pour une installation en un clic.</li>
  <li><strong>Int\u00E9gr\u00E9e</strong> (gris) &mdash; La biblioth\u00E8que fait partie de la biblioth\u00E8que standard de Robot Framework (par ex. Collections, String, BuiltIn) et ne n\u00E9cessite pas d\u2019installation.</li>
</ul>
<h4>Installer les biblioth\u00E8ques manquantes</h4>
<p>
  Cliquez sur <strong>Installer</strong> \u00E0 c\u00F4t\u00E9 d\u2019une biblioth\u00E8que manquante pour l\u2019installer
  dans l\u2019environnement s\u00E9lectionn\u00E9. Utilisez <strong>Installer toutes les manquantes</strong>
  pour installer toutes les biblioth\u00E8ques manquantes en une fois. L\u2019installation utilise la
  gestion de paquets existante (pip install) et s\u2019ex\u00E9cute en arri\u00E8re-plan.
</p>
<h4>Environnement par d\u00E9faut</h4>
<p>
  Chaque d\u00E9p\u00F4t peut avoir un <strong>environnement par d\u00E9faut</strong> assign\u00E9. D\u00E9finissez-le
  lors de l\u2019ajout d\u2019un d\u00E9p\u00F4t ou ult\u00E9rieurement via les param\u00E8tres du d\u00E9p\u00F4t. L\u2019environnement
  par d\u00E9faut est pr\u00E9-s\u00E9lectionn\u00E9 lors de l\u2019ouverture du dialogue de v\u00E9rification des biblioth\u00E8ques.
</p>`,
        tip: 'Lancez une v\u00E9rification des biblioth\u00E8ques apr\u00E8s avoir clon\u00E9 un nouveau d\u00E9p\u00F4t pour identifier et installer rapidement toutes les d\u00E9pendances requises.'
      },
      {
        id: 'project-environment',
        title: 'Environnement du projet',
        content: `
<p>
  Chaque projet peut avoir un <strong>environnement par d\u00E9faut</strong> assign\u00E9. Cet
  environnement est utilis\u00E9 automatiquement lors du lancement des ex\u00E9cutions de tests
  depuis le projet et est pr\u00E9-s\u00E9lectionn\u00E9 dans le dialogue de v\u00E9rification des biblioth\u00E8ques.
</p>
<h4>S\u00E9lectionner un environnement</h4>
<p>
  Sur la page <strong>Projets</strong>, chaque carte de projet affiche une liste d\u00E9roulante
  d\u2019environnements. S\u00E9lectionnez un environnement dans la liste pour l\u2019assigner au projet.
  La modification est enregistr\u00E9e imm\u00E9diatement.
</p>
<p>
  Si un environnement par d\u00E9faut syst\u00E8me a \u00E9t\u00E9 configur\u00E9, il est automatiquement
  pr\u00E9-s\u00E9lectionn\u00E9 lors de l\u2019ajout de nouveaux projets.
</p>`,
        tip: 'Assignez le bon environnement \u00E0 chaque projet pour \u00E9viter les erreurs \u00AB\u00A0biblioth\u00E8que manquante\u00A0\u00BB lors de l\u2019ex\u00E9cution des tests.'
      },
      {
        id: 'bulk-operations',
        title: 'S\u00E9lection et suppression en masse',
        content: `
<p>
  La page D\u00E9p\u00F4ts prend en charge les op\u00E9rations en masse pour une gestion efficace\u00A0:
</p>
<ul>
  <li>Utilisez les <strong>cases \u00E0 cocher</strong> sur chaque ligne pour s\u00E9lectionner plusieurs d\u00E9p\u00F4ts.</li>
  <li>Une case <strong>Tout s\u00E9lectionner</strong> dans l\u2019en-t\u00EAte du tableau permet de basculer tous les \u00E9l\u00E9ments.</li>
  <li>Une fois s\u00E9lectionn\u00E9s, cliquez sur le bouton <strong>Supprimer la s\u00E9lection</strong> (r\u00F4le <strong>Editor+</strong> requis).</li>
  <li>Un dialogue de confirmation affichera la liste des d\u00E9p\u00F4ts \u00E0 supprimer.</li>
</ul>
<p>
  <strong>Attention\u00A0:</strong> La suppression d\u2019un d\u00E9p\u00F4t le retire de RoboScope et supprime
  les donn\u00E9es de l\u2019espace de travail clon\u00E9 (un dossier local reste sur le disque). Ses ex\u00E9cutions,
  rapports (fichiers compris), planifications, enregistrements et statistiques sont \u00E9galement supprim\u00E9s.
  Tant qu\u2019une de ses ex\u00E9cutions est en attente ou en cours, le d\u00E9p\u00F4t ne peut pas \u00EAtre supprim\u00E9\u00A0:
  annulez d\u2019abord l\u2019ex\u00E9cution.
</p>`
      },
      {
        id: 'target-map',
        title: 'Carte des cibles',
        content: `
<p>
  La <strong>carte des cibles</strong> recense les applications (cibles) que les sessions et les exécutions gardées peuvent
  toucher. C’est le fichier <code>targets.toml</code> à la racine du dépôt, celui que lisent la CLI du harness et les agents
  de code externes. Cliquez sur <strong>Carte des cibles</strong> sur un dépôt pour la modifier dans un formulaire ; aucune
  connaissance du format de fichier n’est nécessaire.
</p>
<h4>Champs par cible</h4>
<ul>
  <li><strong>Nom</strong> &mdash; lettres, chiffres, <code>_</code> et <code>-</code>.</li>
  <li><strong>Technologie</strong> (<code>web</code>, <code>database</code>, <code>api</code>, &hellip;),
      <strong>Bibliothèque</strong> et <strong>Mode d’accès</strong>.</li>
  <li><strong>Adresses autorisées</strong>, une par ligne : <code>host</code>, <code>host:port</code> ou une URL ; <code>*</code>
      correspond à une partie d’un nom d’hôte (<code>*.shop.test</code>) ; <code>file:CHEMIN</code> désigne un fichier SQLite
      du dépôt.</li>
  <li><strong>Noms des secrets</strong> &mdash; uniquement les <em>noms</em> de variables d’environnement, jamais leurs
      valeurs. Définissez les valeurs comme variables secrètes de l’environnement où les tests s’exécutent.</li>
  <li><strong>Autoriser les instructions d’écriture</strong> &mdash; pour une cible base de données, par exemple pour le nettoyage.</li>
</ul>
<p>
  <strong>Enregistrer</strong> (rôle Editor sur le dépôt ; les autres peuvent lire le formulaire) valide toute la carte avec le
  chargeur du harness et l’écrit dans la copie de travail comme modification non commitée, comme une édition dans
  l’Explorateur. Une carte invalide est refusée avec la raison (par exemple
  <em>shop.addresses: 'http://' is not an address</em>) et rien n’est écrit. Les commentaires d’un fichier écrit à la main ne
  sont pas conservés ; le formulaire avertit avant d’enregistrer, et modifier targets.toml dans l’Explorateur les garde. Quand l’assistant propose de remplacer la carte, cela est approuvé séparément.
</p>
<h4>Ce qu’une carte change pour les exécutions</h4>
<ul>
  <li>Tant qu’un dépôt a une carte des cibles, ses exécutions sont <strong>gardées</strong> : avant qu’un keyword de
      bibliothèque ne s’exécute, l’adresse qu’il touche est vérifiée contre la carte ; un keyword qui atteint une adresse non
      listée termine l’exécution en nommant keyword et adresse. Sans carte, les exécutions ne sont pas gardées.</li>
  <li>Le runner <strong>Docker</strong> refuse une exécution dont le répertoire contient une carte des cibles (le conteneur ne
      peut pas charger la garde) ; utilisez le runner subprocess.</li>
  <li>Les sessions de l’assistant ont besoin d’une carte des cibles et y restent ; de même pour la réparation sans surveillance.</li>
</ul>`,
        tip: 'La première cible active la garde des exécutions du dépôt : listez toutes les adresses que vos tests existants atteignent, sinon leurs exécutions se terminent refusées.'
      }
    ]
  },

  // ─── 4. Explorateur ───────────────────────────────────────────────
  {
    id: 'explorer',
    title: 'Explorateur',
    icon: '\u{1F50D}',
    subsections: [
      {
        id: 'file-tree',
        title: 'Navigation dans l\u2019arborescence de fichiers',
        content: `
<p>
  L\u2019<strong>Explorateur</strong> fournit un navigateur de fichiers pour parcourir le contenu
  de vos d\u00E9p\u00F4ts. Le panneau de gauche affiche une arborescence hi\u00E9rarchique de r\u00E9pertoires
  et de fichiers. Vous pouvez\u00A0:
</p>
<ul>
  <li>D\u00E9plier et replier les r\u00E9pertoires en cliquant sur l\u2019ic\u00F4ne de dossier ou la fl\u00E8che.</li>
  <li>Cliquer sur un fichier pour l\u2019ouvrir dans le panneau d\u2019\u00E9dition \u00E0 droite.</li>
  <li>Les ic\u00F4nes de fichiers indiquent le type\u00A0: les fichiers <code>.robot</code> ont une ic\u00F4ne sp\u00E9ciale Robot Framework, tandis que les fichiers <code>.py</code>, <code>.yaml</code>, <code>.txt</code> et autres utilisent des ic\u00F4nes standard.</li>
  <li>L\u2019en-t\u00EAte de l\u2019arborescence affiche le <strong>nombre total de cas de test</strong> trouv\u00E9s dans tous les fichiers <code>.robot</code> du projet. Les r\u00E9pertoires affichent \u00E9galement un badge avec leur nombre individuel de tests.</li>
</ul>
<p>
  Une <strong>liste d\u00E9roulante de s\u00E9lection de d\u00E9p\u00F4t</strong> en haut permet de basculer
  entre les d\u00E9p\u00F4ts enregistr\u00E9s sans quitter l\u2019Explorateur.
</p>
<p>
  Le dossier <code>.git</code> de Git n\u2019est jamais list\u00E9 et ne peut \u00EAtre ni lu ni \u00E9crit via l\u2019Explorateur.
</p>
<h4>Fonctionnalit\u00E9s localhost</h4>
<p>
  Lors de l\u2019acc\u00E8s \u00E0 RoboScope sur <code>localhost</code>, des fonctionnalit\u00E9s suppl\u00E9mentaires sont disponibles\u00A0:
</p>
<ul>
  <li><strong>Ouvrir le dossier du projet</strong> &mdash; Un bouton dossier dans l\u2019en-t\u00EAte de l\u2019arborescence ouvre le r\u00E9pertoire racine du projet dans votre gestionnaire de fichiers syst\u00E8me (Finder, Explorateur Windows ou Nautilus).</li>
  <li><strong>Ouvrir dans le gestionnaire de fichiers</strong> &mdash; Chaque r\u00E9pertoire de l\u2019arborescence dispose d\u2019un bouton dossier pour l\u2019ouvrir directement dans le gestionnaire de fichiers syst\u00E8me.</li>
  <li><strong>Chemin absolu</strong> &mdash; Lorsqu\u2019un fichier est s\u00E9lectionn\u00E9, le chemin complet du syst\u00E8me de fichiers est affich\u00E9 sous le fil d\u2019Ariane.</li>
</ul>`
      },
      {
        id: 'create-rename-delete',
        title: 'Cr\u00E9er, renommer et supprimer des fichiers',
        content: `
<p>
  Les utilisateurs avec le r\u00F4le <strong>Editor</strong> ou sup\u00E9rieur peuvent g\u00E9rer les fichiers directement dans l\u2019Explorateur\u00A0:
</p>
<h4>Cr\u00E9ation de fichiers</h4>
<p>
  Faites un clic droit sur un r\u00E9pertoire dans l\u2019arborescence et s\u00E9lectionnez <strong>Nouveau fichier</strong>
  ou <strong>Nouveau dossier</strong>. Saisissez le nom et appuyez sur Entr\u00E9e. Les nouveaux fichiers
  <code>.robot</code> sont pr\u00E9-remplis avec un mod\u00E8le de base incluant les sections
  <code>*** Settings ***</code> et <code>*** Test Cases ***</code>.
</p>
<h4>Renommage</h4>
<p>
  Faites un clic droit sur un fichier ou dossier et s\u00E9lectionnez <strong>Renommer</strong>.
  Tapez le nouveau nom et appuyez sur Entr\u00E9e pour confirmer, ou \u00C9chap pour annuler.
</p>
<h4>Suppression</h4>
<p>
  Faites un clic droit et s\u00E9lectionnez <strong>Supprimer</strong>. Un dialogue de
  confirmation appara\u00EEtra. La suppression d\u2019un dossier supprime tout son contenu de mani\u00E8re r\u00E9cursive.
</p>`,
        tip: 'Utilisez l\u2019extension .resource pour les fichiers de ressources Robot Framework et .robot pour les suites de tests afin de garder votre projet organis\u00E9.'
      },
      {
        id: 'codemirror-editor',
        title: '\u00C9diteur CodeMirror',
        content: `
<p>
  Lorsqu\u2019un fichier est s\u00E9lectionn\u00E9, il s\u2019ouvre dans l\u2019\u00E9diteur int\u00E9gr\u00E9
  <strong>CodeMirror</strong>. Fonctionnalit\u00E9s\u00A0:
</p>
<ul>
  <li><strong>Coloration syntaxique</strong> pour Robot Framework (<code>.robot</code>), Python (<code>.py</code>), YAML, JSON et fichiers XML.</li>
  <li><strong>Num\u00E9ros de ligne</strong> affich\u00E9s dans la gouti\u00E8re.</li>
  <li><strong>Indentation automatique</strong> et correspondance des parenth\u00E8ses.</li>
  <li><strong>Rechercher et remplacer</strong> via <code>Ctrl+F</code> / <code>Cmd+F</code>.</li>
  <li><strong>Annuler/R\u00E9tablir</strong> avec historique complet pendant la session d\u2019\u00E9dition.</li>
</ul>
<p>
  Les modifications sont enregistr\u00E9es en cliquant sur le bouton <strong>Enregistrer</strong>
  ou en utilisant le raccourci <code>Ctrl+S</code> / <code>Cmd+S</code>. Un indicateur de
  modifications non enregistr\u00E9es appara\u00EEt dans l\u2019onglet de l\u2019\u00E9diteur lorsque des
  modifications ont \u00E9t\u00E9 apport\u00E9es.
</p>`,
        tip: 'Utilisez Ctrl+G (Cmd+G sur Mac) pour aller \u00E0 un num\u00E9ro de ligne sp\u00E9cifique dans l\u2019\u00E9diteur.'
      },
      {
        id: 'flow-editor',
        title: '\u00C9diteur de flux visuel',
        content: `
<p>
  Pour les fichiers <code>.robot</code>, l\u2019\u00E9diteur propose un troisi\u00E8me onglet appel\u00E9
  <strong>Flow</strong> (\u00E0 c\u00F4t\u00E9 de \u00AB\u00A0Visual Editor\u00A0\u00BB et \u00AB\u00A0Code\u00A0\u00BB).
  Cet onglet affiche vos cas de test sous forme de <strong>graphe interactif bas\u00E9 sur des n\u0153uds</strong>
  utilisant Vue Flow.
</p>
<h4>Types de n\u0153uds</h4>
<ul>
  <li><strong>N\u0153uds D\u00E9but/Fin</strong> &mdash; N\u0153uds arrondis marquant le d\u00E9but et la fin de chaque flux. Le n\u0153ud D\u00E9but affiche le nom du cas de test / mot-cl\u00E9\u00A0; cliquez dessus pour ouvrir un panneau de param\u00E8tres avec des boutons <strong>+ [&hellip;]</strong> pour chaque param\u00E8tre non encore attach\u00E9.</li>
  <li><strong>N\u0153uds Keyword</strong> (bleu) &mdash; Repr\u00E9sentent les appels de mots-cl\u00E9s. Cliquez sur un n\u0153ud pour voir ses arguments dans le panneau de d\u00E9tails \u00E0 droite.</li>
  <li><strong>N\u0153uds de contr\u00F4le</strong> (bordure en pointill\u00E9s) &mdash; Repr\u00E9sentent les structures de contr\u00F4le comme <code>IF</code>, <code>FOR</code>, <code>WHILE</code> et <code>TRY/EXCEPT</code>. Code couleur par type (ambre pour IF, violet pour FOR/WHILE, sarcelle pour TRY, rouge pour EXCEPT). Les \u00E9tiquettes des ar\u00EAtes montrent les conditions de branchement (true/false).</li>
  <li><strong>N\u0153ud RETURN</strong> (vert, glyphe &uarr;) &mdash; Marque le point de retour d\u2019une d\u00E9finition de mot-cl\u00E9. Chaque valeur de retour est rendue comme un chip\u00A0; cliquez sur le n\u0153ud et utilisez le panneau <strong>Valeurs de retour</strong> pour ajouter / supprimer des cellules.</li>
  <li><strong>Notes lat\u00E9rales</strong> (bordure en pointill\u00E9s, aper\u00E7u en italique) &mdash; Param\u00E8tres de cas de test / mot-cl\u00E9 rendus \u00E0 gauche du n\u0153ud D\u00E9but. Voir la section suivante.</li>
</ul>
<h4>Palette de mots-cl\u00E9s</h4>
<p>
  Une barre lat\u00E9rale r\u00E9ductible \u00E0 gauche du canevas offre une <strong>Palette de mots-cl\u00E9s</strong>
  avec cinq cat\u00E9gories\u00A0: BuiltIn, Collections, String, Browser et Control. Vous pouvez\u00A0:
</p>
<ul>
  <li><strong>Rechercher</strong> &mdash; Filtrer les mots-cl\u00E9s par nom gr\u00E2ce \u00E0 la bo\u00EEte de recherche.</li>
  <li><strong>Cliquer pour ajouter</strong> &mdash; Cliquez sur un mot-cl\u00E9 pour le s\u00E9lectionner (une barre \u00AB&nbsp;Ajouter&nbsp;\u00BB appara\u00EEt en haut de la palette), puis cliquez sur <strong>+</strong> pour l\u2019ins\u00E9rer apr\u00E8s le n\u0153ud actuellement s\u00E9lectionn\u00E9.</li>
  <li><strong>Documentation int\u00E9gr\u00E9e</strong> &mdash; La barre \u00AB&nbsp;Ajouter&nbsp;\u00BB affiche la documentation du mot-cl\u00E9 s\u00E9lectionn\u00E9 et sa provenance &mdash; un nom de biblioth\u00E8que, ou le chemin du fichier pour un mot-cl\u00E9 d\u00E9fini dans votre propre d\u00E9p\u00F4t. Les mots-cl\u00E9s que vous d\u00E9finissez affichent ici leur texte <code>[Documentation]</code>.</li>
  <li><strong>Glisser-d\u00E9poser</strong> &mdash; Faites glisser un mot-cl\u00E9 depuis la palette sur le canevas pour le positionner pr\u00E9cis\u00E9ment.</li>
</ul>
<h4>Structures de contr\u00F4le (IF/ELSE, TRY/EXCEPT, boucles)</h4>
<p>
  La cat\u00E9gorie <strong>Control</strong> de la palette permet de construire le flux de
  contr\u00F4le Robot Framework sans \u00E9crire de code. Ajoutez un \u00E9l\u00E9ment de la m\u00EAme mani\u00E8re
  qu\u2019un mot-cl\u00E9 (s\u00E9lectionner &rarr; <strong>+</strong>, ou le glisser sur le canevas) :
</p>
<ul>
  <li><strong>IF / ELSE</strong>, <strong>FOR Loop</strong>, <strong>WHILE Loop</strong>
      et <strong>TRY / EXCEPT</strong> ins\u00E8rent chacun un bloc complet et valide avec
      son <code>END</code> correspondant en une seule \u00E9tape. Un <code>TRY</code> est
      structur\u00E9 en <code>TRY &rarr; EXCEPT &rarr; END</code> pour \u00EAtre imm\u00E9diatement
      ex\u00E9cutable (un <code>TRY&hellip;END</code> nu est une erreur de syntaxe dans
      Robot Framework).</li>
  <li>Pour \u00E9tendre un bloc, s\u00E9lectionnez le n\u0153ud \u00E0 partir duquel vous voulez cr\u00E9er une
      branche et ajoutez <strong>ELSE IF</strong>, <strong>ELSE</strong>,
      <strong>EXCEPT</strong> ou <strong>FINALLY</strong> &mdash; la nouvelle clause est
      ins\u00E9r\u00E9e sur place, \u00E0 l\u2019int\u00E9rieur du bloc.</li>
  <li><strong>VAR</strong>, <strong>RETURN</strong>, <strong>BREAK</strong> et
      <strong>CONTINUE</strong> sont \u00E9galement disponibles.</li>
</ul>
<p>
  S\u00E9lectionnez un n\u0153ud <code>EXCEPT</code> pour modifier son motif d\u2019erreur et sa
  variable de capture (<code>AS \${error}</code>) dans le panneau de d\u00E9tails. Basculez
  vers l\u2019onglet Code \u00E0 tout moment pour voir le texte <code>.robot</code> g\u00E9n\u00E9r\u00E9
  &mdash; la structure et ses marqueurs <code>END</code> font un aller-retour fid\u00E8le.
</p>
<h4>Synchronisation</h4>
<p>
  Les trois onglets de l\u2019\u00E9diteur (Visual Editor, Code, Flow) partagent le m\u00EAme mod\u00E8le de donn\u00E9es
  sous-jacent. Les modifications apport\u00E9es dans un onglet sont imm\u00E9diatement refl\u00E9t\u00E9es dans les
  autres. Par exemple, l\u2019ajout d\u2019un n\u0153ud de mot-cl\u00E9 dans l\u2019onglet Flow mettra \u00E0 jour \u00E0 la fois
  le formulaire du Visual Editor et le code brut <code>.robot</code>.
</p>`,
        tip: 'Utilisez la MiniMap dans le coin inf\u00E9rieur droit du canevas pour naviguer dans les grandes suites de tests. Le panneau Controls permet de zoomer et d\u2019ajuster la vue.'
      },
      {
        id: 'flow-editor-settings',
        title: 'Param\u00E8tres de cas de test &amp; mot-cl\u00E9 (notes lat\u00E9rales)',
        content: `
<p>
  Robot Framework permet d\u2019attacher des <strong>param\u00E8tres
  <code>[&hellip;]</code></strong> \u00E0 un cas de test
  (<code>[Documentation]</code>, <code>[Tags]</code>, <code>[Setup]</code>,
  <code>[Teardown]</code>, <code>[Template]</code>, <code>[Timeout]</code>) et
  \u00E0 une d\u00E9finition de mot-cl\u00E9 (les m\u00EAmes plus <code>[Arguments]</code>).
  L\u2019\u00E9diteur de flux affiche chaque param\u00E8tre rempli comme sa propre
  <strong>note lat\u00E9rale</strong> empil\u00E9e verticalement \u00E0 gauche du n\u0153ud
  D\u00E9but, reli\u00E9e par une ar\u00EAte en pointill\u00E9s.
</p>
<p>
  Cliquez sur le nœud <strong>Début</strong> pour renommer le cas de test ou le mot-clé et pour ajouter des paramètres.
</p>
<p>
  Chaque note lat\u00E9rale affiche une \u00E9tiquette comme <code>[Tags]</code> et
  un bref aper\u00E7u en italique de la valeur (la documentation multi-ligne
  est limit\u00E9e \u00E0 deux lignes pour qu\u2019une longue <code>[Documentation]</code>
  ne d\u00E9borde pas sur la note suivante). Cliquez sur une note lat\u00E9rale
  pour ouvrir un panneau de d\u00E9tails adapt\u00E9 au type :
</p>
<ul>
  <li><strong>[Documentation]</strong> &mdash; zone de texte multi-ligne.
  Le texte multi-ligne est conserv\u00E9 sous forme de lignes de continuation
  <code>...</code> dans le fichier <code>.robot</code> sauvegard\u00E9.</li>
  <li><strong>[Tags]</strong> / <strong>[Arguments]</strong> &mdash; entr\u00E9e
  s\u00E9par\u00E9e par des virgules. <code>${'${name}'}=defaut</code> est une
  sp\u00E9cification d\u2019argument valide ; <code>${'@{name}'}</code> fonctionne
  pour les varargs.</li>
  <li><strong>[Setup]</strong> / <strong>[Teardown]</strong> &mdash; nom
  du mot-cl\u00E9 \u00E0 appeler avant / apr\u00E8s le corps. Remplace Test Setup /
  Teardown du niveau Suite uniquement pour ce cas de test.</li>
  <li><strong>[Template]</strong> (cas de test uniquement) &mdash;
  transforme le corps en boucle pilot\u00E9e par les donn\u00E9es o\u00F9 chaque ligne
  est un appel au mot-cl\u00E9 template.</li>
  <li><strong>[Timeout]</strong> &mdash; dur\u00E9e maximale avant abandon
  forc\u00E9 (par ex. <code>30s</code>, <code>5 minutes</code>).</li>
</ul>
<h4>Ajouter un param\u00E8tre</h4>
<p>
  Cliquez sur le n\u0153ud D\u00E9but pour ouvrir le panneau
  <strong>Param\u00E8tres du cas de test</strong> /
  <strong>Param\u00E8tres du mot-cl\u00E9</strong>. Pour chaque type non encore
  attach\u00E9, un bouton <strong>+ [&hellip;]</strong> appara\u00EEt ; cliquez
  dessus, la note lat\u00E9rale appara\u00EEt avec un placeholder att\u00E9nu\u00E9
  \u00AB&nbsp;cliquez pour \u00E9diter&nbsp;\u00BB, pr\u00EAt pour l\u2019entr\u00E9e. Une fois tous
  les types remplis, le panneau retombe sur un indice pointant vers
  les notes lat\u00E9rales.
</p>
<h4>Supprimer un param\u00E8tre</h4>
<p>
  Ouvrez le panneau de d\u00E9tails de la note lat\u00E9rale et utilisez le bouton
  <strong>&times;</strong> dans l\u2019en-t\u00EAte. La note lat\u00E9rale dispara\u00EEt
  du canevas d\u00E8s que la valeur sous-jacente est vid\u00E9e.
</p>
<p>
  Les \u00E9ditions sont mises en m\u00E9moire tampon localement et valid\u00E9es dans
  le formulaire au <strong>blur</strong> &mdash; taper ne d\u00E9clenche plus
  un deep-watcher \u00E0 chaque touche, le panneau survit aux \u00E9ditions
  multi-caract\u00E8res intactes.
</p>`,
        tip: 'Une note lat\u00E9rale n\u2019est qu\u2019une visualisation de la ligne [Documentation] / [Tags] / etc. sous-jacente \u2014 le s\u00E9rialiseur round-trip produit toujours la syntaxe .robot canonique, donc un fichier \u00E9dit\u00E9 dans l\u2019onglet Flow et sauvegard\u00E9 est identique \u00E0 un fichier \u00E9crit \u00E0 la main.'
      },
      {
        id: 'explorer-search',
        title: 'Recherche',
        content: `
<p>
  L\u2019Explorateur comprend une fonctionnalit\u00E9 de <strong>recherche</strong> qui vous permet
  de trouver des fichiers et du contenu dans le d\u00E9p\u00F4t s\u00E9lectionn\u00E9\u00A0:
</p>
<ul>
  <li><strong>Recherche par nom de fichier</strong> &mdash; Tapez un nom de fichier ou un motif dans
      la barre de recherche en haut de l\u2019arborescence pour filtrer la vue.</li>
  <li><strong>Recherche de contenu</strong> &mdash; Utilisez le panneau de recherche pour trouver
      des cha\u00EEnes de texte dans le contenu des fichiers. Les r\u00E9sultats affichent les lignes
      correspondantes avec le chemin du fichier et le num\u00E9ro de ligne.</li>
</ul>
<p>
  Cliquer sur un r\u00E9sultat de recherche ouvre le fichier correspondant dans l\u2019\u00E9diteur
  et fait d\u00E9filer jusqu\u2019\u00E0 la ligne correspondante.
</p>`
      },
      {
        id: 'run-from-explorer',
        title: 'Lancer des tests depuis l\u2019Explorateur',
        content: `
<p>
  Les utilisateurs avec le r\u00F4le <strong>Runner</strong> ou sup\u00E9rieur peuvent lancer des
  ex\u00E9cutions de tests directement depuis l\u2019Explorateur. Lorsque vous visualisez un fichier
  <code>.robot</code> ou un r\u00E9pertoire contenant des fichiers de test\u00A0:
</p>
<ol>
  <li>Cliquez sur le bouton <strong>Ex\u00E9cuter</strong> dans la barre d\u2019outils de l\u2019\u00E9diteur ou faites un clic droit sur un fichier/dossier dans l\u2019arborescence.</li>
  <li>Le chemin cible est automatiquement rempli, pointant vers le fichier ou le r\u00E9pertoire s\u00E9lectionn\u00E9.</li>
  <li>Configurez \u00E9ventuellement un <strong>d\u00E9lai d\u2019expiration</strong>.</li>
  <li>Cliquez sur <strong>D\u00E9marrer l\u2019ex\u00E9cution</strong> pour lancer l\u2019ex\u00E9cution.</li>
</ol>
<p>
  Le statut de l\u2019ex\u00E9cution appara\u00EEt en temps r\u00E9el via WebSocket. Vous pouvez basculer
  vers la page <strong>Ex\u00E9cution</strong> pour suivre la progression ou continuer \u00E0 \u00E9diter
  pendant que les tests s\u2019ex\u00E9cutent en arri\u00E8re-plan.
</p>`,
        tip: 'Ex\u00E9cuter un seul fichier .robot est utile pour une validation rapide, tandis qu\u2019ex\u00E9cuter un r\u00E9pertoire lance la suite compl\u00E8te.'
      }
    ]
  },

  // ─── 5. Recorder ──────────────────────────────────────────────────
  {
    id: 'recorder',
    title: 'Enregistreur',
    icon: '\uD83D\uDD34',
    subsections: [
      {
        id: 'recorder-overview',
        title: 'Qu\u2019est-ce que l\u2019Enregistreur\u00A0?',
        content: `
<p>
  L\u2019<strong>Enregistreur RoboScope</strong> permet de capturer des interactions navigateur et
  de g\u00E9n\u00E9rer automatiquement des fichiers de test <code>.robot</code>. Deux m\u00E9thodes sont disponibles\u00A0:
</p>
<ul>
  <li><strong>Recorder v2 (recommand\u00E9)</strong> &mdash; Ouvrez le lanceur via l\u2019entr\u00E9e <em>Recorder</em>
  de la barre lat\u00E9rale ou directement depuis la barre d\u2019outils de l\u2019Explorer via le bouton
  <em>Recorder v2</em> (le bouton de l\u2019Explorer pr\u00E9s\u00E9lectionne le d\u00E9p\u00F4t courant). Le lanceur propose
  un choix de transport (Web / Desktop&nbsp;Windows), un champ optionnel <em>Ouvrir URL</em>
  pour que le navigateur contr\u00F4l\u00E9 navigue directement vers votre page de d\u00E9part
  (seules les URL <code>http://</code> / <code>https://</code> sont accept\u00E9es &mdash;
  laissez vide pour d\u00E9marrer sur <code>about:blank</code>), ouvre une session navigateur
  contr\u00F4l\u00E9e et diffuse chaque action captur\u00E9e via Server-Sent Events dans la liste des \u00E9tapes
  en direct &mdash; avec des candidats de s\u00E9lecteur par \u00E9tape.</li>
  <li><strong>Extension Chrome</strong> &mdash; Installez l\u2019extension RoboScope Recorder pour enregistrer
  directement dans votre propre navigateur. Les actions sont transmises \u00E0 RoboScope via l\u2019API lorsque connect\u00E9.
  Le bouton de l\u2019Enregistreur int\u00E9gr\u00E9 legacy qui figurait dans la barre d\u2019outils de l\u2019Explorer a \u00E9t\u00E9 supprim\u00E9\u00A0;
  les workflows de l\u2019extension Chrome ne sont pas affect\u00E9s car ils communiquent directement avec le backend.</li>
</ul>
<h4>Flux d\u2019enregistrement</h4>
<ol>
  <li>D\u00E9marrer un enregistrement (int\u00E9gr\u00E9 ou via l\u2019extension)</li>
  <li>Interagir avec l\u2019application web \u00E0 tester</li>
  <li>Arr\u00EAter l\u2019enregistrement &mdash; RoboScope g\u00E9n\u00E8re un fichier <code>.robot</code></li>
  <li>V\u00E9rifier, modifier et sauvegarder le test g\u00E9n\u00E9r\u00E9 dans votre projet</li>
</ol>`,
        tip: 'L\u2019enregistreur int\u00E9gr\u00E9 fonctionne sans extension. Il ouvre le Chromium d\u2019un de vos environnements de test, ou Chrome ou Edge s\u2019ils sont install\u00E9s. L\u2019extension Chrome est utile pour enregistrer dans un navigateur o\u00F9 vous \u00EAtes d\u00E9j\u00E0 connect\u00E9.'
      },
      {
        id: 'recorder-checks',
        title: 'Vérifications et mots de passe',
        content: `
<p>Un clic droit sur un élément dans le navigateur de l’enregistreur ajoute une étape qu’aucun geste de souris n’exprime. Le menu est en anglais :</p>
<ul>
  <li><strong>Check</strong> (vérifier) &mdash; le texte est ou contient quelque chose, l’élément est visible, une case est cochée. Le texte actuel est proposé et peut être modifié.</li>
  <li><strong>Wait</strong> (attendre) &mdash; que l’élément ait disparu ou que la page soit chargée.</li>
  <li><strong>Do</strong> (exécuter) &mdash; amener la souris ici, défiler jusqu’à l’élément, appuyer sur une touche, faire une capture d’écran.</li>
</ul>
<h4>Mots de passe</h4>
<p>Ce que vous saisissez dans un champ de mot de passe n’est <strong>jamais enregistré</strong>. Le test contient <code>Type Secret    …    %PASSWORD</code> : ajoutez à l’environnement une variable <code>PASSWORD</code> (Environnements &gt; Variables) et marquez-la comme secrète. Tous les champs de mot de passe d’un enregistrement utilisent ce nom ; donnez-leur des noms distincts dans l’éditeur s’ils diffèrent.</p>`,
        tip: 'Un test sans vérification prouve seulement que la page est utilisable, pas qu’elle affiche le bon résultat.'
      },
      {
        id: 'recorder-desktop',
        title: 'Enregistrer une application Windows',
        content: `
<p>Choisissez <em>Desktop (Windows)</em> dans le lanceur pour enregistrer un programme Windows au lieu d’une page web. RoboScope trouve les éléments avec <strong>PlatynUI</strong> et écrit un test pour sa bibliothèque.</p>
<ul>
  <li><strong>Programme</strong> est lancé et seul enregistré, p. ex. <code>notepad.exe</code>. Laissez vide pour enregistrer toutes les fenêtres sauf votre navigateur.</li>
  <li>Les clics (gauche, droit, double), la molette, le texte et les raccourcis comme <code>&lt;Ctrl+S&gt;</code> sont enregistrés. Le glisser-déposer ne l’est pas.</li>
  <li><strong>Les mots de passe ne sont jamais enregistrés.</strong> Le test saisit <code>%{PASSWORD}</code> : définissez cette variable d’environnement pour l’exécution.</li>
  <li>Cela ne fonctionne que dans un navigateur sur l’ordinateur qui exécute RoboScope, sous Windows : l’enregistrement voit la souris et le clavier de cet ordinateur. Les programmes lancés en administrateur ne peuvent pas être enregistrés.</li>
</ul>
<h4>Exécuter le test enregistré</h4>
<p>L’environnement a besoin de <code>robotframework-platynui</code> (Environnements &gt; Paquets, ou la vérification des bibliothèques). RoboScope installe la version adaptée à l’enregistreur ; c’est une préversion qui demande Python 3.12. Le test déplace la vraie souris : le bureau doit être déverrouillé et personne ne doit l’utiliser pendant ce temps.</p>
<pre><code>*** Settings ***
Library           PlatynUI.BareMetal
Library           Process

*** Test Cases ***
Recording 21
    [Teardown]    Terminate All Processes    kill=True
    Start Process    notepad.exe
    Pointer Click    /app:Application[@Name="notepad"]//Edit[@Id="15"]
    Keyboard Type    /app:Application[@Name="notepad"]//Edit[@Id="15"]    Hello</code></pre>`,
        tip: 'Attendez « Enregistrement en cours — utilisez l’application » avant de commencer ; les étapes précédentes ne sont pas enregistrées.'
      },
      {
        id: 'recorder-anatomy',
        title: 'Anatomie du fichier .robot g\u00E9n\u00E9r\u00E9',
        content: `
<p>
  Les enregistrements web deviennent un fichier <code>.robot</code> autonome avec un
  <strong>bloc Variables</strong> pour le mode visible/headless plus un bootstrap
  Browser-library calibr\u00E9 pour les pages r\u00E9elles.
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
    Click    text=Se connecter
    ...</code></pre>
<h4>Pourquoi <code>\${HEADLESS}</code> en variable</h4>
<p>
  Cela permet de basculer entre visible et headless sans toucher au corps du test
  \u2014 il suffit de surcharger \u00E0 l\u2019invocation\u00A0:
  <code>robot --variable HEADLESS:true tests/&lt;fichier&gt;.robot</code>. La valeur
  par d\u00E9faut <code>false</code> (navigateur visible) refl\u00E8te le contexte interactif
  d\u2019enregistrement.
</p>
<h4>Pourquoi <code>wait_until=domcontentloaded</code></h4>
<p>
  Le d\u00E9faut Playwright <code>wait_until="load"</code> attend chaque sous-ressource
  (publicit\u00E9s, traceurs, balises <code>&lt;script&gt;</code> tardives). Sur les
  pages r\u00E9elles, cela d\u00E9passe souvent le timeout de 10\u00A0s \u2014 le test \u00E9choue alors
  m\u00EAme que la page est visiblement charg\u00E9e.
  <code>domcontentloaded</code> suffit\u00A0: le DOM est analys\u00E9, tout Click /
  Type Text / Scroll To Element suivant trouve sa cible.
</p>
<h4>\u00C9dition dans l\u2019\u00E9diteur visuel</h4>
<p>
  Dans le panneau de d\u00E9tails du Flow Editor, un petit bouton <code>{}</code> \u00E0
  c\u00F4t\u00E9 de toute entr\u00E9e typ\u00E9e (case / nombre / liste) bascule le slot en champ
  texte libre \u2014 utile pour saisir une variable comme <code>\${HEADLESS}</code>
  sur un param\u00E8tre bool\u00E9en, ou des valeurs que le recorder n\u2019a pas pu d\u00E9duire.
</p>`
      },
      {
        id: 'recorder-selector-verification',
        title: 'V\u00E9rification des s\u00E9lecteurs &amp; Shadow DOM',
        content: `
<p>
  Chaque action captur\u00E9e est livr\u00E9e avec une liste de s\u00E9lecteurs candidats
  &mdash; <code>data-testid</code>, <code>role + name</code>, <code>text</code>,
  <code>css</code> (id, classe, parent-scoped), <code>xpath</code> et une
  cha\u00EEne <code>host &gt;&gt; inner</code> compatible Shadow DOM lorsque
  c\u2019est applicable. RoboScope les classe pour que le candidat actif
  survive au contrat de mode strict de Playwright lors du replay.
</p>
<h4>Unicit\u00E9 sensible \u00E0 la visibilit\u00E9</h4>
<p>
  \u00C0 la capture, le v\u00E9rificateur r\u00E9sout chaque candidat sur la page en
  direct dans un seul aller-retour <code>evaluate_all</code> et renvoie
  <code>{ total, visible, actionable }</code>:
</p>
<ul>
  <li><strong>actionable = 1</strong> &mdash; or; exactement une
  correspondance visible + cliquable.</li>
  <li><strong>visible = 1</strong> &mdash; v\u00E9rifi\u00E9, l\u00E9g\u00E8re p\u00E9nalit\u00E9
  (-5); l\u2019\u00E9l\u00E9ment est visible mais d\u00E9sactiv\u00E9 (par ex. champ en
  lecture seule).</li>
  <li><strong>visible &ge; 2</strong> &mdash; multi-correspondance;
  r\u00E9\u00E9crit en <code>:nth-match(1)</code> /
  <code>... &gt;&gt; nth=0</code> selon la strat\u00E9gie pour qu\u2019un
  replay en mode strict choisisse quand m\u00EAme un \u00E9l\u00E9ment. P\u00E9nalit\u00E9
  -15 pour qu\u2019un alternatif d\u00E9sambigu\u00E9 par parent-context passe
  devant si disponible.</li>
  <li><strong>visible = 0, total &ge; 1</strong> &mdash; \u00E9l\u00E9ment
  cach\u00E9; conserv\u00E9 en filet de secours (-25) pour qu\u2019un futur
  auto-heal puisse l\u2019essayer, mais toute alternative visible
  l\u2019emporte.</li>
  <li><strong>total = 0</strong> &mdash; s\u00E9lecteur ne pointe sur
  rien, abandonn\u00E9.</li>
</ul>
<h4>D\u00E9sambigu\u00EFsation par contexte parent</h4>
<p>
  Un <code>button.submit-btn</code> nu correspondant \u00E0 chaque bouton
  Submit de la page est la cause la plus fr\u00E9quente d\u2019\u00E9chec en mode
  strict de Playwright au replay. La strat\u00E9gie CSS \u00E9met donc aussi
  une variante port\u00E9e par un anc\u00EAtre d\u00E8s qu\u2019un anc\u00EAtre stable
  porte un id / data-testid &mdash; par ex.
  <code>#checkout-form button.submit-btn</code> &mdash; avec un
  bonus de qualit\u00E9 +10 sur la cha\u00EEne nue. Le v\u00E9rificateur la
  pr\u00E9f\u00E8re d\u00E8s qu\u2019elle d\u00E9sambigue.
</p>
<h4>Shadow DOM</h4>
<p>
  Le script de capture utilise <code>ev.composedPath()[0]</code>
  pour chaque \u00E9v\u00E9nement, afin qu\u2019un clic dans une shadow root
  ouverte capture le *vrai* \u00E9l\u00E9ment cliqu\u00E9 et non l\u2019h\u00F4te du
  light DOM. La marche d\u2019anc\u00EAtres traverse les fronti\u00E8res
  shadow via le n\u0153ud h\u00F4te; chaque anc\u00EAtre porte un drapeau
  <code>is_shadow_host</code>.
</p>
<p>
  Quand l\u2019\u00E9l\u00E9ment captur\u00E9 vit dans une (ou plusieurs) shadow roots
  ouvertes, la synth\u00E8se \u00E9met un candidat Playwright cha\u00EEn\u00E9
  <code>&lt;host-selector&gt; &gt;&gt; &lt;inner&gt;</code> (par ex.
  <code>my-dialog &gt;&gt; [data-testid=&quot;save-btn&quot;]</code>).
  Cela traverse explicitement la fronti\u00E8re shadow &mdash; se
  reposer sur le piercing implicite de Playwright d\u00E9pend du
  moteur et est facile \u00E0 mal configurer c\u00F4t\u00E9 Browser library /
  ex\u00E9cuteur RF. Les shadow roots ferm\u00E9es restent opaques pour le
  JS userspace, donc les \u00E9l\u00E9ments en root ferm\u00E9e retombent sur
  le s\u00E9lecteur de l\u2019h\u00F4te captur\u00E9.
</p>`,
        tip: 'Dans l\u2019interface du recorder, un \u2713 vert \u00E0 c\u00F4t\u00E9 d\u2019un s\u00E9lecteur indique qu\u2019il r\u00E9sout vers un seul \u00E9l\u00E9ment visible + actionnable sur la page en direct. Plusieurs candidats apparaissent tri\u00E9s par rang \u2014 le s\u00E9lecteur permet de basculer vers un autre si l\u2019auto-choix ne correspond pas \u00E0 votre intention.'
      },
      {
        id: 'recorder-extension',
        title: 'Extension Chrome',
        content: `
<p>
  L\u2019extension Chrome <strong>RoboScope Recorder</strong> enregistre les interactions directement
  dans votre navigateur &mdash; pas besoin de fen\u00EAtre s\u00E9par\u00E9e. Particuli\u00E8rement utile
  pour les pages n\u00E9cessitant une authentification, puisque vous \u00EAtes d\u00E9j\u00E0 connect\u00E9.
</p>
<h4>Installation</h4>
<ol>
  <li>Dans le d\u00E9p\u00F4t RoboScope, trouvez le r\u00E9pertoire <code>extension/</code></li>
  <li>Ouvrez <code>chrome://extensions</code> dans Chrome ou un navigateur bas\u00E9 sur Chromium</li>
  <li>Activez le <strong>Mode d\u00E9veloppeur</strong> (interrupteur en haut \u00E0 droite)</li>
  <li>Cliquez sur <strong>Charger l\u2019extension non empaquetée</strong> et s\u00E9lectionnez le dossier <code>extension/</code></li>
  <li>L\u2019ic\u00F4ne RoboScope Recorder appara\u00EEt dans la barre d\u2019outils du navigateur</li>
</ol>
<h4>Connexion \u00E0 RoboScope</h4>
<ol>
  <li>Clic droit sur l\u2019ic\u00F4ne de l\u2019extension et s\u00E9lectionnez <strong>Options</strong></li>
  <li>Entrez l\u2019<strong>URL du serveur</strong> (ex. <code>http://localhost:8000</code>)</li>
  <li>Entrez un <strong>Token API</strong> (cr\u00E9ez-en un dans RoboScope sous Param\u00E8tres &rarr; Tokens API)</li>
  <li>Cliquez sur <strong>Tester la connexion</strong> pour v\u00E9rifier</li>
  <li>S\u00E9lectionnez le <strong>Projet</strong> cible dans le menu d\u00E9roulant</li>
  <li>Cliquez sur <strong>Sauvegarder</strong></li>
</ol>
<p>
  Une fois connect\u00E9, un indicateur vert appara\u00EEt dans le popup de l\u2019extension.
  Toutes les actions enregistr\u00E9es sont automatiquement transmises \u00E0 votre instance RoboScope.
</p>`,
        tip: 'L\u2019extension fonctionne aussi en mode autonome sans connexion RoboScope &mdash; elle g\u00E9n\u00E8re des fichiers .robot localement \u00E0 t\u00E9l\u00E9charger.'
      },
      {
        id: 'recorder-extension-usage',
        title: 'Utilisation de l\u2019extension',
        content: `
<p>
  Cliquez sur l\u2019ic\u00F4ne de l\u2019extension pour ouvrir le popup\u00A0:
</p>
<ol>
  <li>Cliquez sur <strong>Enregistrer</strong> pour capturer les actions sur la page actuelle</li>
  <li>Interagissez avec la page &mdash; clics, saisies de texte et s\u00E9lections sont captur\u00E9s</li>
  <li>Cliquez sur <strong>Arr\u00EAter</strong> pour terminer et g\u00E9n\u00E9rer le script</li>
  <li>Utilisez <strong>Copier</strong> ou <strong>T\u00E9l\u00E9charger</strong> pour sauvegarder le fichier <code>.robot</code> g\u00E9n\u00E9r\u00E9</li>
</ol>
<h4>Fonctionnalit\u00E9s suppl\u00E9mentaires</h4>
<ul>
  <li><strong>Pause / Reprendre</strong> &mdash; Interrompre temporairement sans perdre les actions captur\u00E9es</li>
  <li><strong>Scanner la page</strong> &mdash; Analyser la page pour tous les \u00E9l\u00E9ments interactifs et g\u00E9n\u00E9rer des locators</li>
  <li><strong>Console XPath</strong> &mdash; Valider des expressions XPath avec mise en \u00E9vidence visuelle</li>
  <li><strong>Mod\u00E8les</strong> &mdash; Ins\u00E9rer des mod\u00E8les de scripts pr\u00E9d\u00E9finis (Login, Formulaire, Navigation)</li>
  <li><strong>Param\u00E8tres</strong> &mdash; Choisir la biblioth\u00E8que cible, la syntaxe et la langue</li>
</ul>
<h4>Biblioth\u00E8que cible</h4>
<table>
  <thead>
    <tr><th>Biblioth\u00E8que</th><th>Keywords</th><th>Cas d\u2019utilisation</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Browser</strong></td>
      <td><code>Click</code>, <code>Fill Text</code>, <code>Select Options By</code></td>
      <td>Tests modernes bas\u00E9s sur Playwright</td>
    </tr>
    <tr>
      <td><strong>SeleniumLibrary</strong></td>
      <td><code>Click Element</code>, <code>Input Text</code>, <code>Select From List By Value</code></td>
      <td>Tests legacy bas\u00E9s sur Selenium</td>
    </tr>
  </tbody>
</table>`
      }
    ]
  },

  // ─── 6. Ex\u00E9cution ─────────────────────────────────────────────────
  {
    id: 'execution',
    title: 'Ex\u00E9cution',
    icon: '\u25B6\uFE0F',
    subsections: [
      {
        id: 'start-run',
        title: 'D\u00E9marrer une nouvelle ex\u00E9cution',
        content: `
<p>
  Pour d\u00E9marrer une nouvelle ex\u00E9cution de tests depuis la page <strong>Ex\u00E9cution</strong>\u00A0:
</p>
<ol>
  <li>Cliquez sur le bouton <strong>Nouvelle ex\u00E9cution</strong> en haut de la page.</li>
  <li>S\u00E9lectionnez un <strong>D\u00E9p\u00F4t</strong> dans la liste d\u00E9roulante.</li>
  <li>Sp\u00E9cifiez \u00E9ventuellement un <strong>Chemin cible</strong> &mdash; un chemin relatif dans le d\u00E9p\u00F4t pour restreindre l\u2019ex\u00E9cution \u00E0 un fichier ou r\u00E9pertoire sp\u00E9cifique. Laissez vide pour ex\u00E9cuter tous les tests.</li>
  <li>D\u00E9finissez un <strong>D\u00E9lai d\u2019expiration</strong> en secondes (par d\u00E9faut\u00A0: <code>3600</code> secondes / 1 heure). Les ex\u00E9cutions d\u00E9passant cette dur\u00E9e seront automatiquement termin\u00E9es.</li>
  <li>Cliquez sur <strong>D\u00E9marrer</strong> pour mettre l\u2019ex\u00E9cution en file d\u2019attente.</li>
</ol>
<p>
  L\u2019ex\u00E9cution passe au statut <code>pending</code> et est prise en charge par l\u2019ex\u00E9cuteur
  de t\u00E2ches. RoboScope utilisant un ex\u00E9cuteur mono-worker, les ex\u00E9cutions sont trait\u00E9es
  une par une dans l\u2019ordre FIFO (premier arriv\u00E9, premier servi).
</p>
<h4>Panneau d\u2019activit\u00E9 en attente</h4>
<p>
  Tant qu\u2019une ex\u00E9cution reste \u00E0 l\u2019\u00E9tat <code>pending</code>, le panneau de d\u00E9tail affiche
  une bo\u00EEte ambre&nbsp;<em>Activit\u00E9 en attente</em> expliquant <strong>pourquoi</strong> elle n\u2019a pas encore d\u00E9marr\u00E9&nbsp;:
</p>
<ul>
  <li><strong>En attente derri\u00E8re N run(s)</strong> &mdash; d\u2019autres runs plus anciens occupent
  encore l\u2019emplacement unique d\u2019ex\u00E9cution. La position dans la file est rafra\u00EEchie toutes les quelques secondes.</li>
  <li><strong>En attente de la construction de l\u2019image Docker sur &lt;env&gt;</strong> &mdash; l\u2019environnement
  assign\u00E9 est en train de construire son image. La queue du journal de build appara\u00EEt directement dans
  le panneau&nbsp;; le lien <em>Ouvrir Environnements</em> m\u00E8ne au journal complet.</li>
  <li><strong>Pr\u00E9paration du run\u2026</strong> &mdash; \u00E9tat transitoire court, qui passe g\u00E9n\u00E9ralement
  \u00E0 <code>running</code> en quelques secondes.</li>
</ul>`,
        tip: 'Si vous devez ex\u00E9cuter des tests de plusieurs d\u00E9p\u00F4ts, mettez-les en file d\u2019attente s\u00E9quentiellement. Ils s\u2019ex\u00E9cuteront dans l\u2019ordre.'
      },
      {
        id: 'advanced-run-config',
        title: 'Configuration d\u2019ex\u00E9cution avanc\u00E9e',
        content: `
<p>
  Au-del\u00E0 du d\u00E9p\u00F4t et du chemin cible, la bo\u00EEte de dialogue d\u2019ex\u00E9cution propose des
  contr\u00F4les optionnels pour d\u00E9terminer <em>comment</em> Robot Framework s\u2019ex\u00E9cute.
  Certains sont accessibles \u00E0 tous ; les leviers les plus puissants sont r\u00E9gis par des
  indicateurs de fonctionnalit\u00E9 qu\u2019un administrateur doit d\u2019abord activer.
</p>
<h4>Inclure / exclure des tags via une liste de choix</h4>
<p>
  Utilisez les champs <strong>Inclure les tags</strong> et <strong>Exclure les tags</strong>
  pour n\u2019ex\u00E9cuter qu\u2019un sous-ensemble de tests. RoboScope analyse les suites du d\u00E9p\u00F4t
  pour chaque tag d\u00E9clar\u00E9 (<code>[Tags]</code>, <code>Test Tags</code>, <code>Force Tags</code>,
  <code>Default Tags</code>, <code>Keyword Tags</code>) et les propose sous forme de liste de
  choix, vous \u00E9vitant de m\u00E9moriser les noms exacts. Vous pouvez toujours saisir librement un
  tag non encore d\u00E9tect\u00E9.
</p>
<h4>Arguments &amp; variables avanc\u00E9s (activ\u00E9s par l\u2019administrateur)</h4>
<p>
  Lorsqu\u2019un administrateur active l\u2019indicateur <code>executionAdvancedArgs</code>, une
  section <strong>Avanc\u00E9</strong> appara\u00EEt pour les utilisateurs ayant le r\u00F4le
  <strong>\u00C9diteur</strong> ou sup\u00E9rieur. Elle fournit un \u00E9diteur de <strong>variables</strong>
  cl\u00E9/valeur (transmises via <code>--variable KEY:VALUE</code>) et un champ libre
  <strong>arguments robot</strong> pour des options suppl\u00E9mentaires s\u00FBres comme
  <code>--randomize all</code>.
</p>
<p>
  Par s\u00E9curit\u00E9, RoboScope valide chaque argument avant l\u2019ex\u00E9cution. Les options qui
  contr\u00F4lent les emplacements de sortie (<code>--outputdir</code>, <code>--log</code>,
  <code>--report</code>, \u2026) et tout ce qui peut charger ou ex\u00E9cuter du code
  (<code>--listener</code>, <code>--pythonpath</code>, <code>--variablefile</code>,
  <code>--argumentfile</code>, <code>--prerunmodifier</code>, \u2026) sont rejet\u00E9es \u2014 y compris
  leurs alias courts et abr\u00E9viations. Les arguments sont toujours pass\u00E9s sous forme de liste,
  jamais via un shell, et chaque ex\u00E9cution avanc\u00E9e est enregistr\u00E9e dans le journal d\u2019audit.
</p>
<h4>PreRunModifiers &amp; tests pilot\u00E9s par les donn\u00E9es (activ\u00E9s par l\u2019administrateur)</h4>
<p>
  Deux autres leviers reposent sur leurs propres indicateurs d\u00E9sactiv\u00E9s par d\u00E9faut :
  <code>executionPreRunModifierUserCode</code> (r\u00E9serv\u00E9 \u00E0 l\u2019administrateur \u2014 applique du code
  modificateur personnalis\u00E9 qui fa\u00E7onne le mod\u00E8le de suite avant l\u2019ex\u00E9cution) et
  <code>executionDataDriver</code> (g\u00E9n\u00E8re des cas de test \u00E0 l\u2019ex\u00E9cution \u00E0 partir d\u2019une source
  de donn\u00E9es CSV face \u00E0 un test <code>[Template]</code>). Les deux sont d\u00E9sactiv\u00E9s par d\u00E9faut et
  destin\u00E9s aux utilisateurs avanc\u00E9s.
</p>
<h4>Voir aussi</h4>
<ul>
  <li><strong>Fichiers d\u2019initialisation de suite</strong> \u2014 vous pouvez \u00E9diter le
  <code>__init__.robot</code> d\u2019une suite dans l\u2019\u00E9diteur ; RoboScope avertit s\u2019il d\u00E9clare une
  section <code>*** Test Cases ***</code>, que Robot Framework interdit dans un fichier
  d\u2019initialisation. Voir <em>Explorateur</em>.</li>
  <li><strong>Nom long &amp; identifiant structurel</strong> \u2014 le nom long complet
  <code>Suite.Sub.Test</code> et l\u2019identifiant structurel (p.&nbsp;ex. <code>s1-t1</code>) de
  chaque test sont affich\u00E9s en lecture seule dans la vue d\u00E9taill\u00E9e du rapport. Voir
  <em>Rapports</em>.</li>
</ul>`,
        tip: 'La section \u00AB Avanc\u00E9 \u00BB reste masqu\u00E9e tant que son indicateur de fonctionnalit\u00E9 n\u2019est pas activ\u00E9 \u2014 RoboScope n\u2019affiche jamais un contr\u00F4le que vous ne pouvez pas utiliser. Un administrateur peut activer les indicateurs dans Param\u00E8tres \u2192 Fonctionnalit\u00E9s.'
      },
      {
        id: 'execution-modifiers',
        title: 'Modificateurs d\u2019ex\u00E9cution & leviers de chargement de code',
        content: `
<p>
  Au-del\u00E0 des simples arguments, RoboScope peut appliquer des <strong>modificateurs
  d\u2019ex\u00E9cution</strong> et deux leviers de chargement de code confin\u00E9s au d\u00E9p\u00F4t. Ce sont des
  <strong>canaux cur\u00E9s</strong>, et non un moyen de contourner la liste de refus : le champ
  d\u2019arguments libres rejette toujours les options de chargement de code pour tout le monde, y
  compris les administrateurs.
</p>
<h4>Modificateurs pr\u00E9- vs post-ex\u00E9cution</h4>
<p>Un modificateur Robot Framework est une classe Python qui transforme le mod\u00E8le de test :</p>
<ul>
  <li><strong>Modificateurs pr\u00E9-ex\u00E9cution</strong> (<code>--prerunmodifier</code>) s\u2019ex\u00E9cutent
  <em>avant</em> contre le mod\u00E8le de suite/test \u2014 p.&nbsp;ex. ajouter des tags, renommer ou filtrer.</li>
  <li><strong>Modificateurs post-ex\u00E9cution</strong> (<code>--prerebotmodifier</code>) s\u2019ex\u00E9cutent
  <em>apr\u00E8s</em> contre le mod\u00E8le de r\u00E9sultats \u2014 le bon point d\u2019accroche pour <strong>pousser les
  r\u00E9sultats vers votre syst\u00E8me de gestion de tests</strong> ou produire un rapport personnalis\u00E9.</li>
</ul>
<h4>\u00C9couteurs en direct</h4>
<p>
  Un <strong>\u00E9couteur</strong> (p.&nbsp;ex. <code>roboscope_live_progress</code>) re\u00E7oit des
  rappels en direct, par \u00E9v\u00E9nement, <em>tout au long</em> de l\u2019ex\u00E9cution (d\u00E9but/fin de chaque test,
  messages de journal) au lieu de transformer le mod\u00E8le une seule fois. Utilisez un \u00E9couteur pour
  diffuser les r\u00E9sultats vers un tableau de bord ou un syst\u00E8me de gestion de tests <em>au fur et \u00E0
  mesure</em> \u2014 contrairement \u00E0 un modificateur post-ex\u00E9cution, qui agit une fois apr\u00E8s le test.
  Les \u00E9couteurs personnalis\u00E9s s\u2019enregistrent via le M\u00CAME registre et les m\u00EAmes niveaux de
  confiance, s\u2019ex\u00E9cutent aux c\u00F4t\u00E9s des \u00E9couteurs int\u00E9gr\u00E9s de RoboScope et ne les remplacent jamais.
</p>
<h4>Trois niveaux de confiance</h4>
<p>RoboScope ne propose que des modificateurs et \u00E9couteurs d\u2019un registre v\u00E9rifi\u00E9, jamais un chemin de classe libre :</p>
<ul>
  <li><strong>Int\u00E9gr\u00E9</strong> \u2014 fourni et v\u00E9rifi\u00E9 par RoboScope. Disponible pour les \u00C9diteurs.</li>
  <li><strong>Organisation</strong> \u2014 enregistr\u00E9 par votre exploitant via la configuration du
  backend (ci-dessous). Approuv\u00E9 au d\u00E9ploiement, donc disponible pour les \u00C9diteurs.</li>
  <li><strong>Code utilisateur</strong> \u2014 un chemin de classe arbitraire fourni \u00E0 l\u2019ex\u00E9cution.
  Admin uniquement, derri\u00E8re un indicateur d\u00E9di\u00E9 et un consentement explicite.</li>
</ul>
<h4>Enregistrer les modificateurs de votre organisation (exploitants)</h4>
<p>
  Un exploitant ajoute des modificateurs uniquement via la <strong>configuration du backend</strong>
  (jamais l\u2019interface), par l\u2019un des deux m\u00E9canismes :
</p>
<ol>
  <li><strong>Point d\u2019entr\u00E9e Python</strong> \u2014 fournir un paquet exposant le groupe de points
  d\u2019entr\u00E9e <code>roboscope.modifiers</code> ; l\u2019installer dans l\u2019environnement backend et il
  s\u2019enregistre au d\u00E9marrage.</li>
  <li><strong>Fichier de configuration</strong> \u2014 pointer <code>ROBOSCOPE_MODIFIERS_CONFIG</code>
  vers un fichier JSON/TOML listant les entr\u00E9es <code>{key, class_path, kind, label}</code>.</li>
</ol>
<p>
  Chaque classe enregistr\u00E9e est valid\u00E9e au d\u00E9marrage ; une entr\u00E9e d\u00E9fectueuse est journalis\u00E9e et
  ignor\u00E9e (jamais un \u00E9chec de d\u00E9marrage). Exemple d\u2019entr\u00E9e pour une synchro r\u00E9sultats&rarr;TMS :
</p>
<pre><code>{
  "modifiers": [
    {
      "key": "tms_sync",
      "class_path": "mycompany.roboscope.TmsSync",
      "kind": "prerebot",
      "label": "Pousser les r\u00E9sultats vers le TMS"
    }
  ]
}</code></pre>
<p>Une fois enregistr\u00E9, l\u2019entr\u00E9e appara\u00EEt dans le s\u00E9lecteur post-ex\u00E9cution de la bo\u00EEte de dialogue.</p>
<h4>Leviers de chargement de code confin\u00E9s au d\u00E9p\u00F4t (admin)</h4>
<p>Deux autres leviers, admin uniquement, chacun derri\u00E8re son indicateur et un consentement explicite :</p>
<ul>
  <li><strong>Chemin Python</strong> (<code>--pythonpath</code>) \u2014 ajouter un r\u00E9pertoire relatif au
  d\u00E9p\u00F4t au chemin d\u2019import (p.&nbsp;ex. pour une biblioth\u00E8que personnalis\u00E9e).</li>
  <li><strong>Fichier de variables</strong> (<code>--variablefile</code>) \u2014 charger des variables
  depuis un fichier du d\u00E9p\u00F4t.</li>
</ul>
<p>Les deux sont <strong>confin\u00E9s \u00E0 l\u2019arborescence du d\u00E9p\u00F4t</strong> \u2014 un chemin qui en sort est rejet\u00E9.</p>`,
        tip: 'Les modificateurs et les leviers de chargement de code peuvent ne pas s\u2019appliquer sur le runner Docker : les classes install\u00E9es dans l\u2019environnement backend ne sont pas importables dans le conteneur de test. Utilisez le runner subprocess.'
      },
      {
        id: 'run-status-table',
        title: 'Tableau des statuts d\u2019ex\u00E9cution',
        content: `
<p>
  La vue principale d\u2019ex\u00E9cution affiche un tableau de toutes les ex\u00E9cutions de tests,
  tri\u00E9es par date de cr\u00E9ation (les plus r\u00E9centes en premier). Chaque ligne affiche\u00A0:
</p>
<table>
  <thead>
    <tr><th>Colonne</th><th>Description</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>ID</strong></td><td>Identifiant unique de l\u2019ex\u00E9cution.</td></tr>
    <tr><td><strong>D\u00E9p\u00F4t</strong></td><td>Le d\u00E9p\u00F4t auquel l\u2019ex\u00E9cution appartient.</td></tr>
    <tr><td><strong>Cible</strong></td><td>Le fichier ou r\u00E9pertoire cibl\u00E9 (ou \u00AB\u00A0tout\u00A0\u00BB si le d\u00E9p\u00F4t entier).</td></tr>
    <tr><td><strong>Statut</strong></td><td>Badge color\u00E9\u00A0: <code>pending</code>, <code>running</code>, <code>passed</code>, <code>failed</code>, <code>error</code>, <code>cancelled</code>, <code>timeout</code>.</td></tr>
    <tr><td><strong>Dur\u00E9e</strong></td><td>Temps \u00E9coul\u00E9 du d\u00E9but \u00E0 la fin.</td></tr>
    <tr><td><strong>D\u00E9clench\u00E9 par</strong></td><td>L\u2019utilisateur ayant lanc\u00E9 l\u2019ex\u00E9cution.</td></tr>
    <tr><td><strong>Cr\u00E9\u00E9</strong></td><td>Horodatage de mise en file d\u2019attente de l\u2019ex\u00E9cution.</td></tr>
  </tbody>
</table>
<p>
  Les badges de statut se mettent \u00E0 jour <strong>en temps r\u00E9el</strong> via WebSocket,
  vous n\u2019avez donc jamais besoin de rafra\u00EEchir la page manuellement.
</p>`
      },
      {
        id: 'run-details',
        title: 'D\u00E9tails et sortie de l\u2019ex\u00E9cution',
        content: `
<p>
  Cliquez sur une ligne d\u2019ex\u00E9cution pour ouvrir la vue <strong>D\u00E9tails de l\u2019ex\u00E9cution</strong>, qui fournit\u00A0:
</p>
<ul>
  <li><strong>M\u00E9tadonn\u00E9es de l\u2019ex\u00E9cution</strong> &mdash; D\u00E9p\u00F4t, chemin cible, d\u00E9clencheur, horodatages, d\u00E9lai d\u2019expiration et statut final.</li>
  <li><strong>Sortie standard (stdout)</strong> &mdash; La sortie console de Robot Framework, diffus\u00E9e en direct pendant l\u2019ex\u00E9cution.</li>
  <li><strong>Sortie d\u2019erreur (stderr)</strong> &mdash; Toute sortie d\u2019erreur du processus Python, utile pour diagnostiquer les plantages ou les erreurs d\u2019import.</li>
</ul>
<p>
  Le panneau de sortie d\u00E9file automatiquement vers le bas pendant les ex\u00E9cutions actives.
  Vous pouvez d\u00E9sactiver le d\u00E9filement automatique pour inspecter la sortie ant\u00E9rieure.
  La sortie est affich\u00E9e en police \u00E0 chasse fixe avec les couleurs ANSI supprim\u00E9es
  pour une meilleure lisibilit\u00E9.
</p>`
      },
      {
        id: 'cancel-retry',
        title: 'Annuler et r\u00E9essayer',
        content: `
<p>
  La page Ex\u00E9cution propose plusieurs actions de contr\u00F4le\u00A0:
</p>
<h4>Annuler une ex\u00E9cution</h4>
<p>
  Cliquez sur le bouton <strong>Annuler</strong> d\u2019une ex\u00E9cution <code>running</code> ou
  <code>pending</code> pour la terminer. Le processus sous-jacent re\u00E7oit un signal de
  terminaison et le sous-processus est r\u00E9ellement arr\u00EAt\u00E9 (pas seulement marqu\u00E9),
  lib\u00E9rant imm\u00E9diatement les ressources. Le statut passe \u00E0 <code>cancelled</code>.
  N\u00E9cessite le r\u00F4le <strong>Runner</strong> ou sup\u00E9rieur.
</p>
<h4>R\u00E9essayer une ex\u00E9cution</h4>
<p>
  Pour les ex\u00E9cutions dans un \u00E9tat terminal (<code>failed</code>, <code>error</code>,
  <code>cancelled</code>, <code>timeout</code>), un bouton <strong>R\u00E9essayer</strong> appara\u00EEt.
  Cliquer dessus cr\u00E9e une nouvelle ex\u00E9cution avec la m\u00EAme configuration (d\u00E9p\u00F4t, cible,
  d\u00E9lai) et la met en file d\u2019attente.
</p>
<h4>Nouvelles tentatives automatiques</h4>
<p>
  <strong>Nouvelles tentatives en cas d\u2019\u00E9chec</strong> (0&ndash;3) dans la bo\u00EEte de
  lancement relance automatiquement l\u2019ex\u00E9cution <em>compl\u00E8te</em> lorsqu\u2019elle se
  termine en <code>failed</code> ou <code>timeout</code> &mdash; pas seulement les tests en \u00E9chec.
  Les ex\u00E9cutions r\u00E9ussies, annul\u00E9es ou en erreur ne sont jamais relanc\u00E9es. Chaque
  tentative appara\u00EEt comme une ex\u00E9cution distincte avec son propre rapport
  (&laquo;&nbsp;Tentative n sur m&nbsp;&raquo;). Indisponible avec les options avanc\u00E9es.
</p>
<h4>Annuler toutes les ex\u00E9cutions</h4>
<p>
  Le bouton <strong>Tout annuler</strong> en haut de la page Ex\u00E9cution termine toutes les
  ex\u00E9cutions <code>running</code> et <code>pending</code> en une seule action. Ceci est utile
  lorsque vous devez lib\u00E9rer l\u2019ex\u00E9cuteur imm\u00E9diatement. N\u00E9cessite le r\u00F4le
  <strong>Runner</strong> ou sup\u00E9rieur.
</p>`,
        tip: 'Utilisez \u00AB\u00A0Tout annuler\u00A0\u00BB avec pr\u00E9caution dans les environnements multi-utilisateurs, car cela affecte les ex\u00E9cutions lanc\u00E9es par tous les utilisateurs.'
      },
      {
        id: 'scheduled-runs',
        title: 'Exécutions planifiées',
        content: `
<p>
  L'onglet <strong>Planifications</strong> de la page Exécution lance automatiquement une cible de dépôt
  selon une expression cron (cinq champs : <code>minute heure jour mois jour-de-semaine</code>, p.&nbsp;ex.
  <code>0 2 * * 1-5</code> pour 02:00 en semaine). Les expressions invalides sont refusées à l'enregistrement.
</p>
<ul>
  <li><strong>Fuseau horaire</strong> &mdash; les champs cron sont évalués dans le fuseau horaire du <strong>serveur</strong>.
      Les colonnes <strong>Dernière exécution</strong> et <strong>Prochaine exécution</strong> s'affichent à l'heure locale de votre navigateur.</li>
  <li><strong>Pulsation</strong> &mdash; le serveur vérifie les planifications échues une fois par minute ; une exécution démarre donc dans la minute environ.</li>
  <li><strong>Pas de chevauchement</strong> &mdash; si l'exécution précédente est encore <code>pending</code> ou <code>running</code>,
      le créneau est ignoré et la planification attend le suivant.</li>
  <li><strong>Exécutée au nom du créateur</strong> &mdash; une exécution planifiée est déclenchée par l'utilisateur qui a créé la planification.
      Si cet utilisateur est désactivé ou supprimé, ou si le dépôt n'existe plus, rien n'est lancé.</li>
  <li><strong>Créneaux manqués</strong> &mdash; si le serveur était arrêté, une planification en retard s'exécute <strong>une seule fois</strong> après le redémarrage ; les créneaux manqués ne sont pas rejoués.</li>
  <li><strong>Exécutions simples uniquement</strong> &mdash; les exécutions planifiées utilisent dépôt, cible, branche, environnement, runner et filtres de tags.
      Elles ne transportent jamais de variables ni d'arguments/modificateurs avancés.</li>
</ul>
<p>
  <strong>Exécuter maintenant</strong> (&#9889;) lance immédiatement une exécution depuis une planification, même en pause,
  sans modifier sa prochaine échéance. Il faut au moins le rôle <strong>Runner</strong> sur le dépôt ;
  créer et modifier des planifications nécessite <strong>Editor</strong>.
</p>`
      },
      {
        id: 'secret-masking',
        title: 'Masquage des valeurs secrètes',
        content: `
<p>
  Les valeurs des variables d’environnement marquées <strong>secrètes</strong> (à partir de quatre caractères) et les jetons
  d’hébergement des dépôts sont remplacés par <code>***</code> partout où l’on peut lire les résultats d’une exécution :
</p>
<ul>
  <li>Après une exécution, subprocess ou Docker, dans chaque fichier texte de sa sortie et dans ses noms de fichiers
      (une capture d’écran nommée d’après un secret est renommée, et la référence du journal suit) ;
      <code>output.xml</code>, <code>log.html</code> et
      <code>report.html</code> sont régénérés à partir de la sortie masquée, et les résultats stockés pour les rapports et
      statistiques en proviennent.</li>
  <li>Dans les vues d’exécution et de rapport, les téléchargements et exports, y compris pour les exécutions stockées auparavant.</li>
  <li>Dans la <strong>sortie en direct</strong> d’un test en cours, avant qu’elle n’atteigne un navigateur.</li>
</ul>
<p>
  Lire la sortie d’une exécution demande le rôle de lecture sur son dépôt.
</p>
<h4>Limites</h4>
<ul>
  <li>Le contenu des captures d’écran et autres fichiers binaires n’est pas masqué : un secret visible sur une page reste
      dans l’image (aucune reconnaissance de texte n’est faite). Gardez les secrets hors de l’écran quand un test prend une
      capture, par exemple en la prenant avant la saisie d’un mot de passe. Un fichier dont le nom masqué ne
      peut pas être donné (déjà pris par un autre fichier, ou sous Windows, où <code>*</code> n’est pas permis
      dans les noms) est supprimé au lieu d’être renommé.</li>
  <li>Une sortie stockée avant cette version, ou avant qu’une variable ne soit marquée secrète, est masquée à la lecture ;
      pour la masquer aussi au stockage (y compris les données compressées de <code>log.html</code>), un administrateur
      appelle <code>POST /api/v1/audit/masking/run</code>.</li>
  <li>Un fichier que le conteneur Docker a laissé dans un dossier où le serveur ne peut pas écrire n’est masqué qu’à la lecture.</li>
  <li>Seule la valeur stockée elle-même est reconnue : un secret de moins de quatre caractères, encodé (par exemple en
      Base64), découpé ou transformé par le test n’est pas masqué, pas plus qu’une valeur dans une variable non marquée secrète.</li>
</ul>
<p>
  L’<strong>Assistant</strong> masque plus largement avant que quoi que ce soit n’atteigne le modèle ou la conversation
  stockée : chaque secret de l’instance (tous les environnements, secrets de signature des webhooks, clés des fournisseurs,
  jetons d’hébergement) et les identifiants contenus dans les URL. Une exécution, une exécution à blanc ou une session
  que l’Assistant lance ne reçoit de l’environnement du serveur que ce dont elle a besoin (PATH, HOME, paramètres
  régionaux, les variables insecure-TLS), plus les variables de l’environnement (définissez-y un proxy comme
  <code>HTTPS_PROXY</code> : celui du serveur n’est pas transmis) ; une exécution ordinaire ne reçoit
  jamais le <code>SECRET_KEY</code> ni le <code>DATABASE_URL</code> de RoboScope.
</p>`
      }
    ]
  },

  // ─── 6. Rapports ───────────────────────────────────────────────────
  {
    id: 'reports',
    title: 'Rapports',
    icon: '\u{1F4CB}',
    subsections: [
      {
        id: 'report-list',
        title: 'Liste des rapports',
        content: `
<p>
  La page <strong>Rapports</strong> affiche tous les rapports de tests g\u00E9n\u00E9r\u00E9s. Apr\u00E8s
  chaque ex\u00E9cution termin\u00E9e, Robot Framework produit un fichier <code>output.xml</code>
  que RoboScope analyse et stocke pour une analyse ult\u00E9rieure.
</p>
<p>Chaque ligne de rapport affiche\u00A0:</p>
<ul>
  <li><strong>ID du rapport</strong> &mdash; Identifiant unique li\u00E9 \u00E0 l\u2019ex\u00E9cution d\u2019origine.</li>
  <li><strong>D\u00E9p\u00F4t</strong> &mdash; Nom du d\u00E9p\u00F4t source.</li>
  <li><strong>R\u00E9ussis / \u00C9chou\u00E9s</strong> &mdash; Nombre de cas de test r\u00E9ussis et \u00E9chou\u00E9s, affich\u00E9s sous forme de badges color\u00E9s.</li>
  <li><strong>Total des tests</strong> &mdash; Nombre total de cas de test.</li>
  <li><strong>Dur\u00E9e</strong> &mdash; Dur\u00E9e totale de l\u2019ex\u00E9cution.</li>
  <li><strong>Cr\u00E9\u00E9</strong> &mdash; Horodatage de la g\u00E9n\u00E9ration du rapport.</li>
</ul>
<p>
  Cliquez sur une ligne pour ouvrir la vue d\u00E9taill\u00E9e du <strong>Rapport</strong>.
</p>`
      },
      {
        id: 'report-detail',
        title: 'Vue d\u00E9taill\u00E9e du rapport',
        content: `
<p>
  La page de d\u00E9tail du rapport propose trois onglets pour analyser les r\u00E9sultats de tests\u00A0:
</p>
<h4>Onglet R\u00E9sum\u00E9</h4>
<p>
  Affiche les cartes KPI (total des tests, r\u00E9ussis, \u00E9chou\u00E9s, dur\u00E9e), un tableau des tests
  \u00E9chou\u00E9s avec les messages d\u2019erreur, et un tableau de tous les r\u00E9sultats de tests avec
  le statut, la suite, la dur\u00E9e et les tags. Cliquer sur le nom d\u2019un test ouvre la vue
  <strong>Historique du test</strong> pour ce test.
</p>
<h4>Onglet Rapport d\u00E9taill\u00E9</h4>
<p>
  Une vue arborescente riche et interactive de l\u2019ex\u00E9cution compl\u00E8te des tests &mdash; similaire
  au <code>log.html</code> de Robot Framework mais int\u00E9gr\u00E9e directement dans RoboScope.
  Elle analyse le fichier <code>output.xml</code> et affiche les suites, tests et mots-cl\u00E9s
  sous forme d\u2019arborescence extensible.
</p>
<p>Fonctionnalit\u00E9s de l\u2019onglet Rapport d\u00E9taill\u00E9\u00A0:</p>
<ul>
  <li><strong>Barre d\u2019outils</strong> &mdash; Boutons <em>Tout d\u00E9plier</em> / <em>Tout replier</em>
      pour ouvrir ou fermer rapidement tous les n\u0153uds de l\u2019arborescence, et un menu d\u00E9roulant
      <em>Filtre de statut</em> pour afficher Tous, R\u00E9ussis uniquement ou \u00C9chou\u00E9s uniquement.</li>
  <li><strong>Statistiques de suite</strong> &mdash; Chaque en-t\u00EAte de suite affiche les compteurs
      de r\u00E9ussite/\u00E9chec (par ex. &#10003; 5 &#10007; 2) \u00E0 c\u00F4t\u00E9 de la dur\u00E9e.</li>
  <li><strong>Horodatages des mots-cl\u00E9s</strong> &mdash; Les mots-cl\u00E9s affichent leur heure de
      d\u00E9but au format <code>HH:MM:SS.sss</code> pour une analyse temporelle pr\u00E9cise.</li>
  <li><strong>Journal des messages</strong> &mdash; Les messages de chaque mot-cl\u00E9 sont affich\u00E9s
      avec horodatage, niveau de log (INFO, WARN, FAIL, DEBUG) et texte du message. Les messages
      sont color\u00E9s selon le niveau.</li>
  <li><strong>Captures d\u2019\u00E9cran int\u00E9gr\u00E9es</strong> &mdash; Les captures d\u2019\u00E9cran Robot Framework
      int\u00E9gr\u00E9es dans les messages (par ex. de SeleniumLibrary) sont affich\u00E9es en ligne avec un
      rendu d\u2019image correct. Les sources d\u2019images sont automatiquement r\u00E9solues vers le point
      d\u2019acc\u00E8s des ressources du rapport.</li>
  <li><strong>Tags et arguments</strong> &mdash; Les tags de test sont affich\u00E9s sous forme de puces
      color\u00E9es, et les arguments des mots-cl\u00E9s sont affich\u00E9s lorsqu\u2019un n\u0153ud de mot-cl\u00E9 est d\u00E9pli\u00E9.</li>
  <li><strong>Mise en \u00E9vidence des erreurs</strong> &mdash; Les tests \u00E9chou\u00E9s affichent leur message
      d\u2019erreur dans un encadr\u00E9 rouge pour une identification rapide.</li>
</ul>
<h4>Onglet Rapport HTML</h4>
<p>
  Int\u00E8gre le rapport HTML original de Robot Framework (<code>report.html</code>) dans une iframe
  avec une barre d\u2019outils pour la navigation (retour au R\u00E9sum\u00E9) et le rechargement. C\u2019est le
  m\u00EAme rapport que vous obtiendriez en ex\u00E9cutant <code>robot</code> en ligne de commande,
  complet avec des graphiques interactifs, des d\u00E9tails de mots-cl\u00E9s et des liens vers les journaux.
</p>`,
        tip: 'Utilisez l\u2019onglet Rapport d\u00E9taill\u00E9 pour un d\u00E9bogage approfondi avec le chronom\u00E9trage au niveau des mots-cl\u00E9s et les captures d\u2019\u00E9cran. Le filtre de statut aide \u00E0 se concentrer rapidement sur les \u00E9checs.'
      },
      {
        id: 'report-download',
        title: 'T\u00E9l\u00E9chargement ZIP',
        content: `
<p>
  Chaque rapport peut \u00EAtre t\u00E9l\u00E9charg\u00E9 sous forme d\u2019<strong>archive ZIP</strong> contenant
  tous les fichiers de sortie g\u00E9n\u00E9r\u00E9s par Robot Framework\u00A0:
</p>
<ul>
  <li><code>output.xml</code> &mdash; Sortie XML lisible par machine.</li>
  <li><code>report.html</code> &mdash; Rapport HTML interactif.</li>
  <li><code>log.html</code> &mdash; Journal d\u2019ex\u00E9cution d\u00E9taill\u00E9.</li>
  <li>Tout artefact suppl\u00E9mentaire (captures d\u2019\u00E9cran, etc.) captur\u00E9 pendant l\u2019ex\u00E9cution.</li>
</ul>
<p>
  Cliquez sur le bouton <strong>T\u00E9l\u00E9charger ZIP</strong> sur la page de d\u00E9tail du rapport.
  L\u2019archive est g\u00E9n\u00E9r\u00E9e c\u00F4t\u00E9 serveur et envoy\u00E9e en streaming \u00E0 votre navigateur.
</p>
<p>
  Pour analyser les r\u00E9sultats dans un tableur ou les transmettre \u00E0 un outil de gestion des tests,
  utilisez <strong>Exporter CSV</strong> ou <strong>Exporter JSON</strong>. Les deux contiennent une ligne
  par test (suite, nom, nom long, statut, dur\u00E9e, tags, d\u00E9but/fin et message d\u2019erreur). Les cellules
  CSV commen\u00E7ant par <code>=</code>, <code>+</code>, <code>-</code> ou <code>@</code> sont pr\u00E9fix\u00E9es
  d\u2019une apostrophe afin que les tableurs ne les ex\u00E9cutent pas comme des formules.
  <strong>Exporter JUnit</strong> t\u00E9l\u00E9charge <code>report_&lt;id&gt;_xunit.xml</code>, la sortie xUnit
  de Robot Framework lui-m\u00EAme (convertie avec <code>rebot</code>), que Jenkins, GitLab et Azure DevOps
  affichent dans leurs tableaux de bord de tests.
</p>`
      },
      {
        id: 'report-bulk-delete',
        title: 'Suppression en masse des rapports',
        content: `
<p>
  Au fil du temps, les rapports accumul\u00E9s peuvent occuper un espace disque important.
  La page Rapports propose deux m\u00E9canismes de suppression\u00A0:
</p>
<ul>
  <li><strong>Suppression individuelle</strong> &mdash; Cliquez sur <strong>Supprimer le rapport</strong> dans le panneau
      de d\u00E9tail d\u2019une ex\u00E9cution (page Ex\u00E9cution) ou dans la page de d\u00E9tail du rapport, pour supprimer un seul rapport
      et ses fichiers. Le r\u00F4le <strong>Editor</strong> sur le d\u00E9p\u00F4t du rapport est requis (archives
      import\u00E9es\u00A0: <strong>Editor</strong> global). L\u2019ex\u00E9cution li\u00E9e est conserv\u00E9e.</li>
  <li><strong>Supprimer tous les rapports</strong> &mdash; Cliquez sur le bouton <strong>Tout supprimer</strong>
      pour effacer tous les rapports du syst\u00E8me. Un dialogue de confirmation vous \u00E9vite de
      supprimer accidentellement des donn\u00E9es. Cette action n\u00E9cessite le r\u00F4le <strong>Admin</strong>.</li>
</ul>
<p>
  <strong>Remarque\u00A0:</strong> La suppression de rapports est d\u00E9finitive. Les fichiers
  de rapport associ\u00E9s sont supprim\u00E9s du r\u00E9pertoire <code>REPORTS_DIR</code> sur le serveur.
</p>`,
        tip: 'Pensez \u00E0 t\u00E9l\u00E9charger les rapports importants en ZIP avant d\u2019effectuer une suppression en masse.'
      },
      {
        id: 'ai-failure-analysis',
        title: 'Analyse IA des erreurs',
        content: `
<p>
  Lorsqu\u2019un rapport contient des tests \u00E9chou\u00E9s, l\u2019onglet R\u00E9sum\u00E9 affiche une
  carte <strong>Analyse IA des erreurs</strong> en bas de page. Cette fonctionnalit\u00E9
  utilise un fournisseur LLM configur\u00E9 pour analyser automatiquement les \u00E9checs
  de tests et sugg\u00E9rer des causes et des correctifs.
</p>
<h4>Pr\u00E9requis</h4>
<ul>
  <li>Au moins un <strong>fournisseur IA</strong> doit \u00EAtre configur\u00E9 dans
      <strong>Param\u00E8tres &gt; Fournisseurs IA</strong> (r\u00F4le Admin requis).</li>
  <li>Le rapport doit contenir au moins un test \u00E9chou\u00E9.</li>
</ul>
<h4>Utilisation</h4>
<ol>
  <li>Acc\u00E9dez \u00E0 un rapport contenant des tests \u00E9chou\u00E9s. La carte d\u2019analyse est disponible \u00E0 <strong>deux endroits</strong>\u00A0:
      <ul>
        <li><strong>Page Rapports</strong> &mdash; Cliquez sur un rapport pour ouvrir la vue d\u00E9taill\u00E9e.</li>
        <li><strong>Page Ex\u00E9cution</strong> &mdash; Cliquez sur un run termin\u00E9 pour ouvrir le panneau de d\u00E9tails.</li>
      </ul>
  </li>
  <li>Faites d\u00E9filer vers le bas jusqu\u2019\u00E0 la carte <strong>Analyse IA des erreurs</strong>
      dans l\u2019onglet R\u00E9sum\u00E9.</li>
  <li>Cliquez sur <strong>Analyser les erreurs</strong>. L\u2019analyse prend g\u00E9n\u00E9ralement
      10 \u00E0 30 secondes selon le nombre d\u2019\u00E9checs et la vitesse du fournisseur LLM.</li>
  <li>Une fois termin\u00E9e, l\u2019analyse est affich\u00E9e en markdown format\u00E9 incluant\u00A0:
      <ul>
        <li><strong>Analyse des causes</strong> &mdash; diagnostic par \u00E9chec</li>
        <li><strong>D\u00E9tection de motifs</strong> &mdash; th\u00E8mes communs entre les \u00E9checs</li>
        <li><strong>Correctifs sugg\u00E9r\u00E9s</strong> &mdash; modifications de code ou de configuration</li>
        <li><strong>Classement par priorit\u00E9</strong> &mdash; CRITICAL / HIGH / MEDIUM / LOW</li>
      </ul>
  </li>
</ol>
<h4>\u00C9tats</h4>
<ul>
  <li><strong>Aucun fournisseur</strong> &mdash; Si aucun fournisseur IA n\u2019est configur\u00E9,
      un message vous dirige vers la page Param\u00E8tres.</li>
  <li><strong>Chargement</strong> &mdash; Un indicateur de progression est affich\u00E9 pendant le traitement.</li>
  <li><strong>Erreur</strong> &mdash; Si l\u2019analyse \u00E9choue (ex. : limite de d\u00E9bit API), le message
      d\u2019erreur est affich\u00E9 avec un bouton R\u00E9essayer.</li>
  <li><strong>Termin\u00E9e</strong> &mdash; Le r\u00E9sultat est affich\u00E9 avec un compteur de tokens
      et un bouton pour relancer l\u2019analyse.</li>
</ul>
<h4>Langue de sortie</h4>
<p>
  L\u2019analyse est g\u00E9n\u00E9r\u00E9e dans la <strong>langue actuellement s\u00E9lectionn\u00E9e dans
  l\u2019interface</strong> (EN/DE/FR/ES/ZH) &mdash; le texte, les titres et le r\u00E9sum\u00E9
  sont localis\u00E9s, tandis que le code, les mots-cl\u00E9s Robot Framework, les chemins de
  fichiers et les correctifs sugg\u00E9r\u00E9s restent verbatim afin de demeurer valides.
</p>
<h4>Correctifs sugg\u00E9r\u00E9s &amp; correction en un clic</h4>
<p>
  Lorsqu\u2019un correctif est suffisamment concret, l\u2019analyse le pr\u00E9sente sous forme de
  <strong>patch</strong> au format diff unifi\u00E9 sous le texte, en indiquant le fichier
  concern\u00E9. Pour chaque patch, vous pouvez\u00A0:
</p>
<ul>
  <li><strong>Corriger automatiquement</strong> &mdash; applique le patch directement
      au fichier dans le d\u00E9p\u00F4t. La modification est appliqu\u00E9e <em>en priorit\u00E9 par le
      contexte</em> (les num\u00E9ros de ligne du diff sont indicatifs) et est
      <strong>refus\u00E9e</strong> si les lignes environnantes ne correspondent plus au
      fichier actuel &mdash; ainsi un patch obsol\u00E8te ne peut jamais corrompre
      silencieusement un test. V\u00E9rifiez d\u2019abord le diff\u00A0; l\u2019application est une
      action explicite, en un clic.</li>
  <li><strong>Copier le patch</strong> &mdash; copie le diff unifi\u00E9 dans le
      presse-papiers pour une application manuelle dans votre \u00E9diteur.</li>
</ul>
<p>
  L\u2019analyse est limit\u00E9e \u00E0 l\u2019ex\u00E9cution pour laquelle elle a \u00E9t\u00E9 g\u00E9n\u00E9r\u00E9e\u00A0: ouvrir une
  autre ex\u00E9cution affiche l\u2019analyse propre \u00E0 cette ex\u00E9cution (ou aucune pour l\u2019instant),
  jamais un r\u00E9sultat obsol\u00E8te d\u2019une ex\u00E9cution consult\u00E9e pr\u00E9c\u00E9demment.
</p>
<p>
  L\u2019analyse s\u2019ex\u00E9cute en t\u00E2che de fond et ne bloque pas les autres op\u00E9rations.
  Chaque analyse est un appel LLM ind\u00E9pendant &mdash; une r\u00E9analyse peut produire
  des r\u00E9sultats diff\u00E9rents.
</p>
<h4>Enrichissement rf-mcp</h4>
<p>
  Si le <strong>serveur rf-mcp</strong> est en cours d\u2019ex\u00E9cution (configur\u00E9 dans Param\u00E8tres &gt; Robot Framework Knowledge),
  l\u2019analyse est automatiquement enrichie avec la documentation des mots-cl\u00E9s Robot Framework.
  Le syst\u00E8me extrait les noms de mots-cl\u00E9s des messages d\u2019erreur (par ex. \u00AB\u00A0No keyword with name
  \u2018Click Element\u2019 found\u00A0\u00BB) et recherche leur documentation via rf-mcp.
  Cela fournit au LLM des signatures de mots-cl\u00E9s pr\u00E9cises et des exemples d\u2019utilisation,
  ce qui am\u00E9liore la qualit\u00E9 des suggestions de correctifs.
</p>`,
        tip: 'L\u2019analyse IA fonctionne mieux avec des messages d\u2019erreur descriptifs. Si vos tests utilisent des messages d\u2019\u00E9chec personnalis\u00E9s, le LLM peut fournir des suggestions plus sp\u00E9cifiques. Activez le serveur rf-mcp pour de meilleurs r\u00E9sultats.'
      }
    ]
  },

  // ─── 7. Statistiques ─────────────────────────────────────────────
  {
    id: 'statistics',
    title: 'Statistiques',
    icon: '\u{1F4C8}',
    subsections: [
      {
        id: 'stats-overview',
        title: 'Aper\u00E7u des statistiques',
        content: `
<p>
  La page <strong>Statistiques</strong> offre des informations bas\u00E9es sur les donn\u00E9es
  concernant votre activit\u00E9 de test au fil du temps. Elle combine des cartes KPI,
  des graphiques de tendances et la d\u00E9tection de tests instables pour vous aider
  \u00E0 comprendre les tendances de qualit\u00E9 et \u00E0 identifier les zones probl\u00E9matiques.
</p>
<p>
  Toutes les donn\u00E9es sont accessibles \u00E0 tout utilisateur authentifi\u00E9 (Viewer et sup\u00E9rieur).
  La page r\u00E9cup\u00E8re automatiquement les donn\u00E9es fra\u00EEches lorsque les filtres sont modifi\u00E9s.
</p>`
      },
      {
        id: 'stats-filters',
        title: 'Filtres de p\u00E9riode et de d\u00E9p\u00F4t',
        content: `
<p>
  Deux contr\u00F4les de filtrage apparaissent en haut de la page Statistiques\u00A0:
</p>
<h4>P\u00E9riode</h4>
<p>
  S\u00E9lectionnez une fen\u00EAtre temporelle pr\u00E9d\u00E9finie pour toutes les statistiques\u00A0:
</p>
<ul>
  <li><strong>7 jours</strong> &mdash; Activit\u00E9 de la derni\u00E8re semaine.</li>
  <li><strong>14 jours</strong> &mdash; Deux derni\u00E8res semaines.</li>
  <li><strong>30 jours</strong> &mdash; Dernier mois (par d\u00E9faut).</li>
  <li><strong>90 jours</strong> &mdash; Dernier trimestre.</li>
  <li><strong>1 an</strong> &mdash; 365 derniers jours.</li>
</ul>
<h4>Filtre de d\u00E9p\u00F4t</h4>
<p>
  S\u00E9lectionnez \u00E9ventuellement un d\u00E9p\u00F4t sp\u00E9cifique pour affiner les statistiques.
  Lorsque le filtre est sur <strong>Tous les d\u00E9p\u00F4ts</strong>, les donn\u00E9es agr\u00E9g\u00E9es
  de tous les d\u00E9p\u00F4ts sont affich\u00E9es.
</p>
<p>
  La modification de l\u2019un ou l\u2019autre filtre rafra\u00EEchit imm\u00E9diatement toutes les cartes KPI,
  graphiques et tableaux de la page.
</p>`
      },
      {
        id: 'stats-kpi',
        title: 'Cartes KPI et graphique du taux de r\u00E9ussite',
        content: `
<p>
  Les cartes KPI des Statistiques offrent une vue plus d\u00E9taill\u00E9e que le Tableau de bord\u00A0:
</p>
<ul>
  <li><strong>Total des ex\u00E9cutions</strong> &mdash; Nombre d\u2019ex\u00E9cutions termin\u00E9es dans la p\u00E9riode s\u00E9lectionn\u00E9e.</li>
  <li><strong>Taux de r\u00E9ussite</strong> &mdash; Pourcentage d\u2019ex\u00E9cutions enti\u00E8rement r\u00E9ussies.</li>
  <li><strong>Dur\u00E9e moyenne</strong> &mdash; Temps moyen d\u2019ex\u00E9cution.</li>
  <li><strong>Tests instables</strong> &mdash; Nombre de tests alternant entre r\u00E9ussite et \u00E9chec.</li>
</ul>
<h4>Taux de r\u00E9ussite dans le temps</h4>
<p>
  Un diagramme \u00E0 barres montre le taux de r\u00E9ussite quotidien pour la p\u00E9riode
  s\u00E9lectionn\u00E9e. L\u2019axe X repr\u00E9sente les dates et l\u2019axe Y le pourcentage
  (0&ndash;100\u00A0%)\u00A0; survolez une barre pour obtenir la valeur exacte et le nombre
  d\u2019ex\u00E9cutions. L\u2019axe est une chronologie continue\u00A0: chaque jour calendaire de
  l\u2019intervalle re\u00E7oit la m\u00EAme largeur d\u2019emplacement, et les jours
  <strong>sans ex\u00E9cution</strong> s\u2019affichent comme un espace vide (une ligne de
  base discr\u00E8te, sans barre) au lieu d\u2019\u00EAtre compress\u00E9s &mdash; ainsi l\u2019espacement
  entre les barres refl\u00E8te le temps r\u00E9ellement \u00E9coul\u00E9 et permet de rep\u00E9rer
  facilement les r\u00E9gressions ou les am\u00E9liorations.
</p>`,
        tip: 'Une tendance \u00E0 la baisse du taux de r\u00E9ussite indique souvent des modifications de code introduisant des \u00E9checs. Examinez les dates sp\u00E9cifiques des baisses.'
      },
      {
        id: 'pass-fail-trend',
        title: 'Tendance r\u00E9ussite/\u00E9chec',
        content: `
<p>
  Un <strong>graphique en barres empil\u00E9es</strong> visualise le nombre de cas de test
  r\u00E9ussis vs. \u00E9chou\u00E9s par jour (ou par semaine pour les p\u00E9riodes plus longues).
  Cela compl\u00E8te le graphique du taux de r\u00E9ussite en montrant les volumes absolus\u00A0:
</p>
<ul>
  <li><strong>Barres vertes</strong> repr\u00E9sentent les cas de test r\u00E9ussis.</li>
  <li><strong>Barres rouges</strong> repr\u00E9sentent les cas de test \u00E9chou\u00E9s.</li>
</ul>
<p>
  Un volume \u00E9lev\u00E9 de vert avec des pics rouges occasionnels indique une suite de tests
  g\u00E9n\u00E9ralement saine avec des probl\u00E8mes ponctuels. Des barres rouges constantes sugg\u00E8rent
  des probl\u00E8mes syst\u00E9miques n\u00E9cessitant une attention particuli\u00E8re.
</p>`
      },
      {
        id: 'flaky-detection',
        title: 'D\u00E9tection des tests instables',
        content: `
<p>
  Un <strong>test instable</strong> (flaky) est un test qui alterne entre r\u00E9ussite et \u00E9chec
  sans aucun changement de code. RoboScope d\u00E9tecte les tests instables en analysant
  l\u2019historique de r\u00E9ussite/\u00E9chec des cas de test individuels sur la p\u00E9riode s\u00E9lectionn\u00E9e.
</p>
<p>
  Le tableau des tests instables affiche\u00A0:
</p>
<table>
  <thead>
    <tr><th>Colonne</th><th>Description</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Nom du test</strong></td><td>Nom complet qualifi\u00E9 du cas de test instable.</td></tr>
    <tr><td><strong>Nombre de basculements</strong></td><td>Nombre de fois o\u00F9 le r\u00E9sultat a chang\u00E9 (r\u00E9ussite&rarr;\u00E9chec ou \u00E9chec&rarr;r\u00E9ussite).</td></tr>
    <tr><td><strong>Taux de r\u00E9ussite</strong></td><td>Pourcentage d\u2019ex\u00E9cutions o\u00F9 le test a r\u00E9ussi.</td></tr>
    <tr><td><strong>Dernier r\u00E9sultat</strong></td><td>R\u00E9sultat le plus r\u00E9cent (badge r\u00E9ussi ou \u00E9chou\u00E9).</td></tr>
  </tbody>
</table>
<p>
  Les tests sont class\u00E9s par nombre de basculements d\u00E9croissant. Un nombre \u00E9lev\u00E9 de
  basculements indique des tests peu fiables qui doivent \u00EAtre examin\u00E9s pour des
  probl\u00E8mes de timing, de d\u00E9pendances d\u2019environnement ou de comportement non d\u00E9terministe.
</p>`,
        tip: 'Les tests instables \u00E9rodent la confiance dans votre suite de tests. Donnez la priorit\u00E9 \u00E0 la correction des tests ayant le plus grand nombre de basculements.'
      },
      {
        id: 'stats-refresh',
        title: 'Rafra\u00EEchissement et obsolescence des donn\u00E9es',
        content: `
<p>
  Les donn\u00E9es statistiques peuvent devenir obsol\u00E8tes \u00E0 mesure que de nouvelles ex\u00E9cutions
  se terminent. Une banni\u00E8re d\u2019obsolescence appara\u00EEt en haut de la page Statistiques
  lorsque les donn\u00E9es n\u2019ont pas \u00E9t\u00E9 rafra\u00EEchies r\u00E9cemment.
</p>
<h4>Rafra\u00EEchissement manuel</h4>
<p>
  Cliquez sur le bouton <strong>Rafra\u00EEchir</strong> pour recharger toutes les cartes KPI,
  graphiques et tableaux avec les derni\u00E8res donn\u00E9es. Cela r\u00E9-agr\u00E8ge les statistiques
  depuis la base de donn\u00E9es pour les filtres actuellement s\u00E9lectionn\u00E9s.
</p>
<h4>Onglets Vue d\u2019ensemble et Analyse approfondie</h4>
<p>
  La page Statistiques est divis\u00E9e en deux onglets\u00A0:
</p>
<ul>
  <li><strong>Vue d\u2019ensemble</strong> &mdash; Cartes KPI, graphique du taux de r\u00E9ussite, tendance r\u00E9ussite/\u00E9chec et d\u00E9tection des tests instables.</li>
  <li><strong>Analyse approfondie</strong> &mdash; Analyse \u00E0 la demande des analyses de mots-cl\u00E9s, m\u00E9triques de qualit\u00E9 des tests, indicateurs de maintenance et analyse du code source. S\u00E9lectionnez des KPIs sp\u00E9cifiques et lancez une analyse pour explorer des informations plus d\u00E9taill\u00E9es.</li>
</ul>
<h4>Analyse du code source (Nouveau)</h4>
<p>
  Lorsqu\u2019un projet est s\u00E9lectionn\u00E9, deux KPIs suppl\u00E9mentaires deviennent disponibles dans la cat\u00E9gorie <em>Analyse du code source</em>\u00A0:
</p>
<ul>
  <li><strong>Analyse des tests sources</strong> &mdash; Analyse vos fichiers <code>.robot</code> directement\u00A0: nombre de cas de test par fichier, lignes moyennes et \u00E9tapes de mots-cl\u00E9s par test, mots-cl\u00E9s les plus utilis\u00E9s et d\u00E9composition par fichier.</li>
  <li><strong>Imports de biblioth\u00E8ques sources</strong> &mdash; Montre quelles biblioth\u00E8ques Robot Framework sont import\u00E9es dans vos fichiers <code>.robot</code> et <code>.resource</code>, combien de fichiers utilisent chaque biblioth\u00E8que et leur distribution relative.</li>
</ul>
<p>
  Ces KPIs fonctionnent ind\u00E9pendamment des rapports d\u2019ex\u00E9cution &mdash; ils analysent les fichiers sources sur le disque, vous obtenez donc des informations m\u00EAme avant d\u2019ex\u00E9cuter des tests.
</p>
<h4>Correction de la distribution des biblioth\u00E8ques</h4>
<p>
  Le KPI <em>Distribution des biblioth\u00E8ques</em> (dans la cat\u00E9gorie Analyse des mots-cl\u00E9s) r\u00E9sout d\u00E9sormais correctement les noms de biblioth\u00E8ques pour les mots-cl\u00E9s Robot Framework bien connus. Auparavant, de nombreux mots-cl\u00E9s \u00E9taient affich\u00E9s comme \u00AB\u00A0Inconnu\u00A0\u00BB car le <code>output.xml</code> n\u2019incluait pas toujours l\u2019attribut de biblioth\u00E8que. Le syst\u00E8me utilise d\u00E9sormais un mapping int\u00E9gr\u00E9 de plus de 500 mots-cl\u00E9s vers leurs biblioth\u00E8ques (BuiltIn, Collections, SeleniumLibrary, Browser, RequestsLibrary, etc.).
</p>`,
        tip: 'Utilisez l\u2019onglet Analyse approfondie pour \u00E9tudier les dur\u00E9es des mots-cl\u00E9s, la densit\u00E9 des assertions et les mod\u00E8les d\u2019erreurs dans vos suites de tests. S\u00E9lectionnez un projet pour activer les KPIs d\u2019analyse du code source.'
      }
    ]
  },

  // ─── 8. Environnements ──────────────────────────────────────────────
  // ─── 7.5 Auto-guérison & Résilience ──────────────────────────────────
  {
    id: 'self-healing',
    title: 'Auto-guérison & Résilience',
    icon: '🩹',
    subsections: [
      {
        id: 'self-healing-overview',
        title: 'Comment fonctionne l’auto-guérison',
        content: `
<p>
  Les tests dérivent. Un développeur renomme <code>id=submit</code> en
  <code>id=submit-btn</code>, ou enveloppe un bouton dans un nouveau <code>&lt;form&gt;</code>,
  et tous les tests qui référençaient l’ancien locator cassent. La bibliothèque
  d’auto-guérison de RoboScope réessaie les sélecteurs en échec à l’exécution contre
  le DOM vivant &mdash; le test réussit pendant que RoboScope enregistre la substitution
  pour revue.
</p>
<h4>Opt-in par mot-clé</h4>
<p>
  L’auto-guérison n’est pas automatique. Importez la bibliothèque et utilisez la
  variante guérie au lieu du mot-clé Browser standard :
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
<h4>Trois étages de repli, dans l’ordre</h4>
<ol>
  <li><strong>Recherche dans le sidecar</strong> &mdash; si le fichier <code>.robot</code> a un
  frère <code>&lt;name&gt;.rbs.json</code> du Recorder v2, RoboScope consulte la liste de
  candidats classés captés à l’enregistrement.</li>
  <li><strong>Transposition de stratégie</strong> &mdash; <code>id=submit</code> teste
  <code>[data-testid=submit]</code>, <code>text=submit</code>, <code>css=input#submit</code>,
  <code>role=button[name="submit"]</code>. Chaque candidat est vérifié sur le DOM vivant
  via <code>Get Element Count</code> avant d’être essayé &mdash; les non-uniques / zéro
  correspondance sont écartés.</li>
  <li><strong>Parcours DOM par empreinte</strong> &mdash; dernier recours. Si l’enregistrement
  a stocké une empreinte d’élément (tag + id + testid + classes + rôle + texte +
  chaîne d’ancêtres), RoboScope scanne les éléments interactifs et choisit la meilleure
  similarité multi-signaux au-dessus d’un seuil de confiance.</li>
</ol>`,
        tip: 'L’auto-guérison ne se déclenche que sur des erreurs de sélecteur (Element not found, timeout de locator). Les échecs d’assertion et autres erreurs se propagent intacts — RoboScope refuse de masquer une vraie régression par une substitution silencieuse.'
      },
      {
        id: 'self-healing-safety',
        title: 'Enveloppe de sécurité',
        content: `
<p>
  Cliquer sur le mauvais élément à l’exécution est pire qu’échouer. Chaque opération
  de guérison passe par quatre garde-fous :
</p>
<ul>
  <li><strong>Budget par test</strong> &mdash; au plus trois guérisons par test par défaut.</li>
  <li><strong>Seuil de confiance</strong> &mdash; les mots-clés modifiants exigent 0.7+,
  les sondes en lecture seule 0.5+.</li>
  <li><strong>Budget de réessai par appel</strong> &mdash; une alternative, puis abandon.</li>
  <li><strong>Classification suspect</strong> &mdash; après le run, les guérisons sont
  croisées avec le résultat de chaque test. Passé → <em>confirmé</em> ;
  échoué → <em>suspect</em> (la substitution a peut-être cliqué le mauvais élément).
  Seules les guérisons confirmées offrent un bouton Appliquer le patch.</li>
</ul>
<h4>Sortie de secours : le tag <code>no-heal</code></h4>
<p>
  Les exécutions CI strictes peuvent désactiver la guérison par test en ajoutant le
  tag <code>no-heal</code>. Les mots-clés <code>Heal *</code> délèguent alors directement
  sans aucune tentative.
</p>`,
        tip: 'Seuils par défaut, budgets et chemin du sidecar sont tous configurables en arguments à l’import de la Library.'
      },
      {
        id: 'self-healing-report',
        title: 'Rapport de guérison dans le détail du run',
        content: `
<p>
  Chaque guérison réussie est ajoutée à <code>&lt;output_dir&gt;/heal_audit.jsonl</code>
  avec l’horodatage, le mot-clé, le sélecteur d’origine, le sélecteur guéri, la
  confiance et la source. Le panneau de détail du run parse ce fichier et affiche
  une carte compacte <strong>Sélecteurs auto-guéris</strong>.
</p>
<ul>
  <li><strong>🩹 Confirmé</strong> &mdash; le test est passé après la guérison. Propose
  <em>Copier le patch</em> et <em>Appliquer le patch</em> (Editor+ uniquement).</li>
  <li><strong>⚠️ Suspect</strong> &mdash; le test a échoué après la guérison. <em>Aucun</em>
  bouton de patch n’est proposé.</li>
</ul>
<h4>Sécurité de l’application du patch</h4>
<p>
  L’endpoint écrit le patch atomiquement (fichier temp + rename), refuse les appels
  suspects / hors bornes / viewer, refuse d’écrire si la ligne du sélecteur d’origine
  est absente ou ambiguë, et est idempotent.
</p>`,
      },
      {
        id: 'self-healing-diagnosis',
        title: 'Diagnostic de sélecteurs sur les runs en échec',
        content: `
<p>
  Pour les runs en échec qui n’ont <em>pas</em> guéri, RoboScope aide encore : il
  scanne la sortie du run à la recherche de signatures d’échec de locator et
  recherche chacune dans le sidecar de l’enregistrement. Une carte
  <strong>Diagnostic de sélecteurs</strong> montre le sélecteur en échec et les
  alternatives classées — un clic pour copier.
</p>`,
      },
      {
        id: 'self-healing-rate-kpi',
        title: 'KPI de taux de guérison',
        content: `
<p>
  La guérison est un indicateur avancé. Un taux de guérison qui monte signifie que
  la suite de tests dérive contre l’application. La vue d’ensemble des statistiques
  affiche ce signal via la carte <strong>🩹 Sélecteurs auto-guéris</strong> : grand
  nombre, sous-ligne avec part de runs, badges confirmés/suspects, sparkline.
</p>`,
        tip: 'Surveillez la colonne Suspect. Un flot constant signifie que les heuristiques sont fausses pour votre codebase — ouvrez un ticket.'
      },
      {
        id: 'flaky-quarantine',
        title: 'Quarantaine des tests instables',
        content: `
<p>
  RoboScope détecte automatiquement les tests instables dans la table <strong>Tests
  instables</strong> de la page Statistiques. La <strong>quarantaine</strong> permet de
  les marquer pour qu’ils soient sautés à l’exécution.
</p>
<h4>Marquer un test en quarantaine</h4>
<ul>
  <li>Ouvrez <strong>Statistiques</strong>, localisez la table.</li>
  <li>Editor+ voient un bouton <strong>Mettre en sourdine</strong>. Clic → test enregistré.</li>
  <li>La ligne reçoit un badge <strong>🔕 En quarantaine</strong>.</li>
</ul>
<h4>Effet à l’exécution</h4>
<p>
  RoboScope enregistre un listener Robot Framework qui appelle <code>BuiltIn().skip()</code>
  sur les tests correspondants. Ils apparaissent en <code>SKIP</code> dans
  <code>output.xml</code> — pas en <code>FAIL</code>.
</p>`,
        tip: 'La quarantaine est toujours active. Lever via le même bouton.'
      },
      {
        id: 'self-healing-ai-patches',
        title: 'Patches générés par l’IA',
        content: `
<p>
  Quand vous lancez <strong>Analyser les erreurs</strong>, le LLM émet des patches
  unified-diff à côté de l’analyse en prose quand le correctif est suffisamment
  concret. Une section <strong>Patches suggérés</strong> apparaît avec aperçu diff
  par fichier et bouton <em>Copier le patch</em>.
</p>
<p>
  Ces patches sont des <em>suggestions</em> — jamais appliqués automatiquement. La
  RoboScope-App ne modifiera pas votre dépôt sans action explicite de votre part.
</p>`,
        tip: 'Les échecs ambigus ne produisent jamais de bloc de patch.'
      },
    ],
  },
  {
    id: 'environments',
    title: 'Environnements',
    icon: '\u2699\uFE0F',
    subsections: [
      {
        id: 'env-overview',
        title: 'Gestion des environnements',
        content: `
<p>
  La page <strong>Environnements</strong> permet de cr\u00E9er et g\u00E9rer des environnements
  virtuels Python isol\u00E9s pour l\u2019ex\u00E9cution des tests. Chaque environnement peut avoir
  son propre ensemble de paquets install\u00E9s et de variables d\u2019environnement, vous
  permettant d\u2019ex\u00E9cuter des tests avec diff\u00E9rentes configurations sans conflits.
</p>
<p>
  Les environnements sont stock\u00E9s dans le r\u00E9pertoire <code>VENVS_DIR</code>
  (par d\u00E9faut\u00A0: <code>~/.roboscope/venvs</code>). La gestion des environnements
  n\u00E9cessite le r\u00F4le <strong>Editor</strong> ou sup\u00E9rieur.
</p>`
      },
      {
        id: 'create-venv',
        title: 'Cr\u00E9er un environnement virtuel',
        content: `
<p>
  Pour cr\u00E9er un nouvel environnement virtuel Python\u00A0:
</p>
<p>
  Si un projet n’a pas encore d’environnement, son éditeur affiche <strong>Configurer l’environnement automatiquement</strong> : un clic crée l’environnement par défaut avec Robot Framework et les bibliothèques principales et l’attribue au projet.
</p>
<ol>
  <li>Cliquez sur <strong>Nouvel environnement</strong> sur la page Environnements.</li>
  <li>Saisissez un <strong>Nom</strong> pour l\u2019environnement (par ex. <code>rf7-selenium</code>).</li>
  <li>Fournissez \u00E9ventuellement une <strong>Description</strong> de l\u2019usage pr\u00E9vu.</li>
  <li>Cliquez sur <strong>Cr\u00E9er</strong>.</li>
</ol>
<p>
  RoboScope cr\u00E9e un <code>venv</code> Python en arri\u00E8re-plan en utilisant le Python syst\u00E8me.
  Le processus de cr\u00E9ation prend g\u00E9n\u00E9ralement quelques secondes. Une fois pr\u00EAt, le statut
  de l\u2019environnement passe de <code>creating</code> \u00E0 <code>ready</code>.
</p>
<p>
  Chaque environnement inclut automatiquement <code>pip</code> et <code>setuptools</code>.
  Vous devrez ensuite installer Robot Framework et les biblioth\u00E8ques n\u00E9cessaires.
</p>`,
        tip: 'Nommez les environnements de mani\u00E8re descriptive, par ex. \u00AB\u00A0rf7-browser\u00A0\u00BB ou \u00AB\u00A0rf6-selenium\u00A0\u00BB, pour que les membres de l\u2019\u00E9quipe sachent quelles biblioth\u00E8ques sont incluses.'
      },
      {
        id: 'env-python-source',
        title: 'Source Python : interpréteur de RoboScope ou venv importé',
        content: `
<p>
  Lors de la création d'un environnement, vous choisissez l'origine de son Python :
</p>
<ul>
  <li><strong>Nouvel environnement virtuel</strong> (par défaut) : RoboScope crée et gère un venv
  <code>uv</code> sous <code>VENVS_DIR</code>.</li>
  <li><strong>Environnement Python de RoboScope</strong> : les tests s'exécutent avec l'interpréteur
  dans lequel RoboScope a été démarré. Aucun venv supplémentaire n'est créé ; toutes les
  bibliothèques livrées avec RoboScope (Robot Framework, Browser, RoboScopeHeal, …) sont
  disponibles immédiatement. Les paquets installés ici sont partagés avec RoboScope, la
  désinstallation est donc bloquée.</li>
  <li><strong>Importer un environnement virtuel existant</strong> : RoboScope utilise un venv déjà
  présent sur le serveur (le dossier contenant <code>bin/python</code>, sous Windows
  <code>Scripts\\python.exe</code>). La version de Python est détectée automatiquement.</li>
</ul>
<p>
  Ces deux dernières options nécessitent le rôle <strong>Admin</strong>. RoboScope ne supprime
  jamais un venv importé ni son propre interpréteur : supprimer un tel environnement le retire
  seulement de RoboScope. La carte affiche un badge <em>Python de RoboScope</em> ou
  <em>venv importé</em>.
</p>`
      },
      {
        id: 'install-packages',
        title: 'Installer des paquets',
        content: `
<p>
  Apr\u00E8s avoir cr\u00E9\u00E9 un environnement, vous pouvez installer des paquets Python de deux mani\u00E8res\u00A0:
</p>
<h4>Biblioth\u00E8ques Robot Framework populaires</h4>
<p>
  Une liste curatrice de paquets couramment utilis\u00E9s est disponible pour une installation en un clic\u00A0:
</p>
<ul>
  <li><code>robotframework</code> &mdash; Le c\u0153ur de Robot Framework.</li>
  <li><code>robotframework-seleniumlibrary</code> &mdash; Tests navigateur bas\u00E9s sur Selenium.</li>
  <li><code>robotframework-browser</code> &mdash; Tests navigateur Playwright (n\u00E9cessite Node.js + <code>rfbrowser init</code>).</li>
  <li><code>robotframework-browser-batteries</code> &mdash; Tests navigateur Playwright, autonome (pas de Node.js, recommand\u00E9).</li>
  <li><code>robotframework-requests</code> &mdash; Tests d\u2019API HTTP.</li>
  <li><code>robotframework-databaselibrary</code> &mdash; Tests de base de donn\u00E9es.</li>
  <li><code>robotframework-sshlibrary</code> &mdash; Connexions SSH.</li>
  <li><code>robotframework-excellibrary</code> &mdash; Manipulation de fichiers Excel.</li>
</ul>
<h4>Recherche PyPI</h4>
<p>
  Pour tout autre paquet, utilisez le <strong>champ de recherche</strong> pour trouver des
  paquets sur PyPI. Saisissez un nom de paquet, s\u00E9lectionnez la version souhait\u00E9e et
  cliquez sur <strong>Installer</strong>. L\u2019installation s\u2019ex\u00E9cute en t\u00E2che de fond et
  la liste des paquets se met \u00E0 jour une fois termin\u00E9e.
</p>
<p>
  Les paquets install\u00E9s sont affich\u00E9s dans un tableau avec leur nom, version et un
  bouton <strong>D\u00E9sinstaller</strong>.
</p>`,
        tip: 'Installez toujours robotframework en premier avant d\u2019ajouter les paquets de biblioth\u00E8ques pour \u00E9viter les probl\u00E8mes de d\u00E9pendances.'
      },
      {
        id: 'env-variables',
        title: 'Variables d\u2019environnement',
        content: `
<p>
  Chaque environnement peut d\u00E9finir des <strong>variables d\u2019environnement</strong> qui sont
  inject\u00E9es dans le processus lors de l\u2019ex\u00E9cution des tests. C\u2019est utile pour\u00A0:
</p>
<ul>
  <li>D\u00E9finir <code>BROWSER</code> pour contr\u00F4ler quel navigateur Selenium utilise.</li>
  <li>Fournir <code>BASE_URL</code> pour la configuration de l\u2019application test\u00E9e.</li>
  <li>Stocker <code>API_KEY</code> ou d\u2019autres identifiants sans les coder en dur dans les fichiers de test.</li>
</ul>
<p>
  Pour g\u00E9rer les variables, d\u00E9pliez un environnement sur la page
  <strong>Environnements</strong> et utilisez la section <strong>Variables</strong> (r\u00F4le
  \u00C9diteur ou sup\u00E9rieur). Cliquez sur <strong>Ajouter une variable</strong> pour cr\u00E9er une
  entr\u00E9e, sur <strong>Modifier</strong> pour la changer ou sur <strong>Supprimer</strong> pour
  la retirer. Les noms doivent \u00EAtre des noms de variables d\u2019environnement valides (lettres,
  chiffres, tirets bas). Les noms qui casseraient l\u2019environnement Python ou chargeraient du code
  tiers \u2014 comme <code>PATH</code>, <code>VIRTUAL_ENV</code>, <code>PYTHONPATH</code>,
  <code>PYTHONHOME</code>, <code>LD_PRELOAD</code> ou <code>DYLD_*</code> \u2014 sont refus\u00E9s.
</p>
<p>
  Chaque ex\u00E9cution qui utilise l\u2019environnement re\u00E7oit les variables comme variables
  d\u2019environnement du processus \u2014 en local comme dans les conteneurs Docker. Lisez-les dans une
  suite via <code>%{BASE_URL}</code>, p. ex. <code>Should Be Equal    %{BASE_URL}    https://staging</code>.
  Si une variable d\u2019ex\u00E9cution (<code>ROBOT_&lt;nom&gt;</code> dans Docker) porte le m\u00EAme nom,
  la variable d\u2019ex\u00E9cution l\u2019emporte.
  L\u2019\u00E9diteur de flux v\u00E9rifie chaque <code>%{NAME}</code> par rapport \u00E0 l\u2019environnement du
  d\u00E9p\u00F4t (le sien, sinon celui par d\u00E9faut) et marque en orange les noms non d\u00E9finis \u2014 un simple
  avertissement, car l\u2019environnement du serveur peut encore les fournir.
</p>
<p>
  Cochez <strong>Secret</strong> pour chiffrer une variable au repos. Les valeurs secr\u00E8tes ne sont
  plus jamais affich\u00E9es\u00A0; lors de la modification, laissez la valeur vide pour conserver
  l\u2019ancienne. Elles ne sont d\u00E9chiffr\u00E9es qu\u2019au d\u00E9marrage d\u2019une ex\u00E9cution.
</p>`,
        tip: '\u00C9vitez de stocker des identifiants hautement sensibles comme variables d\u2019environnement. Envisagez d\u2019utiliser un gestionnaire de secrets pour les d\u00E9ploiements en production.'
      },
      {
        id: 'docker-build',
        title: 'Build Docker & Obsolescence de l\u2019image',
        content: `
<h4>Terminal de build Docker</h4>
<p>
  Lors de la construction d\u2019une image Docker pour un environnement, RoboScope diffuse
  la sortie du build en direct dans un <strong>composant terminal</strong>. Le terminal
  affiche un point pulsant pendant les builds actifs, d\u00E9file automatiquement et dispose
  d\u2019un bouton afficher/masquer pour le r\u00E9duire.
</p>
<h4>D\u00E9tection d\u2019obsolescence de l\u2019image</h4>
<p>
  Apr\u00E8s l\u2019installation ou la suppression de paquets, l\u2019image Docker peut \u00EAtre obsol\u00E8te.
  RoboScope suit quand les paquets ont \u00E9t\u00E9 modifi\u00E9s (<code>packages_changed_at</code>)
  et quand l\u2019image a \u00E9t\u00E9 construite (<code>docker_image_built_at</code>). Si des paquets
  ont chang\u00E9 depuis le dernier build, une <strong>banni\u00E8re d\u2019avertissement ambre</strong>
  appara\u00EEt dans les vues Ex\u00E9cution et Explorateur.
</p>
<p>
  Cliquez sur <strong>Reconstruire</strong> pour lancer un nouveau build Docker.
</p>
<h4>Initialisation de la biblioth\u00E8que Browser</h4>
<p>
  Lors de l\u2019utilisation de <code>robotframework-browser</code>, RoboScope v\u00E9rifie
  automatiquement si les <code>node_modules</code> de la biblioth\u00E8que Browser sont
  correctement initialis\u00E9s apr\u00E8s l\u2019installation. Si une initialisation est n\u00E9cessaire,
  un indicateur <strong>initialisation</strong> appara\u00EEt, et une v\u00E9rification pr\u00E9-ex\u00E9cution
  s\u2019assure que la biblioth\u00E8que est pr\u00EAte.
</p>
<h4>Dockerfile personnalisé &amp; votre propre image</h4>
<p>
  Ouvrez <strong>Dockerfile (voir / modifier)</strong> dans la section Docker pour modifier le
  Dockerfile généré, ou utilisez <strong>Importer un fichier…</strong> pour charger le vôtre (il n'est
  enregistré qu'avec <strong>Enregistrer le Dockerfile</strong>). Un Dockerfile enregistré remplace le
  Dockerfile généré pour tous les builds suivants et porte le badge <strong>Dockerfile personnalisé</strong> ;
  <strong>Rétablir le Dockerfile généré</strong> revient au Dockerfile basé sur les paquets. Avec un
  Dockerfile enregistré, un build ne nécessite plus de paquets dans l'environnement. Le fichier doit
  commencer par une instruction <code>FROM</code> (seules des lignes <code>ARG</code> peuvent la précéder)
  et est limité à 100 Ko.
</p>
<p>
  Sous <strong>Utiliser votre propre image</strong>, saisissez une référence d'image existante
  (p. ex. <code>registry.example.com/team/rf-image:1.0</code>). Elle est marquée <strong>Image personnalisée</strong>,
  n'est jamais signalée comme obsolète et est téléchargée au premier lancement si elle manque localement.
  Un nouveau build RoboScope (ou <strong>Revenir à l'image construite par RoboScope</strong>) repasse à une
  image gérée.
</p>
<p>
  <strong>Contrat pour les images et Dockerfiles personnalisés :</strong> le conteneur est lancé avec la
  commande <code>python -m robot --outputdir /output …</code>, le répertoire de travail
  <code>/workspace</code> (votre dépôt, monté en lecture seule) et <code>/output</code> (en écriture,
  pour les résultats). L'image doit donc fournir un <code>python</code> dans le <code>PATH</code> avec
  <code>robotframework</code> installé, ainsi que toutes les bibliothèques importées par vos tests.
  Ne définissez pas d'<code>ENTRYPOINT</code> qui absorbe la commande. Enregistrer un Dockerfile et choisir
  une image demandent la même autorisation qu'un build et sont indisponibles lorsque la gestion des
  paquets est désactivée.
</p>`
      },
      {
        id: 'clone-delete-env',
        title: 'Cloner et supprimer des environnements',
        content: `
<p>
  Pour gagner du temps lors de la cr\u00E9ation d\u2019environnements similaires\u00A0:
</p>
<h4>Cloner</h4>
<p>
  Cliquez sur le bouton <strong>Cloner</strong> d\u2019un environnement existant. Cela cr\u00E9e
  un nouvel environnement avec les m\u00EAmes paquets install\u00E9s et variables d\u2019environnement.
  Vous serez invit\u00E9 \u00E0 fournir un nouveau nom. Le clonage est utile lorsque vous avez
  besoin d\u2019une l\u00E9g\u00E8re variation d\u2019une configuration existante (par ex. tester avec
  une version diff\u00E9rente de Robot Framework).
</p>
<h4>Supprimer</h4>
<p>
  Cliquez sur le bouton <strong>Supprimer</strong> et confirmez le dialogue pour
  supprimer d\u00E9finitivement un environnement. Cela supprime le r\u00E9pertoire de
  l\u2019environnement virtuel et toute la configuration associ\u00E9e. Les ex\u00E9cutions
  configur\u00E9es pour utiliser un environnement supprim\u00E9 devront \u00EAtre mises \u00E0 jour
  pour utiliser un autre environnement.
</p>`
      }
    ]
  },

  // ─── 9. Param\u00E8tres ──────────────────────────────────────────────────
  {
    id: 'settings',
    title: 'Param\u00E8tres',
    icon: '\u{1F527}',
    subsections: [
      {
        id: 'settings-overview',
        title: 'Aper\u00E7u des param\u00E8tres',
        content: `
<p>
  La page <strong>Param\u00E8tres</strong> est accessible uniquement aux utilisateurs ayant le
  r\u00F4le <strong>Admin</strong>. Elle fournit des fonctionnalit\u00E9s de gestion des utilisateurs
  et des options de configuration \u00E0 l\u2019\u00E9chelle de l\u2019application.
</p>
<p>
  Les utilisateurs non-admin ne verront pas l\u2019entr\u00E9e Param\u00E8tres dans la barre lat\u00E9rale.
  Tenter d\u2019acc\u00E9der directement \u00E0 l\u2019URL des param\u00E8tres avec des permissions insuffisantes
  entra\u00EEne une redirection vers le Tableau de bord.
</p>
<h4>Affichage des paramètres</h4>
<p>
  Les onglets <strong>Général</strong> et <strong>IA &amp; Assistant</strong> regroupent les paramètres par thème :
  chaque interrupteur de fonction vient en premier, suivi de ce qui en dépend (qui peut l’utiliser, ses limites) ;
  les interrupteurs qui chargent du code dans les exécutions viennent en dernier. Chaque paramètre a un nom et une
  courte description ; sa clé technique (par exemple <code>features.assistant</code>) figure en petit dessous, car
  l’API et cette documentation l’utilisent. Un interrupteur de fonction indique aussi sa variable d’environnement
  (par exemple <code>ROBOSCOPE_FEATURE_ASSISTANT</code>) ; un interrupteur ainsi fixé ne peut pas être modifié ici.
  Les paramètres <em>Qui peut …</em> sont des sélecteurs de rôle.
</p>`
      },
      {
        id: 'user-management',
        title: 'Gestion des utilisateurs',
        content: `
<p>
  La section de gestion des utilisateurs affiche un tableau de tous les utilisateurs
  enregistr\u00E9s avec les colonnes suivantes\u00A0:
</p>
<ul>
  <li><strong>E-mail</strong> &mdash; L\u2019adresse e-mail de connexion de l\u2019utilisateur.</li>
  <li><strong>Nom</strong> &mdash; Le nom d\u2019affichage montr\u00E9 dans l\u2019en-t\u00EAte et l\u2019historique des ex\u00E9cutions.</li>
  <li><strong>R\u00F4le</strong> &mdash; L\u2019attribution de r\u00F4le actuelle (Viewer, Runner, Editor, Admin).</li>
  <li><strong>Statut</strong> &mdash; Badge actif ou inactif.</li>
  <li><strong>Cr\u00E9\u00E9</strong> &mdash; Date de cr\u00E9ation du compte.</li>
  <li><strong>Actions</strong> &mdash; Boutons de modification et de suppression.</li>
</ul>
<h4>Cr\u00E9er un utilisateur</h4>
<p>
  Cliquez sur <strong>Ajouter un utilisateur</strong> et remplissez le formulaire\u00A0:
</p>
<ol>
  <li>Saisissez l\u2019<strong>E-mail</strong> (doit \u00EAtre unique).</li>
  <li>Saisissez un <strong>Nom d\u2019affichage</strong>.</li>
  <li>D\u00E9finissez le <strong>Mot de passe</strong> initial (minimum 6 caract\u00E8res).</li>
  <li>Attribuez un <strong>R\u00F4le</strong>.</li>
  <li>Cliquez sur <strong>Cr\u00E9er</strong>.</li>
</ol>
<p>
  Le nouvel utilisateur peut imm\u00E9diatement se connecter avec les identifiants fournis.
</p>`
      },
      {
        id: 'role-assignment',
        title: 'Attribution des r\u00F4les',
        content: `
<p>
  Pour changer le r\u00F4le d\u2019un utilisateur, cliquez sur le bouton <strong>Modifier</strong>
  sur sa ligne. Dans le dialogue de modification, s\u00E9lectionnez le nouveau r\u00F4le dans
  la liste d\u00E9roulante et enregistrez.
</p>
<p>
  Les changements de r\u00F4le prennent effet lors de la prochaine requ\u00EAte API de l\u2019utilisateur.
  Si l\u2019utilisateur est actuellement connect\u00E9, son jeton JWT contient encore l\u2019ancien r\u00F4le
  jusqu\u2019\u00E0 son renouvellement. Pour un effet imm\u00E9diat, l\u2019utilisateur doit se d\u00E9connecter
  puis se reconnecter.
</p>
<h4>Directives d\u2019attribution des r\u00F4les</h4>
<table>
  <thead>
    <tr><th>R\u00F4le</th><th>Id\u00E9al pour</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Viewer</strong></td><td>Parties prenantes, managers et membres d\u2019\u00E9quipe n\u2019ayant besoin que de consulter les r\u00E9sultats.</td></tr>
    <tr><td><strong>Runner</strong></td><td>Ing\u00E9nieurs QA devant lancer des ex\u00E9cutions sans modifier le code de test.</td></tr>
    <tr><td><strong>Editor</strong></td><td>D\u00E9veloppeurs de tests qui \u00E9crivent et maintiennent les tests Robot Framework.</td></tr>
    <tr><td><strong>Admin</strong></td><td>Administrateurs syst\u00E8me responsables de la gestion des utilisateurs et de la configuration.</td></tr>
  </tbody>
</table>`,
        tip: 'Suivez le principe du moindre privil\u00E8ge\u00A0: attribuez le r\u00F4le minimum n\u00E9cessaire pour les responsabilit\u00E9s de chaque utilisateur.'
      },
      {
        id: 'activate-deactivate',
        title: 'Activer et d\u00E9sactiver des utilisateurs',
        content: `
<p>
  Au lieu de supprimer un utilisateur, vous pouvez <strong>d\u00E9sactiver</strong> son compte\u00A0:
</p>
<ul>
  <li>Cliquez sur le bouton <strong>Modifier</strong> sur la ligne de l\u2019utilisateur.</li>
  <li>Basculez le commutateur <strong>Actif</strong> sur d\u00E9sactiv\u00E9.</li>
  <li>Enregistrez les modifications.</li>
</ul>
<p>
  Les utilisateurs d\u00E9sactiv\u00E9s ne peuvent pas se connecter et leurs jetons JWT existants
  sont rejet\u00E9s. Cependant, leur historique d\u2019ex\u00E9cution et les donn\u00E9es associ\u00E9es sont
  conserv\u00E9s. Pour r\u00E9tablir l\u2019acc\u00E8s, basculez simplement le commutateur Actif \u00E0 nouveau.
</p>
<p>
  La <strong>suppression</strong> d\u2019un utilisateur retire d\u00E9finitivement son compte. Utilisez
  le bouton <strong>Supprimer</strong> et confirmez le dialogue. Cette action est irr\u00E9versible.
</p>`,
        tip: 'Pr\u00E9f\u00E9rez la d\u00E9sactivation \u00E0 la suppression pour les utilisateurs susceptibles de revenir. Cela pr\u00E9serve leurs donn\u00E9es d\u2019activit\u00E9 historique.'
      },
      {
        id: 'password-reset',
        title: 'R\u00E9initialisation du mot de passe',
        content: `
<p>
  Les administrateurs peuvent r\u00E9initialiser le mot de passe de n\u2019importe quel utilisateur
  directement depuis l\u2019onglet Utilisateurs\u00A0:
</p>
<ol>
  <li>Acc\u00E9dez \u00E0 <strong>Param\u00E8tres &gt; Utilisateurs</strong>.</li>
  <li>Cliquez sur le bouton <strong>R\u00E9initialiser le mot de passe</strong> sur la ligne de l\u2019utilisateur.</li>
  <li>Saisissez le nouveau mot de passe (minimum 6 caract\u00E8res) dans le dialogue.</li>
  <li>Cliquez sur <strong>D\u00E9finir le mot de passe</strong>.</li>
</ol>
<p>
  Le changement de mot de passe prend effet imm\u00E9diatement. Les sessions existantes de
  l\u2019utilisateur restent valides, mais il aura besoin du nouveau mot de passe pour
  sa prochaine connexion.
</p>`,
        tip: 'Communiquez le nouveau mot de passe \u00E0 l\u2019utilisateur par un canal s\u00E9curis\u00E9. Envisagez de lui demander de le changer \u00E0 la premi\u00E8re connexion.'
      },
      {
        id: 'api-tokens',
        title: 'Jetons API',
        content: `
<p>
  L\u2019onglet <strong>Jetons API</strong> dans les Param\u00E8tres permet aux administrateurs de cr\u00E9er
  des jetons pour les pipelines CI/CD et les comptes de service. Les jetons fournissent un
  acc\u00E8s programmatique \u00E0 l\u2019API RoboScope sans n\u00E9cessiter de connexion interactive.
</p>
<h4>Cr\u00E9er un jeton</h4>
<ol>
  <li>Acc\u00E9dez \u00E0 <strong>Param\u00E8tres &gt; Jetons API</strong>.</li>
  <li>Cliquez sur <strong>Cr\u00E9er un jeton</strong>.</li>
  <li>Saisissez un <strong>nom</strong> (par ex. \u00AB\u00A0Pipeline Jenkins\u00A0\u00BB).</li>
  <li>S\u00E9lectionnez un <strong>r\u00F4le</strong> &mdash; soit <em>Runner</em> (peut d\u00E9clencher des ex\u00E9cutions) soit <em>Editor</em> (peut \u00E9galement modifier des fichiers et des param\u00E8tres).</li>
  <li>Optionnellement, d\u00E9finissez une <strong>date d\u2019expiration</strong>. Les jetons sans expiration restent valides jusqu\u2019\u00E0 r\u00E9vocation.</li>
  <li>Cliquez sur <strong>Cr\u00E9er</strong>. Le jeton est affich\u00E9 une seule fois &mdash; copiez-le imm\u00E9diatement.</li>
</ol>
<h4>Utiliser un jeton</h4>
<p>
  Incluez le jeton dans l\u2019en-t\u00EAte <code>Authorization</code> de vos requ\u00EAtes HTTP\u00A0:
</p>
<p><code>Authorization: Bearer rbs_...</code></p>
<p>
  Tous les jetons utilisent le pr\u00E9fixe <code>rbs_</code> pour une identification facile. La valeur
  du jeton est stock\u00E9e sous forme de hachage SHA-256 dans la base de donn\u00E9es &mdash; elle ne peut
  pas \u00EAtre r\u00E9cup\u00E9r\u00E9e apr\u00E8s la cr\u00E9ation.
</p>
<h4>R\u00E9voquer un jeton</h4>
<p>
  Cliquez sur le bouton <strong>R\u00E9voquer</strong> \u00E0 c\u00F4t\u00E9 d\u2019un jeton pour l\u2019invalider
  imm\u00E9diatement. Les jetons r\u00E9voqu\u00E9s ne peuvent pas \u00EAtre restaur\u00E9s.
</p>`,
        tip: 'Utilisez des jetons \u00E0 dur\u00E9e de vie courte avec des dates d\u2019expiration pour les pipelines CI/CD afin de r\u00E9duire les risques de s\u00E9curit\u00E9. Cr\u00E9ez des jetons s\u00E9par\u00E9s pour chaque pipeline ou service.'
      },
      {
        id: 'outbound-webhooks',
        title: 'Webhooks sortants',
        content: `
<p>
  L\u2019onglet <strong>Webhooks</strong> dans les Param\u00E8tres permet de configurer des notifications
  HTTP sortantes envoy\u00E9es lors d\u2019\u00E9v\u00E9nements d\u2019ex\u00E9cution de tests. Ceci est utile pour
  int\u00E9grer RoboScope avec des outils de chat (Slack, Teams), des syst\u00E8mes de surveillance
  ou des tableaux de bord personnalis\u00E9s.
</p>
<h4>Cr\u00E9er un webhook</h4>
<ol>
  <li>Acc\u00E9dez \u00E0 <strong>Param\u00E8tres &gt; Webhooks</strong>.</li>
  <li>Cliquez sur <strong>Ajouter un webhook</strong>.</li>
  <li>Saisissez l\u2019<strong>URL cible</strong> (HTTPS recommand\u00E9 pour la production).</li>
  <li>Saisissez un <strong>secret</strong> optionnel pour la signature HMAC-SHA256 des charges utiles.</li>
  <li>S\u00E9lectionnez les <strong>\u00E9v\u00E9nements</strong> auxquels vous souhaitez vous abonner\u00A0:
    <code>run.started</code>, <code>run.passed</code>, <code>run.failed</code>,
    <code>run.error</code>, <code>run.cancelled</code>, <code>run.timeout</code>, <code>repair.finished</code>.
  </li>
  <li>Cliquez sur <strong>Enregistrer</strong>.</li>
</ol>
<h4>Signatures de charge utile</h4>
<p>
  Si un secret est configur\u00E9, chaque livraison inclut un en-t\u00EAte
  <code>X-RoboScope-Signature</code> contenant une signature HMAC-SHA256 du corps de la requ\u00EAte.
  V\u00E9rifiez cette signature c\u00F4t\u00E9 r\u00E9cepteur pour vous assurer que la charge utile provient
  de RoboScope et n\u2019a pas \u00E9t\u00E9 alt\u00E9r\u00E9e.
</p>
<h4>Journal de livraison &amp; tentatives</h4>
<p>
  RoboScope conserve un journal de livraison pour chaque webhook montrant les codes de statut,
  les horodatages et les corps de r\u00E9ponse. Les livraisons \u00E9chou\u00E9es sont r\u00E9essay\u00E9es jusqu\u2019\u00E0
  3 fois avec un backoff exponentiel. Utilisez le bouton <strong>Ping de test</strong> pour
  v\u00E9rifier la connectivit\u00E9 avant de compter sur le webhook.
</p>`,
        tip: 'Utilisez le bouton Ping de test apr\u00E8s avoir cr\u00E9\u00E9 un webhook pour v\u00E9rifier que votre point de terminaison re\u00E7oit correctement les charges utiles.'
      },
      {
        id: 'git-webhook-trigger',
        title: 'D\u00E9clencheur webhook Git',
        content: `
<p>
  RoboScope peut d\u00E9clencher automatiquement des ex\u00E9cutions de tests lorsque du code est
  pouss\u00E9 vers un d\u00E9p\u00F4t Git. L\u2019onglet <strong>Webhooks</strong> dans les Param\u00E8tres affiche
  une <strong>URL de webhook entrant</strong> que vous pouvez configurer dans les param\u00E8tres
  de votre d\u00E9p\u00F4t GitHub ou GitLab.
</p>
<h4>Configuration</h4>
<ol>
  <li>Copiez l\u2019URL du webhook entrant depuis <strong>Param\u00E8tres &gt; Webhooks</strong>.</li>
  <li>Dans votre plateforme d\u2019h\u00E9bergement Git (GitHub ou GitLab), acc\u00E9dez aux param\u00E8tres de webhook de votre d\u00E9p\u00F4t.</li>
  <li>Ajoutez l\u2019URL RoboScope comme nouveau webhook.</li>
  <li>S\u00E9lectionnez les <strong>\u00E9v\u00E9nements Push</strong> comme d\u00E9clencheur.</li>
  <li>Enregistrez la configuration du webhook.</li>
</ol>
<h4>Fonctionnement</h4>
<p>
  Lorsqu\u2019un \u00E9v\u00E9nement push est re\u00E7u, RoboScope fait correspondre la <code>git_url</code>
  entrante avec les projets configur\u00E9s (avec ou sans suffixe <code>.git</code>). Le nom de
  branche est extrait de la r\u00E9f\u00E9rence <code>refs/heads/...</code> et un
  <code>ExecutionRun</code> est automatiquement cr\u00E9\u00E9 pour le projet correspondant sur
  la branche pouss\u00E9e.
</p>`,
        tip: 'Assurez-vous que votre instance RoboScope est accessible depuis votre plateforme d\u2019h\u00E9bergement Git. Pour GitHub, l\u2019URL du webhook doit \u00EAtre publiquement accessible.'
      },
      {
        id: 'audit-log',
        title: 'Journal d\u2019audit',
        content: `
<p>
  L\u2019onglet <strong>Journal d\u2019audit</strong> dans les Param\u00E8tres fournit un enregistrement
  complet de toutes les op\u00E9rations d\u2019\u00E9criture (POST, PUT, PATCH, DELETE) effectu\u00E9es dans
  RoboScope. Ceci est essentiel pour la conformit\u00E9, la surveillance de la s\u00E9curit\u00E9 et le d\u00E9bogage.
</p>
<h4>Ce qui est journalis\u00E9</h4>
<p>
  Chaque entr\u00E9e du journal d\u2019audit capture\u00A0:
</p>
<ul>
  <li><strong>Horodatage</strong> &mdash; Quand l\u2019action s\u2019est produite.</li>
  <li><strong>Utilisateur</strong> &mdash; Qui a effectu\u00E9 l\u2019action (nom d\u2019utilisateur).</li>
  <li><strong>Action</strong> &mdash; La m\u00E9thode HTTP et le point de terminaison (par ex. POST /runs).</li>
  <li><strong>Ressource</strong> &mdash; Le type et l\u2019ID de la ressource affect\u00E9e.</li>
  <li><strong>Adresse IP</strong> &mdash; L\u2019adresse IP du client.</li>
  <li><strong>D\u00E9tails</strong> &mdash; Contexte suppl\u00E9mentaire stock\u00E9 en JSON (par ex. champs modifi\u00E9s).</li>
</ul>
<h4>Filtrage &amp; export</h4>
<p>
  Utilisez les contr\u00F4les de filtre pour affiner les entr\u00E9es par type d\u2019action, type de
  ressource ou utilisateur. Le tableau pagin\u00E9 permet de naviguer dans de grands volumes de
  journaux. Cliquez sur <strong>Exporter CSV</strong> pour t\u00E9l\u00E9charger les entr\u00E9es filtr\u00E9es
  pour une analyse externe ou un archivage.
</p>
<h4>Application de la r\u00E9tention</h4>
<p>
  Un planificateur en arri\u00E8re-plan s\u2019ex\u00E9cute toutes les 24 heures pour appliquer les politiques
  de r\u00E9tention. Les rapports et ex\u00E9cutions plus anciens que le param\u00E8tre
  <code>report_retention_days</code> configur\u00E9 sont automatiquement supprim\u00E9s. Les administrateurs
  peuvent \u00E9galement d\u00E9clencher manuellement l\u2019application de la r\u00E9tention via
  <strong>Param\u00E8tres &gt; Journal d\u2019audit &gt; Ex\u00E9cuter la r\u00E9tention</strong>.
</p>`,
        tip: 'Exportez r\u00E9guli\u00E8rement les journaux d\u2019audit \u00E0 des fins de conformit\u00E9. L\u2019export CSV inclut tous les champs et respecte les filtres actifs.'
      },
      {
        id: 'secrets-encryption',
        title: 'Chiffrement des secrets',
        content: `
<p>
  Les variables d\u2019environnement peuvent \u00EAtre marqu\u00E9es comme <strong>secret</strong> pour
  prot\u00E9ger les valeurs sensibles telles que les cl\u00E9s API, les mots de passe et les jetons.
  Les variables secr\u00E8tes sont chiffr\u00E9es au repos \u00E0 l\u2019aide du chiffrement sym\u00E9trique Fernet,
  d\u00E9riv\u00E9 du <code>SECRET_KEY</code> de l\u2019application.
</p>
<h4>Marquer une variable comme secr\u00E8te</h4>
<ol>
  <li>Acc\u00E9dez \u00E0 <strong>Environnements</strong> et s\u00E9lectionnez un environnement.</li>
  <li>Dans la section <strong>Variables</strong>, ajoutez ou modifiez une variable.</li>
  <li>Activez le commutateur <strong>Secret</strong> pour activer le chiffrement.</li>
  <li>Enregistrez la variable. La valeur est chiffr\u00E9e imm\u00E9diatement.</li>
</ol>
<h4>Fonctionnement</h4>
<ul>
  <li>Les valeurs secr\u00E8tes sont stock\u00E9es sous forme de texte chiffr\u00E9 dans la base de donn\u00E9es.</li>
  <li>L\u2019interface affiche les valeurs secr\u00E8tes sous la forme <code>********</code> &mdash; elles ne peuvent pas \u00EAtre relues.</li>
  <li>Les valeurs ne sont d\u00E9chiffr\u00E9es qu\u2019au moment de l\u2019ex\u00E9cution des tests, lorsqu\u2019elles sont inject\u00E9es dans l\u2019environnement du lanceur de tests.</li>
  <li>Les secrets en texte clair existants (cr\u00E9\u00E9s avant l\u2019activation du chiffrement) continuent de fonctionner gr\u00E2ce \u00E0 une r\u00E9trocompatibilit\u00E9 progressive.</li>
</ul>`,
        tip: 'Utilisez toujours un SECRET_KEY fort et unique en production. Si le SECRET_KEY change, les secrets pr\u00E9c\u00E9demment chiffr\u00E9s deviendront illisibles.'
      },
      {
        id: 'insecure-tls',
        title: 'Réseaux d&rsquo;entreprise &amp; certificats auto-signés',
        content: `
<p>
  Derrière un proxy d&rsquo;entreprise qui intercepte HTTPS avec sa propre autorité de certification,
  les installations de paquets, <code>rfbrowser init</code>, les synchronisations Git et les requêtes PyPI
  échouent avec <em>certificate verify failed</em> / <em>self-signed certificate in certificate chain</em>.
</p>
<h4>Recommandé : faire confiance à la CA d&rsquo;entreprise</h4>
<p>
  Indiquez votre bundle CA avant de démarrer RoboScope : <code>SSL_CERT_FILE</code> (uv, Python),
  <code>NODE_EXTRA_CA_CERTS</code> (Node.js / téléchargement Playwright) et <code>GIT_SSL_CAINFO</code> (Git).
</p>
<h4>Issue de secours : ignorer la chaîne de confiance</h4>
<p>
  Définissez <code>INSECURE_TLS=true</code> dans <code>.env</code> et redémarrez. RoboScope désactive
  alors la vérification des certificats pour toutes ses connexions : uv (création de venv, installation
  de paquets), npm et le téléchargement du navigateur Playwright lors de <code>rfbrowser init</code>,
  Git clone/pull/push, recherche de paquets PyPI, fournisseurs IA, webhooks, fournisseurs d&rsquo;identité SSO,
  builds d&rsquo;images Docker et le navigateur de l&rsquo;enregistreur. Un avertissement est journalisé au démarrage.
</p>`,
        tip: 'INSECURE_TLS désactive toute vérification de certificat — un homme du milieu peut lire et modifier tout le trafic. À utiliser uniquement dans un réseau de confiance, à vos risques et périls.'
      },
      {
        id: 'identity-providers',
        title: 'Fournisseurs d’identité (SSO)',
        content: `
<p>
  RoboScope prend en charge l’<strong>authentification unique (SSO)</strong> via OpenID Connect (OIDC).
  Une fois un fournisseur d’identité configuré et activé, un bouton
  <strong>Se connecter avec &hellip;</strong> apparaît sur la page de connexion et
  vos utilisateurs n’ont plus besoin d’un mot de passe RoboScope distinct.
</p>
<p>
  Types de fournisseurs pris en charge :
</p>
<ul>
  <li><strong>Azure AD / Microsoft Entra ID</strong></li>
  <li><strong>Google Workspace</strong></li>
  <li><strong>GitHub</strong></li>
  <li><strong>OIDC générique</strong> &mdash; tout émetteur OIDC conforme aux standards
      (Okta, Keycloak, Auth0, Authentik, &hellip;)</li>
</ul>

<h4>1. Préparer l’application chez votre IdP</h4>
<p>
  Dans la console d’administration de votre IdP, enregistrez une nouvelle application
  web et notez le <strong>Client ID</strong> et le <strong>Client Secret</strong>.
  Définissez l’<strong>URI de redirection</strong> sur :
</p>
<p><code>https://&lt;votre-hote-roboscope&gt;/auth/sso/callback</code></p>
<p>
  RoboScope affiche l’URL exacte sur le formulaire de configuration (avec un bouton
  de copie). L’application doit être autorisée à demander au minimum les scopes
  <code>openid profile email</code>. Si vous souhaitez l’affectation d’équipe basée
  sur les groupes, activez aussi un claim <strong>groups</strong>
  (Azure AD : <em>Configuration des jetons</em> &rarr; ajouter le claim <em>groups</em> ;
  Keycloak : ajouter un mappeur <em>group membership</em>).
</p>

<h4>2. Créer le fournisseur dans RoboScope</h4>
<ol>
  <li>Ouvrez <strong>Admin &gt; Fournisseurs d’identité</strong> dans la barre latérale.</li>
  <li>Cliquez sur <strong>Ajouter un fournisseur</strong>.</li>
  <li>Remplissez le formulaire :
    <ul>
      <li><strong>Nom</strong> &mdash; libellé affiché sur le bouton de connexion (par ex. « SSO Société »).</li>
      <li><strong>Type de fournisseur</strong> &mdash; l’un des quatre types ci-dessus.</li>
      <li><strong>URL de l’émetteur</strong> &mdash; l’URL de base de l’émetteur OIDC / découverte.
          Exemples :
        <ul>
          <li>Azure AD : <code>https://login.microsoftonline.com/&lt;tenant-id&gt;/v2.0</code></li>
          <li>Google : <code>https://accounts.google.com</code></li>
          <li>GitHub : <code>https://token.actions.githubusercontent.com</code> ou votre proxy OIDC</li>
          <li>Générique : l’URL où <code>/.well-known/openid-configuration</code> est servie</li>
        </ul>
      </li>
      <li><strong>Client ID</strong> &mdash; depuis l’application IdP.</li>
      <li><strong>Client Secret</strong> &mdash; depuis l’application IdP. Stocké chiffré au repos (Fernet).</li>
      <li><strong>Scopes</strong> &mdash; par défaut <code>openid profile email</code> ; ajoutez d’autres (par ex. <code>groups</code>, <code>offline_access</code>) sous forme de chips.</li>
      <li><strong>Nom du claim de groupe</strong> &mdash; le claim JWT qui contient les groupes de l’utilisateur (défaut <code>groups</code>).</li>
    </ul>
  </li>
</ol>

<h4>3. Lancer la sonde Dry-Run</h4>
<p>
  Avant de pouvoir enregistrer le fournisseur, cliquez sur <strong>Lancer le Dry-Run</strong>.
  La sonde récupère le document de découverte OIDC, valide le point de terminaison JWKS,
  les scopes configurés et le nom du claim de groupe. Le résultat est affiché en ligne :
</p>
<ul>
  <li><strong>Réussi</strong> &mdash; le bouton <strong>Enregistrer</strong> est déverrouillé.</li>
  <li><strong>Échec</strong> &mdash; développez la ligne pour voir quelle vérification a échoué
      (causes les plus courantes : URL d’émetteur incorrecte, trafic réseau sortant bloqué,
      scope non autorisé chez l’IdP).</li>
</ul>
<p>
  Modifier un champ après un dry-run réussi marque la sonde comme
  <em>obsolète</em> &mdash; vous devez la relancer avant d’enregistrer.
</p>

<h4>4. Document de transmission</h4>
<p>
  Après le premier enregistrement, vous pouvez télécharger un document de
  <strong>transmission PDF ou Markdown</strong> depuis la page d’édition du fournisseur.
  L’artefact liste tout ce dont l’administrateur de l’IdP a besoin (URI de redirection,
  scopes requis, claim de groupe) et est généré dans la même langue que l’interface
  &mdash; utile lorsque RoboScope et l’IdP sont gérés par des équipes différentes.
</p>

<h4>5. Première connexion utilisateur</h4>
<p>
  Une fois le fournisseur activé, la page de connexion affiche un bouton
  <strong>Se connecter avec <em>&lt;Nom&gt;</em></strong>. Lors de la première connexion SSO,
  un compte utilisateur RoboScope est automatiquement créé et lié au sujet IdP.
  Si un compte local avec mot de passe existe déjà pour la même adresse e-mail,
  l’utilisateur est invité à confirmer la liaison (écran de consentement).
</p>

<h4>Mappage groupes vers équipes</h4>
<p>
  Sous <strong>Admin &gt; Équipes</strong>, vous pouvez mapper les noms de groupes IdP
  aux équipes RoboScope. À chaque connexion SSO, l’appartenance à l’équipe de
  l’utilisateur est resynchronisée à partir du claim de groupe configuré. Utilisez
  <strong>Créer en lot des équipes à partir de groupes IdP</strong> sur la page Équipes
  pour amorcer les mappages à partir des groupes déjà observés lors des connexions récentes.
</p>

<h4>Cache de découverte</h4>
<p>
  Les documents de découverte OIDC sont mis en cache pendant 24&nbsp;h pour garder
  les connexions rapides et résilientes aux courtes pannes IdP. La liste des fournisseurs
  affiche un <strong>badge de cache obsolète</strong> lorsque le cache a plus de 24&nbsp;h.
  Déclenchez un rafraîchissement manuel depuis la page de la liste des fournisseurs.
</p>

<h4>Contournement d’urgence</h4>
<p>
  Si votre IdP est inaccessible, un administrateur peut toujours se connecter avec
  le compte local <code>admin@roboscope.local</code> (ou tout autre compte local avec
  mot de passe) via le lien <strong>Utiliser le mot de passe à la place</strong> sur la
  page de connexion. Ce lien peut être masqué sous
  <strong>Paramètres &gt; Sécurité &gt; Masquer le formulaire de mot de passe</strong>
  une fois le SSO entièrement déployé.
</p>`,
        tip: 'Lancez toujours la sonde Dry-Run avant d’enregistrer et avant le déploiement aux utilisateurs. Elle détecte 90&nbsp;% des erreurs de configuration (mauvais émetteur, scope manquant, JWKS inaccessible) sans affecter les utilisateurs finaux.'
      },
      {
        id: 'feature-governance',
        title: 'Gouvernance des fonctionnalités (verrouillage de la gestion des paquets)',
        content: `<p>Sur une installation partagée ou distante où les environnements Python sont administrés de manière centralisée, vous pouvez désactiver la <strong>gestion des paquets</strong> afin que les utilisateurs finaux ne puissent pas installer, désinstaller ou mettre à niveau des paquets, construire des images Docker, ni exécuter <code>rfbrowser init</code> sur l’environnement géré.</p>
<h4>Comment la désactiver</h4>
<ul>
  <li><strong>Depuis l’interface</strong> — sous <strong>Paramètres &gt; Général &gt; Gestion des paquets</strong>, désactivez <em>Autoriser la gestion des paquets</em> (<code>features.packageManagement</code>).</li>
  <li><strong>Depuis le déploiement</strong> (verrouillage strict) — définissez la variable d’environnement <code>ROBOSCOPE_FEATURE_PACKAGE_MANAGEMENT=false</code> sur le serveur. Elle l’emporte sur la bascule intégrée à l’application et l’affiche comme 🔒 verrouillée (non modifiable). La modification d’une variable d’environnement prend effet au prochain redémarrage.</li>
</ul>
<p>L’ordre de résolution est <strong>variable d’environnement &rarr; paramètre de la base de données &rarr; valeur par défaut (activé)</strong>.</p>
<h4>Ce qui change lorsque c’est désactivé</h4>
<ul>
  <li>La page Environnements masque les contrôles d’installation / désinstallation / mise à niveau / construction et affiche un avis en lecture seule&nbsp;; la liste des paquets installés reste visible.</li>
  <li>Les points de terminaison API correspondants sont refusés côté serveur (HTTP 403) — le verrouillage ne peut pas être contourné via l’API, et le blocage est consigné dans le journal d’audit.</li>
</ul>
<h4>Rôle minimum</h4>
<p>Lorsque la gestion des paquets reste <em>activée</em>, vous pouvez tout de même relever le rôle minimum requis pour chaque opération sous les paramètres <code>features.packageManagement.role.*</code> (par défaut <strong>Éditeur</strong>).</p>`,
        tip: 'Utilisez le verrouillage par variable d’environnement (et pas seulement la bascule intégrée à l’application) sur les installations où les utilisateurs finaux ne doivent jamais toucher aux environnements — il ne peut pas être modifié depuis l’application.'
      }
    ]
  },

  // ─── 10. IA & Assistant ──────────────────────────────────────────
  {
    id: 'ai-generation',
    title: 'IA & Assistant',
    icon: '\u{1F916}',
    subsections: [
      {
        id: 'ai-overview',
        title: 'Aper\u00E7u',
        content: `
<p>
  RoboScope int\u00E8gre des <strong>mod\u00E8les de langage (LLMs)</strong> pour des
  fonctionnalit\u00E9s aliment\u00E9es par l'IA :
</p>
<ul>
  <li><strong>L\u2019Assistant</strong> &mdash; Travailler avec l\u2019application, construire et r\u00E9parer des tests, dans une conversation ; voir le chapitre <em>Assistant</em>.</li>
  <li><strong>Analyse d'\u00E9checs IA</strong> &mdash; Analyse automatique des \u00E9checs de tests
      avec identification des causes et suggestions de corrections.</li>
</ul>
<p>
  Toutes les fonctionnalit\u00E9s IA n\u00E9cessitent au moins un <strong>fournisseur LLM</strong>
  configur\u00E9 dans <strong>Param\u00E8tres &gt; IA &amp; Assistant</strong>.
</p>`
      },
      {
        id: 'ai-providers',
        title: 'Configuration des fournisseurs LLM',
        content: `
<p>
  Naviguez vers <strong>Param\u00E8tres &gt; IA &amp; Assistant</strong> (r\u00F4le Admin requis)
  et cliquez sur <strong>Ajouter un fournisseur</strong>. Quatre types sont support\u00E9s :
</p>
<table>
  <thead>
    <tr><th>Fournisseur</th><th>Cl\u00E9 API</th><th>URL de base</th><th>Notes</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>OpenAI</strong></td><td>Requise</td><td>Auto</td><td>GPT-4.1, GPT-4o, o3, o4-mini</td></tr>
    <tr><td><strong>Anthropic</strong></td><td>Requise</td><td>Auto</td><td>Claude Sonnet/Opus 4.6, Haiku 4.5</td></tr>
    <tr><td><strong>OpenRouter</strong></td><td>Requise</td><td>Auto</td><td>100+ mod\u00E8les de divers fournisseurs</td></tr>
    <tr><td><strong>Ollama (Local)</strong></td><td>Non requise</td><td>Auto (localhost:11434)</td><td>Gratuit, priv\u00E9, s'ex\u00E9cute sur votre machine</td></tr>
  </tbody>
</table>`
      },
      {
        id: 'ai-ollama-setup',
        title: 'Configuration d\'Ollama (LLM local)',
        content: `
<p>
  <strong>Ollama</strong> permet d'ex\u00E9cuter des LLMs localement et gratuitement &mdash;
  aucune donn\u00E9e ne quitte votre ordinateur.
</p>
<ol>
  <li><strong>Installer Ollama</strong> &mdash; T\u00E9l\u00E9chargez depuis <code>ollama.com</code>.</li>
  <li><strong>T\u00E9l\u00E9charger un mod\u00E8le</strong> &mdash; Dans le terminal :<br />
      <code>ollama pull mistral</code><br />
      Autres mod\u00E8les populaires : <code>llama3.3</code>, <code>deepseek-r1</code>,
      <code>dolphin-mistral</code>, <code>codellama</code>.</li>
  <li><strong>V\u00E9rifier le fonctionnement</strong> &mdash; <code>ollama list</code> affiche
      les mod\u00E8les install\u00E9s.</li>
  <li><strong>Configurer dans RoboScope</strong> &mdash; Param\u00E8tres &gt; IA &amp; Assistant,
      Ajouter un fournisseur :
      <ul>
        <li><strong>Type :</strong> Ollama (Local)</li>
        <li><strong>Mod\u00E8le :</strong> Nom exact du mod\u00E8le (ex. <code>mistral:latest</code>)</li>
        <li><strong>Cl\u00E9 API :</strong> Laisser vide</li>
        <li><strong>URL de base :</strong> Laisser vide pour <code>http://localhost:11434</code></li>
      </ul>
  </li>
</ol>
<h4>D\u00E9pannage</h4>
<ul>
  <li><strong>\u00AB model not found \u00BB</strong> &mdash; Le nom du mod\u00E8le doit correspondre exactement
      \u00E0 <code>ollama list</code>.</li>
  <li><strong>Connexion refus\u00E9e</strong> &mdash; V\u00E9rifiez qu'Ollama est en cours d'ex\u00E9cution.</li>
  <li><strong>G\u00E9n\u00E9ration lente</strong> &mdash; Les mod\u00E8les locaux sont plus lents que les API cloud
      (30&ndash;120 secondes).</li>
</ul>`,
        tip: 'Pour de meilleurs r\u00E9sultats, utilisez des mod\u00E8les d\'au moins 7B param\u00E8tres (ex. mistral, llama3.1).'
      },
      {
        id: 'ai-tests-in-chat',
        title: 'Le dialogue G\u00E9n\u00E9rer a disparu',
        content: `
<p>
  La g\u00E9n\u00E9ration en un seul prompt a \u00E9t\u00E9 <strong>supprim\u00E9e</strong> : les dialogues <strong>G\u00E9n\u00E9rer</strong> et
  <strong>Extraire la spec</strong> de l\u2019Explorateur et les endpoints associ\u00E9s
  n\u2019existent plus. Les tests se construisent dans une conversation avec l\u2019<strong>Assistant</strong>, qui regarde la vraie
  application, montre chaque modification sous forme de diff et n\u2019\u00E9crit rien dans le projet sans votre approbation (voir
  <em>Construire et r\u00E9parer des tests dans le chat</em>).
</p>
<p>
  Ce qui reste : l\u2019analyse IA des \u00E9checs et ses suggestions de correctifs, la gestion des fournisseurs, la connaissance des
  keywords, l\u2019\u00E9diteur de spec <code>.roboscope</code> et le pont Xray. Les anciens travaux de g\u00E9n\u00E9ration restent lisibles.
</p>`
      }
    ]
  },

  // ─── 11. Avanc\u00E9 ─────────────────────────────────────────────────────
  {
    id: 'advanced',
    title: 'Avanc\u00E9',
    icon: '\u{1F4A1}',
    subsections: [
      {
        id: 'websocket-updates',
        title: 'Mises \u00E0 jour en temps r\u00E9el via WebSocket',
        content: `
<p>
  RoboScope utilise des connexions <strong>WebSocket</strong> pour fournir des mises \u00E0 jour
  en temps r\u00E9el sans rechargement de page. Le frontend \u00E9tablit une connexion WebSocket
  lors de la connexion via le composable <code>useWebSocket</code>.
</p>
<h4>Ce qui est mis \u00E0 jour en direct</h4>
<ul>
  <li><strong>Changements de statut d\u2019ex\u00E9cution</strong> &mdash; Lorsqu\u2019une ex\u00E9cution change
      d\u2019\u00E9tat (pending &rarr; running &rarr; passed/failed), le badge de statut se met \u00E0 jour
      instantan\u00E9ment sur la page Ex\u00E9cution, le Tableau de bord et toute vue de d\u00E9tails ouverte.</li>
  <li><strong>Diffusion de la sortie</strong> &mdash; La sortie standard et les erreurs des tests
      en cours sont diffus\u00E9es en quasi temps r\u00E9el vers la vue D\u00E9tails de l\u2019ex\u00E9cution.</li>
  <li><strong>Progression de la synchronisation</strong> &mdash; Les op\u00E9rations de synchronisation
      de d\u00E9p\u00F4t mettent \u00E0 jour leur statut via WebSocket une fois termin\u00E9es.</li>
</ul>
<p>
  Si la connexion WebSocket est perdue (par ex. suite \u00E0 une interruption r\u00E9seau), le client
  tente automatiquement de se reconnecter. Une br\u00E8ve notification appara\u00EEt dans la zone
  d\u2019en-t\u00EAte lorsque la connexion est interrompue.
</p>`,
        tip: 'Si les mises \u00E0 jour en direct semblent bloqu\u00E9es, v\u00E9rifiez la console du navigateur pour les erreurs WebSocket. Un rafra\u00EEchissement de page r\u00E9tablit la connexion.'
      },
      {
        id: 'keyboard-shortcuts',
        title: 'Raccourcis clavier',
        content: `
<p>
  RoboScope prend en charge plusieurs raccourcis clavier pour une navigation et une \u00E9dition plus rapides\u00A0:
</p>
<table>
  <thead>
    <tr><th>Raccourci</th><th>Action</th><th>Contexte</th></tr>
  </thead>
  <tbody>
    <tr><td><code>Ctrl+S</code> / <code>Cmd+S</code></td><td>Enregistrer le fichier</td><td>\u00C9diteur Explorer</td></tr>
    <tr><td><code>Ctrl+F</code> / <code>Cmd+F</code></td><td>Rechercher dans le fichier</td><td>\u00C9diteur Explorer</td></tr>
    <tr><td><code>Ctrl+H</code> / <code>Cmd+H</code></td><td>Rechercher et remplacer</td><td>\u00C9diteur Explorer</td></tr>
    <tr><td><code>Ctrl+G</code> / <code>Cmd+G</code></td><td>Aller \u00E0 la ligne</td><td>\u00C9diteur Explorer</td></tr>
    <tr><td><code>Ctrl+Z</code> / <code>Cmd+Z</code></td><td>Annuler</td><td>\u00C9diteur Explorer</td></tr>
    <tr><td><code>Ctrl+Shift+Z</code> / <code>Cmd+Shift+Z</code></td><td>R\u00E9tablir</td><td>\u00C9diteur Explorer</td></tr>
    <tr><td><code>\u00C9chap</code></td><td>Fermer la fen\u00EAtre modale</td><td>Global</td></tr>
  </tbody>
</table>
<p>
  Tous les raccourcis clavier suivent les conventions de la plateforme\u00A0: <code>Ctrl</code>
  sous Windows/Linux, <code>Cmd</code> sous macOS.
</p>`
      },
      {
        id: 'workflow-tips',
        title: 'Conseils pour des flux de travail efficaces',
        content: `
<p>
  Tirez le meilleur parti de RoboScope avec ces conseils pratiques\u00A0:
</p>
<h4>Organisez vos d\u00E9p\u00F4ts avec soin</h4>
<ul>
  <li>Utilisez un d\u00E9p\u00F4t par projet ou domaine de test (par ex. <code>web-tests</code>, <code>api-tests</code>).</li>
  <li>Activez la synchronisation automatique sur les d\u00E9p\u00F4ts Git utilis\u00E9s dans les flux CI/CD.</li>
  <li>Utilisez des noms de d\u00E9p\u00F4t descriptifs pour que les membres de l\u2019\u00E9quipe puissent rapidement identifier le bon.</li>
</ul>
<h4>Exploitez les environnements</h4>
<ul>
  <li>Cr\u00E9ez des environnements s\u00E9par\u00E9s pour diff\u00E9rents contextes de test (par ex. Selenium vs. Browser Library).</li>
  <li>Clonez les environnements lorsque vous n\u2019avez qu\u2019un ou deux paquets \u00E0 changer.</li>
  <li>Utilisez les variables d\u2019environnement pour externaliser la configuration comme les URLs et les identifiants.</li>
</ul>
<h4>Surveillez les tendances de qualit\u00E9</h4>
<ul>
  <li>Consultez la page Statistiques chaque semaine pour rep\u00E9rer les r\u00E9gressions du taux de r\u00E9ussite rapidement.</li>
  <li>Traitez les tests instables rapidement &mdash; ils sapent la confiance dans la suite de tests.</li>
  <li>Utilisez le filtre de d\u00E9p\u00F4t pour isoler les probl\u00E8mes \u00E0 des suites de tests sp\u00E9cifiques.</li>
</ul>
<h4>Collaboration en \u00E9quipe</h4>
<ul>
  <li>Attribuez les r\u00F4les appropri\u00E9s aux membres de l\u2019\u00E9quipe en suivant le principe du moindre privil\u00E8ge.</li>
  <li>Utilisez le Tableau de bord comme tableau d\u2019\u00E9tat partag\u00E9 de l\u2019\u00E9quipe pour suivre la progression des tests.</li>
  <li>T\u00E9l\u00E9chargez les rapports en archives ZIP lorsque vous devez partager des r\u00E9sultats en dehors de RoboScope.</li>
</ul>`
      },
      {
        id: 'troubleshooting',
        title: 'D\u00E9pannage des probl\u00E8mes courants',
        content: `
<p>
  Si vous rencontrez des probl\u00E8mes, consultez les probl\u00E8mes courants et leurs solutions\u00A0:
</p>
<h4>L\u2019ex\u00E9cution reste en statut \u00AB\u00A0Pending\u00A0\u00BB</h4>
<p>
  L\u2019ex\u00E9cuteur de t\u00E2ches traite une ex\u00E9cution \u00E0 la fois. Si une autre ex\u00E9cution est en
  cours, votre ex\u00E9cution attend dans la file d\u2019attente. V\u00E9rifiez la page Ex\u00E9cution
  pour toute ex\u00E9cution longue ou bloqu\u00E9e et annulez-la si n\u00E9cessaire.
</p>
<h4>Le clonage ou la synchronisation Git \u00E9choue</h4>
<ul>
  <li>V\u00E9rifiez que l\u2019URL du d\u00E9p\u00F4t est correcte et accessible depuis le serveur.</li>
  <li>Pour les d\u00E9p\u00F4ts priv\u00E9s, assurez-vous que les identifiants ou cl\u00E9s SSH sont configur\u00E9s.</li>
  <li>V\u00E9rifiez que la branche sp\u00E9cifi\u00E9e existe sur le serveur distant.</li>
  <li>Consultez les journaux du serveur pour les messages d\u2019erreur d\u00E9taill\u00E9s.</li>
</ul>
<h4>L\u2019ex\u00E9cution \u00E9choue avec le statut \u00AB\u00A0Error\u00A0\u00BB</h4>
<p>
  Un statut <code>error</code> (diff\u00E9rent de <code>failed</code>) signifie que l\u2019ex\u00E9cution
  n\u2019a pas pu \u00EAtre d\u00E9marr\u00E9e ou a plant\u00E9 de mani\u00E8re inattendue. Causes courantes\u00A0:
</p>
<ul>
  <li>Robot Framework n\u2019est pas install\u00E9 dans l\u2019environnement s\u00E9lectionn\u00E9.</li>
  <li>Des biblioth\u00E8ques Python requises sont manquantes.</li>
  <li>Le chemin cible n\u2019existe pas dans le d\u00E9p\u00F4t.</li>
  <li>Probl\u00E8mes de permissions sur le r\u00E9pertoire de travail ou de rapports.</li>
</ul>
<h4>Probl\u00E8mes de connexion WebSocket</h4>
<p>
  Si les mises \u00E0 jour en direct ne fonctionnent pas\u00A0:
</p>
<ul>
  <li>Assurez-vous que votre navigateur prend en charge les WebSockets (tous les navigateurs modernes le font).</li>
  <li>V\u00E9rifiez si un proxy inverse ou un pare-feu bloque les connexions WebSocket.</li>
  <li>Cherchez les erreurs de connexion dans la console d\u00E9veloppeur du navigateur (<code>F12</code>).</li>
  <li>Rafra\u00EEchissez la page pour r\u00E9tablir la connexion.</li>
</ul>
<h4>Rapports non g\u00E9n\u00E9r\u00E9s</h4>
<p>
  Si une ex\u00E9cution se termine mais qu\u2019aucun rapport n\u2019appara\u00EEt\u00A0:
</p>
<ul>
  <li>L\u2019ex\u00E9cution a peut-\u00EAtre \u00E9chou\u00E9 avant que Robot Framework ne produise <code>output.xml</code>.</li>
  <li>V\u00E9rifiez la sortie stderr de l\u2019ex\u00E9cution pour les erreurs Python ou Robot Framework.</li>
  <li>V\u00E9rifiez que le r\u00E9pertoire <code>REPORTS_DIR</code> est accessible en \u00E9criture par l\u2019application.</li>
</ul>`,
        tip: 'Pour les probl\u00E8mes persistants, v\u00E9rifiez les journaux du backend avec \u00AB\u00A0make docker-logs\u00A0\u00BB ou consultez la sortie console uvicorn en mode d\u00E9veloppement.'
      },
      {
        id: 'i18n',
        title: 'Support linguistique',
        content: `
<p>
  RoboScope prend en charge plusieurs langues d\u2019interface\u00A0:
</p>
<table>
  <thead>
    <tr><th>Code</th><th>Langue</th></tr>
  </thead>
  <tbody>
    <tr><td><code>en</code></td><td>English</td></tr>
    <tr><td><code>de</code></td><td>Deutsch (Allemand)</td></tr>
    <tr><td><code>fr</code></td><td>Fran\u00E7ais</td></tr>
    <tr><td><code>es</code></td><td>Espa\u00F1ol (Espagnol)</td></tr>
    <tr><td><code>zh</code></td><td>&#20013;&#25991; (chinois simplifi\u00E9)</td></tr>
  </tbody>
</table>
<p>
  Pour changer de langue, utilisez le <strong>s\u00E9lecteur de langue</strong> dans l\u2019en-t\u00EAte
  de l\u2019application. La langue s\u00E9lectionn\u00E9e est enregistr\u00E9e dans le stockage local de
  votre navigateur et persiste entre les sessions. Tous les libell\u00E9s, boutons et messages
  de l\u2019interface s\u2019adaptent \u00E0 la langue s\u00E9lectionn\u00E9e. Cette documentation est r\u00E9dig\u00E9e en
  anglais, allemand, fran\u00E7ais et espagnol ; lorsque l\u2019interface est r\u00E9gl\u00E9e sur le chinois,
  la documentation se rabat sur l\u2019anglais.
</p>`
      },
      {
        id: 'api-access',
        title: 'Acc\u00e8s \u00e0 l\u2019API',
        content: `
<p>RoboScope expose une API REST compl\u00e8te sous <code>/api/v1/</code>. Tout ce que fait l\u2019interface est disponible de mani\u00e8re programmatique.</p>
<h4>Authentification</h4>
<p>L\u2019API utilise des jetons bearer JWT. Demandez un jeton aupr\u00e8s du point de terminaison de connexion\u00a0:</p>
<p><code>POST /api/v1/auth/login</code> avec <code>{"email": "...", "password": "..."}</code></p>
<p>Envoyez le jeton retourn\u00e9 dans un en-t\u00eate <code>Authorization: Bearer &lt;token&gt;</code> \u00e0 chaque requ\u00eate.</p>
<h4>Points de terminaison principaux</h4>
<table>
  <thead><tr><th>Point de terminaison</th><th>Description</th></tr></thead>
  <tbody>
    <tr><td><code>GET /api/v1/repos</code></td><td>Lister tous les d\u00e9p\u00f4ts</td></tr>
    <tr><td><code>POST /api/v1/runs</code></td><td>D\u00e9marrer une nouvelle ex\u00e9cution</td></tr>
    <tr><td><code>GET /api/v1/reports</code></td><td>Lister les rapports</td></tr>
    <tr><td><code>GET /api/v1/stats/kpis</code></td><td>R\u00e9cup\u00e9rer les donn\u00e9es KPI</td></tr>
  </tbody>
</table>
<p>La documentation compl\u00e8te de l\u2019API, avec tous les points de terminaison, param\u00e8tres et formats de r\u00e9ponse, est disponible dans l\u2019interface interactive <strong>Swagger UI</strong> \u00e0 l\u2019adresse <code>/api/v1/docs</code>.</p>`,
        tip: 'L\u2019interface Swagger UI \u00e0 /api/v1/docs est la r\u00e9f\u00e9rence en direct\u00a0: chaque point de terminaison, param\u00e8tre et sch\u00e9ma, g\u00e9n\u00e9r\u00e9 \u00e0 partir du serveur en cours d\u2019ex\u00e9cution.'
      },
      {
        id: 'harness-cli',
        title: 'CLI du harness pour votre propre agent de code',
        content: `
<p>
  Si vous travaillez avec votre propre agent de code (Claude Code, GitHub Copilot, Cursor, Codex), le harness lui donne ce
  que l\u2019Assistant utilise dans RoboScope, sous forme d\u2019outil en ligne de commande <code>roboscope</code> du paquet
  <code>robotframework-roboscope</code> :
</p>
<pre><code>pip install robotframework-roboscope</code></pre>
<p>
  Le paquet est publi\u00e9 sur PyPI \u00e0 partir de la prochaine version de la CLI ; tant qu\u2019il n\u2019y est pas disponible, installez le
  wheel du dossier <code>wheels/</code> de la distribution RoboScope. Installez-le dans l\u2019environnement Python du projet de
  test (Python 3.11+, Robot Framework 7.1+), puis lancez <code>roboscope skill</code> \u00e0 la racine du projet : il \u00e9crit les
  instructions de l\u2019agent sous forme de skill Claude Code et de section de <code>AGENTS.md</code>.
</p>
<ul>
  <li><code>roboscope targets</code>, <code>facts</code> &mdash; la carte des cibles et les faits de votre installation.</li>
  <li><code>roboscope session start</code>, <code>step</code>, <code>observe</code> &mdash; des keywords isol\u00e9s contre la cible
      et un digest de page avec des localisateurs v\u00e9rifi\u00e9s.</li>
  <li><code>roboscope keywords</code>, <code>run</code>, <code>failures</code> &mdash; recherche de keywords, ex\u00e9cution et
      ex\u00e9cution \u00e0 blanc avec un digest des \u00e9checs.</li>
</ul>
<p>
  Chaque \u00e9tape et chaque ex\u00e9cution restent dans la carte des cibles, les secrets restent des noms (<code>%{NAME}</code>) et
  s\u2019affichent comme <code>***</code>. La CLI n\u2019appelle aucun mod\u00e8le et n\u2019envoie aucune t\u00e9l\u00e9m\u00e9trie. En <strong>mode
  serveur</strong>, elle utilise les environnements d\u2019\u00e9quipe et les ex\u00e9cutions de ce serveur RoboScope.
</p>`
      }
    ]
  },

  // ─── 12. Mentions l\u00E9gales ──────────────────────────────────────────
  {
    id: 'legal',
    title: 'Mentions l\u00E9gales',
    icon: 'info',
    subsections: [
      {
        id: 'footer',
        title: 'Pied de page',
        content: `
<p>
  Un pied de page est affich\u00E9 en bas de chaque page, contenant\u00A0:
</p>
<ul>
  <li>L\u2019<strong>avis de copyright</strong> de viadee Unternehmensberatung AG.</li>
  <li>Un lien vers le site <strong>viadee.de</strong>.</li>
  <li>Un lien vers la page de <strong>Mentions l\u00E9gales</strong>.</li>
</ul>`
      },
      {
        id: 'imprint',
        title: 'Mentions l\u00E9gales',
        content: `
<p>
  La page de <strong>Mentions l\u00E9gales</strong> fournit l\u2019avis l\u00E9gal requis par la loi
  allemande (Impressum). Elle contient les coordonn\u00E9es de la soci\u00E9t\u00E9
  <em>viadee Unternehmensberatung AG</em>, incluant l\u2019adresse, les informations de contact,
  le conseil d\u2019administration, l\u2019inscription au registre du commerce et le num\u00E9ro
  d\u2019identification TVA.
</p>
<p>
  Acc\u00E9dez \u00E0 la page Mentions l\u00E9gales via le lien dans le pied de page ou en naviguant
  vers <code>/imprint</code>.
</p>`
      }
    ]
  }
]

export default fr
