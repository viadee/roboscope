<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth.store'
import { useUiStore } from '@/stores/ui.store'
import { useExecutionStore } from '@/stores/execution.store'
import { useAssistant } from '@/composables/useAssistant'
import roboscopeLogo from '@/assets/roboscope_white.png'

interface NavItem {
  path: string
  labelKey: string
  icon: string
  badge?: number | undefined
  /** Renders a small "preview" pill next to the label so users
   *  know the feature is still in active development and may
   *  change without notice. */
  preview?: boolean
}

const route = useRoute()
const auth = useAuthStore()
const ui = useUiStore()
const execution = useExecutionStore()
const { t } = useI18n()

const activeCount = computed(() => execution.activeRuns.length)
// The assistant's chat lives on the start page; once it is ready it gets its
// own entry so it is reachable from anywhere (token-guarded in init).
const { available: assistantAvailable, init: initAssistant } = useAssistant()
onMounted(initAssistant)

const topNavItems = computed<NavItem[]>(() => {
  const items: NavItem[] = [
    { path: '/dashboard', labelKey: 'nav.dashboard', icon: '⌂' },
    ...(assistantAvailable.value ? [{ path: '/assistant', labelKey: 'nav.assistant', icon: '💬' }] : []),
    { path: '/repos', labelKey: 'nav.repos', icon: '📁' },
    { path: '/explorer', labelKey: 'nav.explorer', icon: '🔍' },
    { path: '/runs', labelKey: 'nav.execution', icon: '▶', badge: activeCount.value || undefined },
    { path: '/stats', labelKey: 'nav.stats', icon: '📈' },
    { path: '/docs', labelKey: 'nav.docs', icon: '📖' },
  ]
  if (auth.hasMinRole('editor')) {
    items.push({ path: '/recordings/new', labelKey: 'nav.recorder', icon: '⏺' })
    items.push({ path: '/environments', labelKey: 'nav.environments', icon: '⚙' })
  }
  return items
})

// Admin-only entries live under a collapsible "More" section so the
// main menu stays short. Auto-expands when the current route is
// inside the group.
const moreNavItems = computed<NavItem[]>(() => {
  if (!auth.hasMinRole('admin')) return []
  return [
    { path: '/admin/identity-providers', labelKey: 'nav.identityProviders', icon: '🔐', preview: true },
    { path: '/admin/teams', labelKey: 'nav.teams', icon: '👥', preview: true },
    { path: '/admin/emergency-bypass', labelKey: 'nav.emergencyBypass', icon: '⚠' },
    { path: '/settings', labelKey: 'nav.settings', icon: '🔧' },
  ]
})

const moreOpen = ref(
  moreNavItems.value.some((it) => route.path.startsWith(it.path)),
)
function toggleMore() {
  moreOpen.value = !moreOpen.value
}
watch(
  () => route.path,
  (path, from) => {
    // Leaving the settings: the assistant may have just been set up.
    if (from?.startsWith('/settings')) initAssistant()
    if (moreNavItems.value.some((it) => path.startsWith(it.path))) {
      moreOpen.value = true
    }
    ui.closeSidebarOnMobile()
  },
)

function isActive(path: string): boolean {
  return route.path.startsWith(path)
}
</script>

<template>
  <!-- Mobile overlay backdrop -->
  <Transition name="fade">
    <div
      v-if="ui.isMobile && ui.sidebarOpen"
      class="sidebar-backdrop"
      @click="ui.toggleSidebar"
    ></div>
  </Transition>

  <aside class="sidebar" :class="{ collapsed: !ui.sidebarOpen, mobile: ui.isMobile }">
    <div class="sidebar-header">
      <router-link to="/dashboard" class="logo">
        <img :src="roboscopeLogo" alt="RoboScope" class="logo-img" v-if="ui.sidebarOpen" />
        <span class="logo-collapsed" v-else>R</span>
      </router-link>
    </div>

    <nav class="sidebar-nav">
      <router-link
        v-for="item in topNavItems"
        :key="item.path"
        :to="item.path"
        class="nav-item"
        :class="{ active: isActive(item.path) }"
      >
        <span class="nav-icon">{{ item.icon }}</span>
        <span class="nav-label" v-if="ui.sidebarOpen">{{ t(item.labelKey) }}</span>
        <span v-if="item.badge && ui.sidebarOpen" class="nav-badge">{{ item.badge }}</span>
      </router-link>

      <template v-if="moreNavItems.length">
        <button
          type="button"
          class="nav-item nav-more-toggle"
          :class="{ active: moreOpen }"
          :aria-expanded="moreOpen"
          @click="toggleMore"
        >
          <span class="nav-icon">⋯</span>
          <span class="nav-label" v-if="ui.sidebarOpen">{{ t('nav.more') }}</span>
          <span v-if="ui.sidebarOpen" class="nav-chevron" :class="{ open: moreOpen }">›</span>
        </button>
        <div v-if="moreOpen" class="nav-more-group">
          <router-link
            v-for="item in moreNavItems"
            :key="item.path"
            :to="item.path"
            class="nav-item nav-item-nested"
            :class="{ active: isActive(item.path) }"
          >
            <span class="nav-icon">{{ item.icon }}</span>
            <span class="nav-label" v-if="ui.sidebarOpen">{{ t(item.labelKey) }}</span>
            <span
              v-if="item.preview && ui.sidebarOpen"
              class="nav-preview-badge"
              :title="t('nav.previewHint')"
            >{{ t('nav.previewBadge') }}</span>
          </router-link>
        </div>
      </template>
    </nav>

    <div class="sidebar-footer" v-if="ui.sidebarOpen">
      <div class="user-info">
        <div class="user-avatar">{{ auth.user?.username?.charAt(0)?.toUpperCase() }}</div>
        <div class="user-details">
          <span class="user-name">{{ auth.user?.username }}</span>
          <span class="user-role">{{ auth.user?.role }}</span>
        </div>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.sidebar-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  z-index: 99;
}

