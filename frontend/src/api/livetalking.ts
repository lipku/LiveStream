/**
 * 直连 LiveTalking 服务器（不经后端代理）
 *
 * 前端自行发起 WebRTC offer 建立视频/音频 + datachannel 连接，
 * offer 返回的 sessionid 再传给后端用于驱动播放。
 */

import type { OfferParams } from '@/types'

export interface OfferResponse {
  code?: number
  msg?: string
  sdp: string
  type: RTCSdpType
  sessionid: string
}

/**
 * POST {baseUrl}/offer — SDP 交换，返回 answer + sessionid
 *
 * 可附带 avatar / model / multiavatar_config，服务端据此选择会话使用的形象
 * （见 LiveTalking app.py::build_avatar_session）。
 */
export async function postOffer(
  baseUrl: string,
  body: { sdp: string; type: RTCSdpType } & OfferParams
): Promise<OfferResponse> {
  const resp = await fetch(`${baseUrl.replace(/\/$/, '')}/offer`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await resp.json()
  if (!data.sessionid) {
    throw new Error(data.msg || '建立连接失败')
  }
  return data
}
