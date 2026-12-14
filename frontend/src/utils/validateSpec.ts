/**
 * Structural check of a `.roboscope` spec (v1 and v2), run in the
 * browser. Port of the backend `validate_spec` that went with the
 * generation endpoints in #115; same rules, same messages.
 */
import * as yaml from 'js-yaml'

export interface SpecValidation {
  valid: boolean
  errors: string[]
  test_count: number
}

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

function checkExtAndPre(o: Obj, path: string, errors: string[]) {
  if (o.external_id != null && typeof o.external_id !== 'string') errors.push(`${path}.external_id must be a string`)
  const pre = o.preconditions
  if (pre == null) return
  if (!Array.isArray(pre)) errors.push(`${path}.preconditions must be a list`)
  else if (!pre.every((p) => typeof p === 'string')) errors.push(`${path}.preconditions must contain only strings`)
}

export function validateSpec(content: string): SpecValidation {
  let spec: unknown
  try {
    spec = yaml.load(content)
  } catch (e) {
    return { valid: false, errors: [`Invalid YAML: ${(e as Error).message}`], test_count: 0 }
  }
  if (!isObj(spec)) return { valid: false, errors: ['Spec must be a YAML mapping'], test_count: 0 }

  const errors: string[] = []
  let testCount = 0

  if (!('version' in spec)) errors.push("Missing 'version' field")
  else if (!['1', '2'].includes(String(spec.version))) errors.push("version must be '1' or '2'")

  const metadata = spec.metadata
  if (!isObj(metadata)) {
    errors.push("Missing or invalid 'metadata' section")
  } else {
    if (!('title' in metadata)) errors.push('metadata.title is required')
    if (!('target_file' in metadata)) errors.push('metadata.target_file is required')
    if (metadata.external_id != null && typeof metadata.external_id !== 'string') {
      errors.push('metadata.external_id must be a string')
    }
  }

  const testSets = spec.test_sets
  if (!Array.isArray(testSets)) {
    errors.push("Missing or invalid 'test_sets' section (must be a list)")
  } else {
    testSets.forEach((ts, i) => {
      const tsPath = `test_sets[${i}]`
      if (!isObj(ts)) { errors.push(`${tsPath} must be a mapping`); return }
      if (!('name' in ts)) errors.push(`${tsPath}.name is required`)
      checkExtAndPre(ts, tsPath, errors)
      if (!Array.isArray(ts.test_cases)) { errors.push(`${tsPath}.test_cases must be a list`); return }
      ts.test_cases.forEach((tc, j) => {
        const tcPath = `${tsPath}.test_cases[${j}]`
        if (!isObj(tc)) { errors.push(`${tcPath} must be a mapping`); return }
        if (!('name' in tc)) errors.push(`${tcPath}.name is required`)
        checkExtAndPre(tc, tcPath, errors)
        const steps = tc.steps
        if (steps != null) {
          if (!Array.isArray(steps)) errors.push(`${tcPath}.steps must be a list`)
          else steps.forEach((step, k) => {
            if (typeof step === 'string') return
            if (isObj(step)) {
              if (!('action' in step)) errors.push(`${tcPath}.steps[${k}]: structured step must have 'action'`)
            } else {
              errors.push(`${tcPath}.steps[${k}]: step must be a string or object with 'action'`)
            }
          })
        }
        testCount++
      })
    })
  }

  return { valid: errors.length === 0, errors, test_count: testCount }
}
