<script setup lang="ts">
/**
 * The harness's failure digest of a run: the same bounded fields
 * `roboscope failures` prints, one entry per cause. Text only: every value
 * comes from test output and is shown as text, never as HTML.
 */
import { useI18n } from 'vue-i18n'
import type { FailureDigest } from '@/api/execution.api'

defineProps<{ digest: FailureDigest }>()
const { t } = useI18n()
</script>

<template>
  <div class="digest" data-testid="failure-digest">
    <p class="digest__head">
      {{ t('failureDigest.head', { failed: digest.failed, tests: digest.tests }) }}
    </p>
    <p v-for="(e, i) in digest.errors" :key="`e${i}`" class="digest__error">{{ e }}</p>
    <p v-if="digest.omitted.errors" class="text-muted">
      {{ t('failureDigest.omittedErrors', { n: digest.omitted.errors }) }}
    </p>
    <ol v-if="digest.causes.length" class="digest__causes">
      <li v-for="(c, i) in digest.causes" :key="i">
        <div class="digest__test">
          <span v-if="c.count > 1">{{ c.count }}× </span>{{ c.tests[0] }}
          <span v-if="c.source" class="text-muted">
            {{ c.source }}<template v-if="c.line">:{{ c.line }}</template>
          </span>
        </div>
        <div v-if="c.count > 1" class="text-muted">
          {{ t('failureDigest.also', { tests: c.tests.slice(1).join(', ') }) }}
          <template v-if="c.count > c.tests.length">+{{ c.count - c.tests.length }}</template>
        </div>
        <code v-if="c.chain.length" class="digest__chain">
          <template v-if="c.inherited">{{ c.inherited }}: </template>{{
            c.chain.map((k) => [k.name, ...k.args].join('  ')).join(' > ')
          }}
        </code>
        <div v-if="c.locator">{{ t('failureDigest.locator') }} <code>{{ c.locator }}</code></div>
        <div v-for="(line, j) in c.message" :key="j" class="digest__message">{{ line }}</div>
      </li>
    </ol>
    <p v-if="digest.omitted.causes" class="text-muted">
      {{ t('failureDigest.omitted', { causes: digest.omitted.causes, tests: digest.omitted.tests }) }}
    </p>
  </div>
</template>

<style scoped>
.digest {
  font-size: 13px;
}
.digest__head {
  font-weight: 600;
  margin: 0 0 6px;
}
.digest__error,
.digest__message {
  color: var(--color-danger);
  white-space: pre-wrap;
  margin: 0;
}
.digest__causes {
  margin: 0;
  padding-left: 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.digest__test {
  font-weight: 500;
}
.digest__chain {
  display: block;
  font-size: 12px;
  overflow-wrap: anywhere;
}
</style>
