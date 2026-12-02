import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import { createPinia, setActivePinia } from 'pinia'
import en from '@/i18n/locales/en'
import RepoHostingDialog from '@/components/repos/RepoHostingDialog.vue'
import type { Repository } from '@/types/domain.types'

const { updateRepo } = vi.hoisted(() => ({ updateRepo: vi.fn() }))
vi.mock('@/api/repos.api', () => ({ updateRepo }))

const repo = { id: 3, name: 'orders', hosting_kind: null, hosting_token_set: true } as Repository

function mountDialog() {
  return mount(RepoHostingDialog, {
    props: { repo },
    global: { plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })] },
    attachTo: document.body,
  })
}

describe('RepoHostingDialog', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    updateRepo.mockReset().mockResolvedValue(repo)
    document.body.innerHTML = ''
  })

  it('sends a typed token write-only, keeps it when left empty, removes it on request', async () => {
    const w = mountDialog()
    await flushPromises()
    const input = document.querySelector<HTMLInputElement>('#hosting-token')!
    expect(input.type).toBe('password')
    expect(document.body.textContent).toContain('A token is stored')

    input.value = 'ghp_new'
    input.dispatchEvent(new Event('input'))
    document.querySelector('form')!.dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(updateRepo).toHaveBeenLastCalledWith(3, { hosting_kind: null, hosting_token: 'ghp_new' })

    await w.setProps({ repo: { ...repo } })
    document.querySelector('form')!.dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(updateRepo).toHaveBeenLastCalledWith(3, { hosting_kind: null }) // kept

    await w.setProps({ repo: { ...repo } })
    const remove = [...document.querySelectorAll('button')].find((b) => b.textContent?.includes('Remove token'))!
    remove.click()
    await flushPromises()
    expect(updateRepo).toHaveBeenLastCalledWith(3, { hosting_kind: null, hosting_token: '' })
    w.unmount()
  })

  it('switches unattended repair on as the current user and names who repairs act as', async () => {
    const w = mountDialog()
    await flushPromises()
    const state = () => document.querySelector('[data-testid="repo-repair-state"]')!.textContent
    expect(state()).toContain('Off.')

    updateRepo.mockResolvedValue({ ...repo, repair_user_id: 7, repair_username: 'lead' })
    document.querySelector<HTMLButtonElement>('[data-testid="repo-repair-toggle"]')!.click()
    await flushPromises()
    expect(updateRepo).toHaveBeenLastCalledWith(3, { repair: true })
    expect(state()).toContain('repairs act as lead')

    updateRepo.mockResolvedValue({ ...repo, repair_user_id: null, repair_username: null })
    document.querySelector<HTMLButtonElement>('[data-testid="repo-repair-toggle"]')!.click()
    await flushPromises()
    expect(updateRepo).toHaveBeenLastCalledWith(3, { repair: false })
    expect(state()).toContain('Off.')
    w.unmount()
  })
})
