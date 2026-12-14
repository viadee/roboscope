import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'
import { useAuthStore } from '@/stores/auth.store'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { layout: 'auth', requiresAuth: false },
    },
    {
      path: '/',
      redirect: '/dashboard',
    },
    {
      path: '/dashboard',
      name: 'dashboard',
      component: () => import('@/views/DashboardView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/repos',
      name: 'repos',
      component: () => import('@/views/ReposView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/explorer/:repoId?',
      name: 'explorer',
      component: () => import('@/views/ExplorerView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/runs',
      name: 'runs',
      component: () => import('@/views/ExecutionView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/environments',
      name: 'environments',
      component: () => import('@/views/EnvironmentsView.vue'),
      meta: { requiresAuth: true, minRole: 'editor' },
    },
    {
      path: '/reports/:id',
      name: 'report-detail',
      component: () => import('@/views/ReportDetailView.vue'),
      meta: { requiresAuth: true },
    },
    {
      // Pop-out for the keyword tree only — opened from the run
      // detail panel via "↗ In neuem Tab öffnen". Renders without
      // sidebar/header so the user gets a clean full-width deep view.
      path: '/reports/:id/detailed',
      name: 'report-detailed',
      component: () => import('@/views/ReportDetailedView.vue'),
      meta: { requiresAuth: true, layout: 'minimal' },
    },
    {
      path: '/test-history',
      name: 'test-history',
      component: () => import('@/views/TestHistoryView.vue'),
      meta: { requiresAuth: true },
    },
    {
      // The sidebar's Assistant entry: the chat is on the start page.
      path: '/assistant',
      redirect: '/dashboard',
    },
    {
      path: '/assistant/:id(\\d+)',
      name: 'assistant-conversation',
      component: () => import('@/views/AssistantConversationView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/stats',
      name: 'stats',
      component: () => import('@/views/StatsView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/settings',
      name: 'settings',
      component: () => import('@/views/SettingsView.vue'),
      meta: { requiresAuth: true, minRole: 'admin' },
    },
    {
      path: '/admin/identity-providers',
      name: 'idp-providers',
      component: () => import('@/views/IdpProviderListView.vue'),
      meta: { requiresAuth: true, minRole: 'admin' },
    },
    {
      path: '/admin/identity-providers/new',
      name: 'idp-provider-new',
      component: () => import('@/views/IdpProviderEditView.vue'),
      meta: { requiresAuth: true, minRole: 'admin' },
    },
    {
      path: '/admin/identity-providers/:id',
      name: 'idp-provider-edit',
      component: () => import('@/views/IdpProviderEditView.vue'),
      meta: { requiresAuth: true, minRole: 'admin' },
    },
    {
      path: '/docs',
      name: 'docs',
      component: () => import('@/views/DocsView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/imprint',
      name: 'imprint',
      component: () => import('@/views/ImprintView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/welcome',
      name: 'welcome',
      component: () => import('@/views/FirstLoginView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/admin/emergency-bypass',
      name: 'emergency-bypass',
      component: () => import('@/views/EmergencyBypassView.vue'),
      meta: { requiresAuth: true, minRole: 'admin' },
    },
    {
      path: '/admin/teams',
      name: 'teams',
      component: () => import('@/views/TeamListView.vue'),
      meta: { requiresAuth: true, minRole: 'admin' },
    },
    {
      path: '/admin/teams/:id',
      name: 'team-detail',
      component: () => import('@/views/TeamDetailView.vue'),
      meta: { requiresAuth: true, minRole: 'admin' },
    },
    {
      path: '/sso-link-consent',
      name: 'sso-link-consent',
      component: () => import('@/views/SsoLinkConsentView.vue'),
      meta: { layout: 'auth', requiresAuth: false },
    },
    {
      path: '/recordings/new',
      name: 'recording-launcher',
      component: () => import('@/views/RecordingLauncherView.vue'),
      meta: { requiresAuth: true, minRole: 'editor' },
    },
    {
      path: '/recordings/live/:sessionId',
      name: 'recording-live',
      component: () => import('@/views/RecordingLiveView.vue'),
      meta: { requiresAuth: true, minRole: 'editor' },
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      redirect: '/dashboard',
    },
  ],
})

const ROLE_HIERARCHY: Record<string, number> = {
  viewer: 0,
  runner: 1,
  editor: 2,
  admin: 3,
}

/**
 * Story 2-4 — auth guard. Exported so `tests/router/guards.spec.ts` runs the
 * real thing. Every redirect to /login carries `return_to` (the SSO flow and
 * the backend's `auth/return_to.py` use the same key).
 */
export async function authGuard(to: RouteLocationNormalized, from: RouteLocationNormalized) {
  const auth = useAuthStore()

  // Prevent redirect loops: if we just came from dashboard→login or login→dashboard, stop
  if (to.path === from.path) return

  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { path: '/login', query: { return_to: to.fullPath } }
  }

  // Validate token by fetching current user (only once per session)
  if (to.meta.requiresAuth && auth.isAuthenticated && !auth.user) {
    try {
      await auth.fetchCurrentUser()
    } catch {
      // Token is stale/invalid — already logged out by fetchCurrentUser
      // Redirect to login without creating a loop
      if (to.path !== '/login') {
        return { path: '/login', query: { return_to: to.fullPath } }
      }
      return
    }
    // After fetchCurrentUser, token may have been invalidated
    if (!auth.isAuthenticated) {
      return { path: '/login', query: { return_to: to.fullPath } }
    }
  }

  if (to.meta.minRole && auth.user) {
    const userLevel = ROLE_HIERARCHY[auth.user.role] ?? -1
    const requiredLevel = ROLE_HIERARCHY[to.meta.minRole as string] ?? 999
    if (userLevel < requiredLevel) {
      return { path: '/dashboard' }
    }
  }

  // Story 4-2: redirect first-time users to /welcome until they dismiss it.
  if (
    auth.user &&
    auth.user.first_login_complete === false &&
    to.name !== 'welcome' &&
    to.path !== '/login'
  ) {
    return { path: '/welcome' }
  }

  if (to.path === '/login' && auth.isAuthenticated) {
    return { path: '/dashboard' }
  }
}

router.beforeEach(authGuard)

export default router
