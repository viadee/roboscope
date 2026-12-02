<script setup lang="ts">
/**
 * A repository's hosting settings (#118), for publishing the assistant's changes:
 * the kind of a self-hosted host and the access token. The token is write-only:
 * the server stores it encrypted and only ever says whether one is set.
 */
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import { useReposStore } from '@/stores/repos.store'
import { useToast } from '@/composables/useToast'
import type { Repository } from '@/types/domain.types'

const props = defineProps<{ repo: Repository | null }>()
const emit = defineEmits<{ close: [] }>()
const { t } = useI18n()
const repos = useReposStore()
const toast = useToast()

const open = ref(false)
const kind = ref<'' | 'github' | 'gitlab'>('')
const token = ref('')
const saving = ref(false)
/** Unattended repair (#119): who repairs act as, null while it is off. */
const repairUser = ref<string | null>(null)

watch(
  () => props.repo,
  (repo) => {
    open.value = !!repo
    kind.value = repo?.hosting_kind ?? ''
    token.value = ''
    repairUser.value = repo?.repair_username ?? null
  },
  { immediate: true },
)
watch(open, (o) => {
  if (!o) emit('close')
})

/** `hosting_token`: a new one when typed, '' to remove it, absent to keep it. */
async function save(remove = false) {
  if (!props.repo) return
  saving.value = true
  try {
    await repos.updateRepo(props.repo.id, {
      hosting_kind: kind.value || null,
      ...(remove ? { hosting_token: '' } : token.value ? { hosting_token: token.value } : {}),
    })
    token.value = ''
    toast.success(t('repos.hosting.saved'))
    open.value = false
  } catch {
    toast.error(t('repos.hosting.error'))
  } finally {
    saving.value = false
  }
}

/** Switching on records the current user as the one repairs act as; any editor switches off. */
async function setRepair(on: boolean) {
  if (!props.repo) return
  saving.value = true
  try {
    repairUser.value = (await repos.updateRepo(props.repo.id, { repair: on })).repair_username ?? null
    toast.success(t('repos.hosting.saved'))
  } catch {
    toast.error(t('repos.hosting.error'))
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseModal v-model="open" :title="t('repos.hosting.title', { name: repo?.name ?? '' })">
    <p class="text-sm text-muted">{{ t('repos.hosting.help') }}</p>
    <form class="hosting-form" @submit.prevent="save()">
      <label for="hosting-kind">{{ t('repos.hosting.kind') }}</label>
      <select id="hosting-kind" v-model="kind" class="form-input">
        <option value="">{{ t('repos.hosting.kindAuto') }}</option>
        <option value="github">GitHub</option>
        <option value="gitlab">GitLab</option>
      </select>
      <label for="hosting-token">{{ t('repos.hosting.token') }}</label>
      <input
        id="hosting-token"
        v-model="token"
        class="form-input"
        type="password"
        autocomplete="new-password"
        :placeholder="t('repos.hosting.tokenPlaceholder')"
      />
      <p class="text-sm" data-testid="hosting-token-state">
        {{ repo?.hosting_token_set ? t('repos.hosting.tokenSet') : t('repos.hosting.tokenNotSet') }}
      </p>
      <div class="hosting-buttons">
        <BaseButton type="submit" variant="primary" size="sm" :disabled="saving">
          {{ t('repos.hosting.save') }}
        </BaseButton>
        <BaseButton
          v-if="repo?.hosting_token_set"
          type="button"
          variant="danger"
          size="sm"
          :disabled="saving"
          @click="save(true)"
        >
          {{ t('repos.hosting.clear') }}
        </BaseButton>
      </div>
    </form>
    <section class="repair" data-testid="repo-repair">
      <h3>{{ t('repos.repair.title') }}</h3>
      <p class="text-sm text-muted">{{ t('repos.repair.help') }}</p>
      <p class="text-sm" data-testid="repo-repair-state">
        {{ repairUser ? t('repos.repair.on', { name: repairUser }) : t('repos.repair.off') }}
      </p>
      <BaseButton
        type="button"
        size="sm"
        :variant="repairUser ? 'danger' : 'primary'"
        :disabled="saving"
        data-testid="repo-repair-toggle"
        @click="setRepair(!repairUser)"
      >
        {{ repairUser ? t('repos.repair.switchOff') : t('repos.repair.switchOn') }}
      </BaseButton>
    </section>
  </BaseModal>
</template>

<style scoped>
.hosting-form {
  display: grid;
  gap: 6px;
  margin-top: 12px;
}
.repair {
  margin-top: 16px;
  display: grid;
  gap: 6px;
  justify-items: start;
}
.hosting-buttons {
  display: flex;
  gap: 8px;
}
</style>
