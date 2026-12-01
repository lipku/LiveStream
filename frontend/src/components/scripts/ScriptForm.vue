<template>
  <el-form :model="form" label-width="80px" style="max-width: 600px">
    <el-form-item label="标题">
      <el-input v-model="form.title" placeholder="话术标题" />
    </el-form-item>
    <el-form-item label="类型">
      <el-radio-group v-model="form.type">
        <el-radio value="text">文字</el-radio>
        <el-radio value="audio">音频</el-radio>
        <el-radio v-if="!isCloud" value="video">视频</el-radio>
      </el-radio-group>
    </el-form-item>
    <el-form-item v-if="form.type === 'text'" label="内容">
      <el-input
        v-model="form.content"
        type="textarea"
        :rows="3"
        :maxlength="isCloud ? 200 : undefined"
        :show-word-limit="isCloud"
        placeholder="输入话术文字内容..."
      />
      <div v-if="isCloud" style="font-size: 12px; color: #909399; line-height: 1.6">
        云服务单条文本上限 200 字，超出会在播放时被跳过
      </div>
    </el-form-item>
    <el-form-item v-if="form.type === 'audio'" label="音频">
      <el-upload
        :before-upload="handleMediaSelect"
        :show-file-list="!!selectedFile"
        :file-list="mediaFileList"
        accept="audio/*"
      >
        <el-button type="primary" plain>选择音频文件</el-button>
      </el-upload>
    </el-form-item>
    <el-form-item v-if="form.type === 'video'" label="视频">
      <el-upload
        :before-upload="handleMediaSelect"
        :show-file-list="!!selectedFile"
        :file-list="mediaFileList"
        accept="video/*"
      >
        <el-button type="primary" plain>选择视频文件（25fps, mp4）</el-button>
      </el-upload>
    </el-form-item>
    <el-form-item label="标签">
      <el-select
        v-model="form.tags"
        multiple
        filterable
        allow-create
        placeholder="输入标签按回车"
        style="width: 100%"
      />
    </el-form-item>
    <el-form-item label=" ">
      <el-button type="primary" @click="handleSubmit" :loading="submitting" :disabled="!canSubmit">
        添加话术
      </el-button>
    </el-form-item>
  </el-form>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import type { UploadFile } from 'element-plus'
import { createScript, uploadFile } from '@/api/scripts'
import { useLivestreamStore } from '@/stores/livestream'

const emit = defineEmits<{ created: [] }>()

const livestream = useLivestreamStore()
/** 云服务不支持视频话术（无 convert_custom_media），且单条文本有 200 字上限 */
const isCloud = computed(() => livestream.ltMode === 'cloud')

// 直接进「话术管理」时 store 可能还是默认值，先拉一次服务配置
onMounted(() => { livestream.fetchLtConfig() })

const form = reactive({ title: '', type: 'text' as string, content: '', tags: [] as string[] })
const selectedFile = ref<File | null>(null)
const submitting = ref(false)

const canSubmit = computed(() => {
  if (!form.title) return false
  if (form.type === 'text' && !form.content) return false
  if ((form.type === 'audio' || form.type === 'video') && !selectedFile.value) return false
  return true
})

const mediaFileList = computed(() => {
  if (!selectedFile.value) return []
  return [{ name: selectedFile.value.name, uid: 1 }]
})

function handleMediaSelect(file: UploadFile) {
  selectedFile.value = file as unknown as File
  return false
}

async function handleSubmit() {
  submitting.value = true
  try {
    const script = await createScript({ title: form.title, type: form.type, content: form.content, tags: form.tags })
    if (selectedFile.value) {
      await uploadFile(script.id, selectedFile.value)
    }
    ElMessage.success('话术已添加')
    form.title = ''
    form.content = ''
    form.tags = []
    selectedFile.value = null
    emit('created')
  } finally {
    submitting.value = false
  }
}
</script>
