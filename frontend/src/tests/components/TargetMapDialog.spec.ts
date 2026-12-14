/**
 * The target map form (#111): what it sends to the server and how it shows the
 * server's refusal. The server validates and writes; the form never asks for a
 * secret value.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createI18n } from 'vue-i18n'
import TargetMapDialog from '@/components/repos/TargetMapDialog.vue'
import en from '@/i18n/locales/en'
import { getTargetMap, replaceTargetMap } from '@/api/repos.api'
import { useAuthStore } from '@/stores/auth.store'
import type { Role } from '@/types/domain.types'

vi.mock('@/api/repos.api', () => ({ getTargetMap: vi.fn(), replaceTargetMap: vi.fn() }))

const SHOP = {
  technology: 'web',
  library: 'Browser',
  addresses: ['https://shop.test.local'],
  secrets: ['SHOP_PASSWORD'],
}

/** The edit state follows the role on repository 7, not the global role. */
async function open(repoRole: Role = 'editor', globalRole: Role = 'viewer') {
  useAuthStore().user = {
    id: 1, email: 'u@x', username: 'u', role: globalRole, is_active: true,
    created_at: '', last_login_at: null, effective_roles_by_repo: { '7': repoRole },
  }
  const w = mount(TargetMapDialog, {
    props: { modelValue: true, repoId: 7 },
    global: {
      plugins: [createI18n({ legacy: false, locale: 'en', messages: { en } })],
      stubs: { BaseModal: { template: '<div><slot /><slot name="footer" /></div>' } },
    },
  })
  await flushPromises()
  return w
}

const byId = (w: Awaited<ReturnType<typeof open>>, id: string) => w.findAll(`[data-testid="${id}"]`)

describe('TargetMapDialog', () => {
  beforeEach(() => {
    vi.mocked(getTargetMap).mockResolvedValue({ exists: true, targets: { shop: SHOP } })
    vi.mocked(replaceTargetMap).mockImplementation(async (_id, targets) => ({ exists: true, targets }))
  })

  it('shows the map and saves changes, an added and a removed target as the whole map', async () => {
    const w = await open()
    expect(getTargetMap).toHaveBeenCalledWith(7)
    expect((byId(w, 'target-map-addresses')[0].element as HTMLTextAreaElement).value).toBe(
      'https://shop.test.local',
    )

    await byId(w, 'target-map-addresses')[0].setValue('https://shop.test.local\n\n api.test.local:8443 ')
    await byId(w, 'target-map-add')[0].trigger('click')
    await byId(w, 'target-map-name')[1].setValue('db')
    await byId(w, 'target-map-technology')[1].setValue('database')
    await byId(w, 'target-map-addresses')[1].setValue('file:data/app.db')
    await byId(w, 'target-map-writes')[1].setValue(true)
    await byId(w, 'target-map-save')[0].trigger('click')
    await flushPromises()

    expect(replaceTargetMap).toHaveBeenLastCalledWith(7, {
      shop: { ...SHOP, addresses: ['https://shop.test.local', 'api.test.local:8443'] },
      db: { technology: 'database', addresses: ['file:data/app.db'], writes: true },
    })

    await byId(w, 'target-map-remove')[0].trigger('click')
    await byId(w, 'target-map-save')[0].trigger('click')
    await flushPromises()
    expect(vi.mocked(replaceTargetMap).mock.calls.at(-1)![1]).toEqual({
      db: { technology: 'database', addresses: ['file:data/app.db'], writes: true },
    })
  })

  it("shows the server's reason next to the form", async () => {
    vi.mocked(replaceTargetMap).mockRejectedValue({
      response: { data: { detail: "targets.toml: shop.addresses: 'https://' is not an address" } },
    })
    const w = await open()
    await byId(w, 'target-map-save')[0].trigger('click')
    await flushPromises()
    expect(byId(w, 'target-map-error')[0].text()).toBe(
      "targets.toml: shop.addresses: 'https://' is not an address",
    )
  })

  it('replaces an unreadable map only once the user confirms', async () => {
    vi.mocked(getTargetMap).mockRejectedValue({
      response: { data: { detail: 'targets.toml: shop must be a table, written [shop]' } },
    })
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    const w = await open()
    expect(byId(w, 'target-map-error')[0].text()).toContain('shop must be a table')
    await byId(w, 'target-map-add')[0].trigger('click')
    await byId(w, 'target-map-name')[0].setValue('shop')
    await byId(w, 'target-map-save')[0].trigger('click')
    await flushPromises()
    expect(confirm).toHaveBeenCalled()
    expect(replaceTargetMap).not.toHaveBeenCalled()
    confirm.mockRestore()
  })

  it('asks only for secret names, never for a value', async () => {
    const w = await open()
    expect(w.findAll('input[type="password"]')).toHaveLength(0)
    expect(w.text()).toContain('Only the NAMES of environment variables, never their values')
    expect(byId(w, 'target-map-guard-note')[0].text()).toContain('its runs are guarded')
  })

  it('says when there is no map, and is read-only below the editor role', async () => {
    vi.mocked(getTargetMap).mockResolvedValue({ exists: false, targets: {} })
    const w = await open('runner', 'admin')
    expect(byId(w, 'target-map-none')).toHaveLength(1)
    expect(byId(w, 'target-map-save')).toHaveLength(0)
    expect(byId(w, 'target-map-add')).toHaveLength(0)
  })

  it('a global viewer with editor on this repository can edit', async () => {
    const w = await open('editor', 'viewer')
    expect(byId(w, 'target-map-save')).toHaveLength(1)
  })

  it('warns before saving a map with comments, and saves only once confirmed', async () => {
    vi.mocked(getTargetMap).mockResolvedValue({ exists: true, targets: { shop: SHOP }, has_comments: true })
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    const w = await open()
    expect(byId(w, 'target-map-comments-note')[0].text()).toContain('Explorer')
    await byId(w, 'target-map-save')[0].trigger('click')
    await flushPromises()
    expect(confirm).toHaveBeenCalledWith(en.repos.targetMap.dropsComments)
    expect(replaceTargetMap).not.toHaveBeenCalled()

    confirm.mockReturnValue(true)
    await byId(w, 'target-map-save')[0].trigger('click')
    await flushPromises()
    expect(replaceTargetMap).toHaveBeenCalledTimes(1)
    confirm.mockRestore()
  })

  it('does not ask when the map has no comments', async () => {
    const confirm = vi.spyOn(window, 'confirm')
    const w = await open()
    expect(byId(w, 'target-map-comments-note')).toHaveLength(0)
    await byId(w, 'target-map-save')[0].trigger('click')
    await flushPromises()
    expect(confirm).not.toHaveBeenCalled()
    confirm.mockRestore()
  })
})
