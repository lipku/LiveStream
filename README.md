基于[LiveTalking](https://github.com/lipku/LiveTalking)的数字人直播工具  

根据添加的话术循环播放，中间能够插入弹幕回复。支持根据知识库回答问题  

## 效果演示

[![LiveStream 效果演示](./assets/livestream.png)](https://www.bilibili.com/video/BV18bSpzxE74/)

▶ [在 B 站观看完整演示视频](https://www.bilibili.com/video/BV18bSpzxE74/)

## 运行
### 前端 (Web)
cd frontend && npm run build

### 后端

推荐使用 [uv](https://docs.astral.sh/uv/) 管理 Python 版本与依赖（默认方案）；如果习惯 conda，也保留了等价的 conda 流程作为备用。依赖清单在 `backend/pyproject.toml`，版本锁定在 `backend/uv.lock`（建议使用最新版 uv，本仓库的 lock 由 uv 0.13 生成）。

#### 使用 uv（推荐）

```bash
# 安装 uv（已安装可跳过；Windows 见下方说明）
curl -LsSf https://astral.sh/uv/install.sh | sh

#git clone https://github.com/lipku/LiveStream.git 
cd livestream    # 或你 clone 后的仓库目录
cd backend
uv sync              # 自动创建 .venv 并按 uv.lock 安装依赖
uv run python app/main.py
```

> `uv run` 会自动使用 `backend/.venv`，无需手动激活；如需激活可执行 `source .venv/bin/activate`（Windows：`.venv\Scripts\activate`）。

Windows 安装 uv：

```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```


#### 使用 conda（备用）

`backend/requirements.txt` 由 `uv.lock` 导出，版本与 uv 方案一致；修改依赖时请按上面的 uv 命令重新生成，不要手工编辑。以下命令在仓库根目录执行（未 clone 时先参考上方 uv 章节）：

```bash
conda create -n livestream python=3.12
conda activate livestream
cd backend
pip install -r requirements.txt
python app/main.py
```

 

## 使用

1. 在 `backend` 目录 `uv run python app/main.py` 启动后会自动打开浏览器控制台（未自动打开时访问 http://127.0.0.1:8020）   
- 在系统设置项里配置数字人服务：默认直连本地 livetalking 服务器地址（可选输出方式），也可切换为「云服务」填写云平台 API 地址与 Token（云服务仅支持 WebRTC）；同时配置大模型的 apikey  
- 在话术管理项里添加需要播放的带货话术，支持文字和音频文件。   
- 在直播控制项里选择直播平台，点击开始直播。  
2. 用obs或直播伴侣抓屏推送数字人画面

## 弹幕抓取工具  
抖音  https://github.com/ape-byte/DouyinBarrageGrab  
视频号 https://github.com/fire4nt/wxlivespy  
淘宝  https://github.com/hotdogarea/chrome-taobao-live-crx


---

| 社区 | 链接 |
|------|------|
| 知识星球 | <https://t.zsxq.com/7NMyO> |
| 微信 | wxwubug (加群请备注) |
| X | <https://x.com/livetalking_ai> |
| Telegram | <https://t.me/livetalking> |
| Bilibili | <https://space.bilibili.com/349778507> |
| Youtube | <https://www.youtube.com/@lipku> |


<img src="./assets/qrcode-wechat.jpg" align="middle" />