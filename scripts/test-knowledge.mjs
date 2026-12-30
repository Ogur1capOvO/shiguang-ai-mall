import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { compileScript, parse } from 'vue/compiler-sfc'
import { createSSRApp, h } from 'vue'
import { renderToString } from 'vue/server-renderer'

// 使用 Vue 编译器运行页面脚本，替换浏览器与后端边界。
test('知识库导入、编辑、草稿检索和发布', async () => {
  const source = readFileSync(new URL('../src/views/admin/Knowledge.vue', import.meta.url), 'utf8')
  const sfc = parse(source).descriptor
  const code = compileScript(sfc, { id: 'knowledge-test' }).content
    .replace(/from ['"]vue['"]/g, 'from "' + import.meta.resolve('vue') + '"')
    .replace(/^import .* from '@.*$/gm, '')
  const fake = `
    const Icon = {}
    const useAuthStore = () => ({ token: 'demo' })
    const useUiStore = () => ({ toast() {} })
    const window = { confirm: () => true }
    export const calls = []
    let doc
    const uploadFile = async () => ({ title: '包装', content: '可以定制包装' })
    async function request(path, { method, body, token }) {
      calls.push({ path, method, body, token })
      if (method === 'GET') return path.endsWith('knowledge') ? [doc] : doc
      if (path.endsWith('compare')) return { matches: [doc] }
      doc = { ...doc, ...body, id: 'a', version: (doc?.version || 0) + 1 }
      return doc
    }
  `
  const mod = await import('data:text/javascript;base64,' + Buffer.from(fake + code).toString('base64'))
  let vm
  const app = createSSRApp({ setup() {
    vm = mod.default.setup({}, { expose() {} })
    return () => h('div')
  } })
  await renderToString(app)
  vm.start()
  await vm.upload({ target: { files: [{ size: 20 }] } })
  await vm.save()
  assert.equal(vm.selected.value.title, '包装')
  vm.edit(vm.selected.value)
  vm.draft.value.content = '包装颜色可以定制'
  await vm.save()
  assert.equal(mod.calls[3].path, '/admin/knowledge/a?version=1')
  vm.includeDraft.value = true
  vm.question.value = '如何定制？'
  await vm.compare()
  assert.equal(mod.calls.at(-1).body.draft, 'a')
  await vm.publish(vm.selected.value)
  assert.equal(vm.selected.value.published, true)
  assert.ok(mod.calls.every(c => c.token === 'demo'))
})
