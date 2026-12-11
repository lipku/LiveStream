/**
 * LLM / Embedding 供应商预设。
 *
 * 新增供应商只需要改这个文件：在 PROVIDERS 里加一项即可。
 * 供应商回显识别会自动从 baseUrl 的域名推导，无需再改 inferProvider()；
 * 如果同一供应商还有别的域名（如国际版），用 matchHosts 补充。
 */

export interface ProviderPreset {
  value: string
  label: string
  /** OpenAI 兼容 Base URL；custom 留空表示保留用户当前填写 */
  baseUrl: string
  /** 注册 / 获取 API Key 的链接；留空则不显示 */
  apiKeyUrl: string
  defaultLlmModel?: string
  defaultEmbeddingModel?: string
  /** 是否提供 Embedding 接口；false 时 Embedding 下拉置灰并标注 */
  embeddingSupported: boolean
  /** 额外用于 Base URL 回显识别的域名（baseUrl 的 host 会自动识别） */
  matchHosts?: string[]
}

export const PROVIDERS: ProviderPreset[] = [
  {
    value: 'qwen',
    label: '通义千问（阿里云百炼）',
    baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    apiKeyUrl: 'https://bailian.console.aliyun.com/cn-beijing/model/settings/api-key',
    defaultLlmModel: 'qwen-plus',
    defaultEmbeddingModel: 'text-embedding-v4',
    embeddingSupported: true,
  },
  {
    value: 'deepseek',
    label: 'DeepSeek',
    baseUrl: 'https://api.deepseek.com',
    apiKeyUrl: 'https://platform.deepseek.com/api_keys',
    defaultLlmModel: 'deepseek-chat',
    embeddingSupported: false,
  },
  {
    value: 'modelgo',
    label: 'ModelGo',
    // OpenAI 兼容地址必须带 /v1；少了会 301 到官网 HTML，导致模型列表解析失败
    baseUrl: 'https://api.modelgo.ai/v1',
    apiKeyUrl: 'https://modelgo.ai/?utm_source=livetalking&utm_medium=sponsorship&utm_content=app&campaign_id=livetalking&ad_group_id=app',
    defaultLlmModel: '',
    embeddingSupported: true,
  },
  {
    value: 'DeepSider',
    label: 'DeepSider',
    // OpenAI 兼容地址必须带 /v1；少了会 301 到官网 HTML，导致模型列表解析失败
    baseUrl: 'https://www.deepsiderapi.com/v1',
    apiKeyUrl: 'https://www.deepsiderapi.com/?utm_source=LiveTalking',
    defaultLlmModel: '',
    embeddingSupported: false,
  },
  {
    value: 'infistar',
    label: '无限星河',
    // OpenAI 兼容地址必须带 /v1；少了会 301 到官网 HTML，导致模型列表解析失败
    baseUrl: 'https://infistar.cc/v1',
    apiKeyUrl: 'https://www.infistar.cc/register?aff=Y3CSZYCQ&ref_source=link',
    defaultLlmModel: '',
    embeddingSupported: true,
  },
  {
    value: 'orcarouter',
    label: 'OrcaRouter',
    // OpenAI 兼容地址必须带 /v1；少了会 301 到官网 HTML，导致模型列表解析失败
    baseUrl: 'https://api.orcarouter.ai/v1',
    apiKeyUrl: 'https://www.orcarouter.ai/ref/ref_ecb2e41965cb84fbc26d',
    defaultLlmModel: 'orcarouter/auto',
    embeddingSupported: true,
  },
  {
    value: 'custom',
    label: '自定义（OpenAI 兼容）',
    baseUrl: '',
    apiKeyUrl: '',
    embeddingSupported: true,
  },
]

/** Embedding 下拉选项：不支持 Embedding 的供应商置灰并标注 */
export const EMBEDDING_PROVIDERS = PROVIDERS.map((p) =>
  p.embeddingSupported ? p : { ...p, label: `${p.label}（暂不支持 Embedding）` },
)

function hostOf(url: string): string {
  try {
    return new URL(url).host.toLowerCase()
  } catch {
    return ''
  }
}

/** 根据 Base URL 识别供应商（用于刷新后回显，不改变配置） */
export function inferProvider(baseUrl: string): string {
  const url = (baseUrl || '').toLowerCase()
  if (!url) return 'custom'
  for (const p of PROVIDERS) {
    if (!p.value || p.value === 'custom') continue
    const hosts = [hostOf(p.baseUrl), ...(p.matchHosts || [])]
      .filter(Boolean)
      .map((h) => h.toLowerCase())
    if (hosts.some((h) => url.includes(h))) return p.value
  }
  return 'custom'
}
