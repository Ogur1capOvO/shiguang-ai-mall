import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { compileScript, parse } from 'vue/compiler-sfc'
import { createSSRApp, h } from 'vue'
import { renderToString } from 'vue/server-renderer'

test('以图搜商品拒绝无效格式，发送文件，清理预览并忽略过期响应', async () => {
  const source = readFileSync(new URL('../src/components/web/ImageSearch.vue', import.meta.url), 'utf8')
  const code = compileScript(parse(source).descriptor, { id: 'vision-test' }).content
    .replace(/from ['"]vue['"]/g, 'from "' + import.meta.resolve('vue') + '"')
    .replace(/^import .* from ('vue-router'|'.\/ProductCard.vue')$/gm, '')
  const fake = `
    const ProductCard = {}
    const useRoute = () => ({ fullPath: '/' })
    export const calls = []
    const fetch = (path, options) => new Promise(resolve => calls.push({path, options, resolve}))
  `
  const mod = await import('data:text/javascript;base64,' + Buffer.from(fake + code).toString('base64'))
  let vm
  const app = createSSRApp({ setup() {
    vm = mod.default.setup({}, { expose() {} })
    return () => h('div')
  } })
  await renderToString(app)
  vm.picker.value = { value: '' }
  await vm.search(new File(['bad'], 'test.txt', {type: 'text/plain'}))
  assert.equal(mod.calls.length, 0)
  const file = new File(['bytes'], 'test.jpg', {type:'image/jpeg'})
  const first = vm.search(file)
  const second = vm.search(file)
  const [a,b] = mod.calls
  assert.ok(a.options.signal.aborted)
  assert.equal(b.path, '/api/shop/vision/search')
  assert.equal(b.options.body.get('file').name, 'test.jpg')
  const response = label => ({ok:true,json:async () => ({code:0,data:{label,items:[]}})})
  b.resolve(response('耳机'))
  await second
  a.resolve(response('音箱'))
  await first
  assert.equal(vm.result.value.label, '耳机')
  vm.clear()
  assert.equal(vm.preview.value,'')
  assert.equal(vm.result.value,null)
})
