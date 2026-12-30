<script setup>
/**
 * 后台 · 分类管理
 * 列表（带商品数）+ 新增/编辑弹窗 + 上移下移排序 + 启停 + 删除（有商品时拦下）
 */
import { onMounted, reactive, ref } from 'vue'
import Icon from '@/components/base/Icon.vue'
import {
  createCategory,
  deleteCategory,
  getAdminCategories,
  moveCategory,
  updateCategory
} from '@/api/adminCatalogApi'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const auth = useAuthStore()

const loading = ref(true)
const data = ref({ list: [], summary: {} })
const editing = ref(null) // null | { id?, name, short, enabled }
const saving = ref(false)
const errMsg = ref('')

const form = reactive({ name: '', short: '', enabled: true })

onMounted(load)

async function load() {
  loading.value = true
  data.value = await getAdminCategories(auth.token)
  loading.value = false
}

function openCreate() {
  editing.value = { id: null }
  form.name = ''
  form.short = ''
  form.enabled = true
  errMsg.value = ''
}

function openEdit(category) {
  editing.value = { id: category.id }
  form.name = category.name
  form.short = category.iconText
  form.enabled = category.enabled
  errMsg.value = ''
}

function closeModal() {
  if (saving.value) return
  editing.value = null
  errMsg.value = ''
}

async function save() {
  if (saving.value) return
  errMsg.value = ''
  if (!form.name.trim()) {
    errMsg.value = '请填写分类名称'
    return
  }
  saving.value = true
  try {
    if (editing.value.id) {
      await updateCategory(auth.token, editing.value.id, {
        name: form.name,
        iconText: form.short,
        enabled: form.enabled
      })
      ui.toast('分类已保存')
    } else {
      await createCategory(auth.token, { name: form.name, iconText: form.short })
      ui.toast('分类已创建')
    }
    editing.value = null
    await load()
  } catch (e) {
    errMsg.value = e?.message || '保存失败'
  } finally {
    saving.value = false
  }
}

async function move(category, dir) {
  try {
    await moveCategory(auth.token, category.id, dir)
    data.value = await getAdminCategories(auth.token)
    ui.toast(`「${category.name}」已${dir < 0 ? '上移' : '下移'}`)
  } catch (e) {
    ui.toast(e?.message || '移动失败', 'warn')
  }
}

async function toggle(category) {
  await updateCategory(auth.token, category.id, { name: category.name, enabled: !category.enabled })
  ui.toast(`「${category.name}」已${category.enabled ? '停用' : '启用'}`)
  load()
}

async function remove(category) {
  if (!window.confirm(`确定删除分类「${category.name}」吗？`)) return
  try {
    await deleteCategory(auth.token, category.id)
    ui.toast('分类已删除')
    load()
  } catch (e) {
    ui.toast(e?.message || '删除失败', 'warn')
  }
}
</script>

<template>
  <Teleport defer to="#tb-actions-extra">
    <button class="btn-primary" @click="openCreate">＋ 新增分类</button>
  </Teleport>

  <div class="filter-bar">
    <span class="f-note">
      共 <b>{{ data.summary.total }}</b> 个分类 · 启用 {{ data.summary.enabled }} 个 ·
      已归类商品 {{ data.summary.products }} 件
    </span>
    <div class="f-spacer" />
    <span class="f-note">排序会同步到用户端首页的分类入口</span>
  </div>

  <table class="data-table">
    <thead>
      <tr>
        <th style="width: 60px">排序</th>
        <th>分类</th>
        <th>标识</th>
        <th>商品数</th>
        <th>状态</th>
        <th>操作</th>
      </tr>
    </thead>
    <tbody>
      <template v-if="loading">
        <tr v-for="i in 5" :key="`sk-${i}`">
          <td colspan="6"><div class="sk sk-line" style="width: 60%" /></td>
        </tr>
      </template>

      <template v-else>
        <tr v-for="(c, i) in data.list" :key="c.id">
          <td>
            <div class="sort-btns">
              <button :disabled="i === 0" title="上移" @click="move(c, -1)">▲</button>
              <button :disabled="i === data.list.length - 1" title="下移" @click="move(c, 1)">▼</button>
            </div>
          </td>
          <td>
            <div class="cell-prod">
              <span class="cat-dot" :class="c.color">{{ c.iconText }}</span>
              <b>{{ c.name }}</b>
            </div>
          </td>
          <td><code class="key-code">#{{ c.id }}</code></td>
          <td>
            <b>{{ c.productCount }}</b> 件
          </td>
          <td>
            <span class="tag" :class="c.enabled ? 'green' : 'gray'">{{ c.enabled ? '启用' : '停用' }}</span>
          </td>
          <td>
            <span class="ops">
              <i @click="openEdit(c)">编辑</i>
              <i @click="toggle(c)">{{ c.enabled ? '停用' : '启用' }}</i>
              <i class="del" @click="remove(c)">删除</i>
            </span>
          </td>
        </tr>
      </template>
    </tbody>
  </table>

  <!-- 新增 / 编辑弹窗 -->
  <div v-if="editing" class="modal-mask" @click.self="closeModal">
    <form class="modal-card" novalidate @submit.prevent="save">
      <button type="button" class="modal-close" aria-label="关闭" @click="closeModal"><Icon name="close" /></button>
      <h2>{{ editing.id ? '编辑分类' : '新增分类' }}</h2>
      <p class="modal-sub">改名会同步更新该分类下商品的分类字段</p>

      <label class="field">
        <span class="f-label">分类名称</span>
        <div class="f-input" :class="{ err: errMsg }">
          <Icon name="category" />
          <input v-model="form.name" placeholder="如：耳机音响" @input="errMsg = ''">
        </div>
      </label>

      <label class="field">
        <span class="f-label">图标文字（1 个字，留空取名称首字）</span>
        <div class="f-input">
          <Icon name="star" />
          <input v-model="form.short" maxlength="1" placeholder="数">
        </div>
      </label>

      <div v-if="editing.id" class="switch-row">
        <span>启用该分类</span>
        <button type="button" class="switch" :class="{ on: form.enabled }" @click="form.enabled = !form.enabled"><i /></button>
      </div>

      <p v-if="errMsg" class="modal-err">{{ errMsg }}</p>

      <button type="submit" class="btn-primary btn-lg" :disabled="saving">
        {{ saving ? '保存中…' : '保 存' }}
      </button>
    </form>
  </div>
</template>

<style scoped>
.f-note b {
  color: var(--brand);
}
.sort-btns {
  display: flex;
  gap: 4px;
}
.sort-btns button {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  border: 1px solid var(--line);
  background: #fff;
  font-size: 10px;
  color: var(--ink-2);
}
.sort-btns button:hover:not(:disabled) {
  border-color: var(--brand);
  color: var(--brand);
}
.sort-btns button:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}
.cat-dot {
  width: 30px;
  height: 30px;
  border-radius: 9px;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 700;
  flex-shrink: 0;
}
.key-code {
  font-size: 12px;
  color: var(--mut);
  background: #f5f3ee;
  padding: 2px 7px;
  border-radius: 5px;
}
.switch {
  border: none;
  padding: 0;
}
</style>
