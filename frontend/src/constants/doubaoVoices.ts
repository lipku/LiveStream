/**
 * 豆包（火山引擎）TTS 音色预设
 *
 * 与云平台直播页保持一致：ResourceId = seed-tts-2.0，故只列 *_uranus_bigtts 系列。
 * 完整列表见 https://docs.volcengine.com/docs/6561/1257544
 * 选择后通过 offer 参数 tts=doubao + refaudio=<音色ID> 下发给数字人服务。
 */

export interface DoubaoVoiceOption {
  label: string
  value: string
}

export interface DoubaoVoiceGroup {
  label: string
  options: DoubaoVoiceOption[]
}

/** 服务端默认音色的哨兵值：不向服务端传 tts/refaudio */
export const DEFAULT_VOICE = 'default'

export const DOUBAO_VOICE_GROUPS: DoubaoVoiceGroup[] = [
  {
    label: '豆包 2.0 女声',
    options: [
      { label: 'Vivi 2.0 - 通用女声(默认)', value: 'zh_female_vv_uranus_bigtts' },
      { label: '小何 2.0 - 通用女声', value: 'zh_female_xiaohe_uranus_bigtts' },
      { label: '爽快思思 2.0 - 爽快女声', value: 'zh_female_shuangkuaisisi_uranus_bigtts' },
      { label: '知性灿灿 2.0 - 知性女声', value: 'zh_female_cancan_uranus_bigtts' },
      { label: '甜美小源 2.0 - 甜美女声', value: 'zh_female_tianmeixiaoyuan_uranus_bigtts' },
      { label: '暖阳女声 2.0 - 客服女声', value: 'zh_female_kefunvsheng_uranus_bigtts' },
      { label: '清新女声 2.0 - 清新女声', value: 'zh_female_qingxinnvsheng_uranus_bigtts' },
      { label: '知性女声 2.0 - 知性女声', value: 'zh_female_zhixingnv_uranus_bigtts' },
      { label: '流畅女声 2.0 - 流畅女声', value: 'zh_female_liuchangnv_uranus_bigtts' },
      { label: '魅力苏菲 2.0 - 魅力女声', value: 'zh_female_sophie_uranus_bigtts' },
      { label: '邻家女孩 2.0 - 邻家女声', value: 'zh_female_linjianvhai_uranus_bigtts' },
      { label: '甜美桃子 2.0 - 甜美女声', value: 'zh_female_tianmeitaozi_uranus_bigtts' },
      { label: '撒娇学妹 2.0 - 撒娇女声', value: 'zh_female_sajiaoxuemei_uranus_bigtts' },
      { label: '魅力女友 2.0 - 女友音', value: 'zh_female_meilinvyou_uranus_bigtts' },
      { label: '温柔淑女 2.0 - 温柔女声', value: 'zh_female_wenroushunv_uranus_bigtts' },
      { label: '高冷御姐 2.0 - 高冷女声', value: 'zh_female_gaolengyujie_uranus_bigtts' },
      { label: '古风少御 2.0 - 古风女声', value: 'zh_female_gufengshaoyu_uranus_bigtts' },
      { label: '鸡汤女 2.0 - 情感女声', value: 'zh_female_jitangnv_uranus_bigtts' },
      { label: '少儿故事 2.0 - 儿童故事', value: 'zh_female_shaoergushi_uranus_bigtts' },
      { label: '儿童绘本 2.0 - 绘本朗读', value: 'zh_female_xiaoxue_uranus_bigtts' },
    ],
  },
  {
    label: '豆包 2.0 男声',
    options: [
      { label: '云舟 2.0 - 通用男声', value: 'zh_male_m191_uranus_bigtts' },
      { label: '小天 2.0 - 通用男声', value: 'zh_male_taocheng_uranus_bigtts' },
      { label: '刘飞 2.0 - 通用男声', value: 'zh_male_liufei_uranus_bigtts' },
      { label: '大壹 2.0 - 讲述男声', value: 'zh_male_dayi_uranus_bigtts' },
      { label: '少年梓辛 2.0 - 少年音', value: 'zh_male_shaonianzixin_uranus_bigtts' },
      { label: '儒雅青年 2.0 - 儒雅男声', value: 'zh_male_ruyaqingnian_uranus_bigtts' },
      { label: '儒雅逸辰 2.0 - 儒雅男声', value: 'zh_male_ruyayichen_uranus_bigtts' },
      { label: '温暖阿虎 2.0 - 温暖男声', value: 'zh_male_wennuanahu_uranus_bigtts' },
      { label: '阳光青年 2.0 - 阳光男声', value: 'zh_male_yangguangqingnian_uranus_bigtts' },
      { label: '温柔小哥 2.0 - 温柔男声', value: 'zh_male_wenrouxiaoge_uranus_bigtts' },
      { label: '邻家男孩 2.0 - 邻家男声', value: 'zh_male_linjiananhai_uranus_bigtts' },
      { label: '东方浩然 2.0 - 沉稳男声', value: 'zh_male_dongfanghaoran_uranus_bigtts' },
      { label: '擎苍 2.0 - 大气男声', value: 'zh_male_qingcang_uranus_bigtts' },
      { label: '高冷沉稳 2.0 - 高冷男声', value: 'zh_male_gaolengchenwen_uranus_bigtts' },
      { label: '霸气青叔 2.0 - 大叔音', value: 'zh_male_baqiqingshu_uranus_bigtts' },
      { label: '傲娇霸总 2.0 - 霸总音', value: 'zh_male_aojiaobazong_uranus_bigtts' },
      { label: '解说小明 2.0 - 解说男声', value: 'zh_male_jieshuoxiaoming_uranus_bigtts' },
      { label: '磁性解说男声 2.0 - 磁性解说', value: 'zh_male_cixingjieshuonan_uranus_bigtts' },
      { label: '悬疑解说 2.0 - 悬疑解说', value: 'zh_male_xuanyijieshuo_uranus_bigtts' },
      { label: '深夜播客 2.0 - 播客男声', value: 'zh_male_shenyeboke_uranus_bigtts' },
      { label: '广告解说 2.0 - 广告男声', value: 'zh_male_guanggaojieshuo_uranus_bigtts' },
      { label: '猴哥 2.0 - 角色音', value: 'zh_male_sunwukong_uranus_bigtts' },
      { label: '唐僧 2.0 - 角色音', value: 'zh_male_tangseng_uranus_bigtts' },
      { label: '猪八戒 2.0 - 角色音', value: 'zh_male_zhubajie_uranus_bigtts' },
      { label: '熊二 2.0 - 角色音', value: 'zh_male_xionger_uranus_bigtts' },
    ],
  },
  {
    label: '豆包 2.0 多语种',
    options: [
      { label: 'Dacey 2.0 - 英文女声', value: 'en_female_dacey_uranus_bigtts' },
      { label: 'Stokie 2.0 - 英文女声', value: 'en_female_stokie_uranus_bigtts' },
    ],
  },
]