.sidebar {
  position: fixed;
  top: 0;
  left: 0;
  height: 100vh;
  width: var(--sidebar-width);
  background: linear-gradient(180deg, #162044 0%, var(--color-bg-sidebar) 100%);
  color: var(--color-text-sidebar);
  display: flex;
  flex-direction: column;
  transition: width 0.2s ease, transform 0.2s ease;
  z-index: 100;
  overflow: hidden;
}

.sidebar.collapsed {
  width: 60px;
}

.sidebar.mobile {
  width: var(--sidebar-width);
  transform: translateX(0);
}

.sidebar.mobile.collapsed {
  width: var(--sidebar-width);
  transform: translateX(calc(-1 * var(--sidebar-width)));
}

.sidebar-header {
  padding: 20px 16px 16px;
  border-bottom: 1px solid rgba(180, 189, 217, 0.12);
}

.logo {
  text-decoration: none;
  color: white;
  display: flex;
  align-items: center;
  gap: 10px;
}

.logo-img {
  height: 90px;
  width: auto;
}

.logo-collapsed {
  font-size: 24px;
  font-weight: 800;
  color: #ffffff;
}

.sidebar-nav {
  flex: 1;
  padding: 16px 10px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow-y: auto;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border-radius: 8px;
  color: var(--color-text-sidebar);
  text-decoration: none;
  font-size: 14px;
  font-weight: 450;
  transition: all 0.15s ease;
}

.nav-item:hover {
  background: rgba(60, 181, 161, 0.1);
  color: #ffffff;
}

.nav-item.active {
  background: rgba(60, 181, 161, 0.18);
  color: var(--color-primary-light);
  font-weight: 500;
}

.nav-item.active .nav-icon {
  color: var(--color-primary);
}

.nav-icon {
  font-size: 16px;
  width: 24px;
  text-align: center;
  flex-shrink: 0;
}

.nav-label {
  flex: 1;
}

.nav-badge {
  background: var(--color-primary);
  color: white;
  font-size: 11px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 10px;
  min-width: 20px;
  text-align: center;
}

/* "preview" pill on nav items whose feature is still in active
   development. Distinct from .nav-badge (run-count style) — uses
   the accent color and italic small caps so users instantly
   recognise it as a status hint, not a counter. */
.nav-preview-badge {
  margin-left: auto;
  background: color-mix(in srgb, var(--color-accent, #D4883E) 22%, transparent);
  color: var(--color-accent, #D4883E);
  font-size: 9px;
  font-weight: 700;
  font-style: italic;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  padding: 1px 6px;
  border-radius: 8px;
  white-space: nowrap;
}

.nav-more-toggle {
  background: transparent;
  border: none;
  width: 100%;
  cursor: pointer;
  font: inherit;
  text-align: left;
}

.nav-chevron {
  font-size: 16px;
  margin-left: auto;
  transition: transform 0.15s ease;
  color: var(--color-text-light);
}

.nav-chevron.open {
  transform: rotate(90deg);
}

.nav-more-group {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding-left: 6px;
  border-left: 1px solid rgba(180, 189, 217, 0.18);
  margin-left: 14px;
}

.nav-item-nested {
  padding-left: 10px;
  font-size: 13px;
}

.sidebar-footer {
  padding: 14px 16px;
  border-top: 1px solid rgba(180, 189, 217, 0.12);
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;
}

.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: linear-gradient(135deg, var(--color-primary), var(--color-primary-dark));
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
}

.user-details {
  display: flex;
  flex-direction: column;
}

.user-name {
  font-size: 13px;
  font-weight: 500;
  color: #ffffff;
}

.user-role {
  font-size: 11px;
  color: var(--color-text-light);
  text-transform: capitalize;
}

/* Fade transition for backdrop */
.fade-enter-active, .fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from, .fade-leave-to {
  opacity: 0;
}
</style>
