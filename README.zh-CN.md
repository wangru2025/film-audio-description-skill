# 影视口述影像制作技能

简体中文 | [English](README.md)

[更新日志](CHANGELOG.zh-CN.md)

这是一个交互式 Codex 技能，用于为短视频、动画和长篇电影制作可审阅的中文口述影像。

技能会先盘点影片以及用户提供的 SRT、演员角色表、定妆照、人物参考图和制作资料，只分析这些可信材料尚未解决的部分；随后维护画面证据、人物身份和剧情连续性，并生成标准 SRT 口述稿供审阅。默认在用户批准完全对应的 SRT 与机器 cue 版本后才批量合成语音和混音；用户明确要求跳过时，技能记录精确作用域与脚本哈希，并标记为豁免而非批准。

## 主要功能

- 生成方便盲人用户审阅的中文带时间码口述稿
- 默认执行“先审稿、批准后再合成和混音”；用户可明确豁免这一技能级流程门禁
- 以标准 SRT 作为主要审稿件，并提供独立的证据与疑问映射
- 支持专业辅助材料：验证后的对白 SRT 可替代完整转写，带标签的定妆照可加速人物绑定
- 按场景切分长片，并利用子代理分批分析
- 让每条口述关联结构化画面观察与证据时间点，防止退化成剧情摘要
- 自动检查复述对白、画面覆盖稀疏、连续性资料缺失和长片后段偷懒漂移
- 先按场景规划口述密度，再检查重复视觉 beat、同一观察复用、通用理由和场景发声占比，避免从过疏直接摆到过密
- 将 ASR/字幕交集作为待分类警告，区分真实对白、ASR 错误、背景人声/歌词和非语音，不会自动移动口述或伪造用户批准
- 生成统一 `speech-presence` 时间线，把对白、宽 transcript、VAD 和对白字幕取并集；候选空档绑定该时间线哈希，源文件变化后自动失效
- 支持经授权的独立密度子代理审稿；审稿人不能修改正式稿，报告绑定稿件/计划/观察证据哈希，高中严重度问题必须由协调者逐项处理
- 支持朗读外语/方言对白的已核对中文字幕，并允许该翻译完整覆盖对应原声
- 用户可明确跳过批次暂停、最终审稿或其他技能默认门禁；技能记录原话和范围后继续，不会用自身默认规则拒绝用户
- 依据片内证据确认角色身份，并提供有限时间内压缩文字和避让对白的详细规则
- 用户选择描述片头片尾后，强制覆盖公司 Logo、片名和所选演职员字幕
- 维护人物称呼、身份揭晓顺序、地点、物品和跨段剧情连续性
- 使用自然神经语音，按照实际可用时间动态调整语速
- 仅在口述实际发声期间压低原声；没有口述时保持影片原始音量
- 问卷选择最终交付格式：默认 MP4 视频，也可输出完整混合声轨的 MP3、WAV/FLAC、M4A/OGG 或明确配置编码器的其他格式
- 检查口述互相重叠、成片时长、音视频轨和媒体容器
- 提供转写落盘、稳定证据 ID、项目汇总/统一改时码和预绑定独立审校交接工具，减少代理手工拼 JSON 与哈希
- 长片每完成一段即进行“当前段完整审查 + 与此前已接受状态连续性对照”，通过后才允许开始下一段

## 环境要求

- 支持技能的 Codex
- Python 3.10 或更高版本
- `PATH` 中可用的 FFmpeg 和 FFprobe，用于媒体处理和成片检查
- 一个自然语音合成服务；工作流会推荐微软自然神经语音，但并不强制绑定某个供应商
- 可选的语音转写、镜头检测和视频分析工具，具体取决于制作环境
- 如启用 pyannote 说话人分离：需要 Hugging Face 只读令牌，并由该账户接受 Community-1 模型的访问条件

技能提供了一份非强制的[推荐工具链](references/recommended-tools.md)，包括 FFmpeg/FFprobe、Faster-Whisper、FFmpeg 镜头检测或 PySceneDetect、多模态视觉模型，以及 Microsoft Edge TTS。只要能够满足同样的时间戳、质量和验证要求，也可以换用其他本地、云端、商业或开源工具。

运行 `python -m pip install -r requirements-local.txt` 可安装经过测试的完整 Python 工具链，其中包括 Edge TTS、本地 VAD、可选的说话人分离/对齐后端，以及技能验证器所需的 YAML 依赖。FFmpeg 和 FFprobe 仍需单独安装并加入 `PATH`。

## 安装

### 让 Codex 自动安装

在 Codex 中输入：

```text
使用 $skill-installer 安装下面 GitHub 仓库中的技能，
并将技能命名为 film-audio-description：
https://github.com/wangru2025/film-audio-description-skill
```

安装后的技能会在下一轮对话中可用。

### 直接使用 Codex 自带的安装器

macOS 或 Linux：

```bash
python ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py \
  --repo wangru2025/film-audio-description-skill \
  --path . \
  --name film-audio-description
```

Windows PowerShell：

```powershell
python "$env:USERPROFILE\.codex\skills\.system\skill-installer\scripts\install-skill-from-github.py" `
  --repo wangru2025/film-audio-description-skill `
  --path . `
  --name film-audio-description
```

为了避免意外覆盖，本安装器在目标目录已经存在时会停止。如果确实需要替换旧版本，请先自行备份、重命名或移除原来的 `film-audio-description` 技能目录。

### 手动安装

将仓库克隆到 Codex 技能目录：

```bash
git clone https://github.com/wangru2025/film-audio-description-skill.git \
  ~/.codex/skills/film-audio-description
```

Windows PowerShell：

```powershell
git clone https://github.com/wangru2025/film-audio-description-skill.git `
  "$env:USERPROFILE\.codex\skills\film-audio-description"
```

安装后请重启 Codex，或开始新一轮对话。

## 使用

显式调用技能：

```text
使用 $film-audio-description 为 D:\movie\电影.mp4 制作口述影像。
```

标准流程如下：

1. 检查影片时长、音频、视频和字幕轨。
2. 发起简短问卷，并为每项选择提供推荐值。
3. 先建立覆盖全片的场景表。超过短片上限的作品通常按场景分析 8–15 分钟的小段；30 分钟以内可保留一个覆盖整片的正式分析段，不为满足时长检查机械拆分或重绑编号。
4. 默认交付标准 SRT 审稿件以及证据/疑问映射；用户明确跳过审稿时记录流程覆盖。
5. 默认等待修改和批准；存在明确覆盖时继续后续制作，不重复追问。
6. 合成自然语音和独立母带，使用技能自带混音器成片，测量信号，完成真实听审（或记录绑定成片哈希的明确豁免），再验证输出。

## 重要制作规则

- 默认要求审稿和批准；用户明确要求跳过部分或全部审稿/确认时，以用户指令为准，记录流程覆盖并绑定当前脚本哈希后继续。
- 批准记录同时绑定用户看到的 SRT 和对应机器 cue 文件的哈希。
- 任何增加、删除或改变句意的修改都会使旧批准或绑定到旧哈希的豁免失效；持续有效的用户覆盖可以按原范围重新绑定，不必重复询问。
- 两条口述语音之间不得互相重叠。
- 常规口述必须关联具体画面观察和证据时间点；对白、转写、剧情简介和模型常识不能代替画面证据。
- 每个审稿批次交付前及真实 TTS 计时后，运行 `scripts/audit_density.py`、`scripts/audit_narration_overlap.py` 和 `scripts/audit_project.py`。
- 只有口述实际发声时，才能平滑、轻度压低影片原声。
- 没有口述时，无论原片中是对白、音乐、环境声、音效还是静音，原声增益都必须保持为 `1.0`。
- 成片先写入临时目标，检查成功后才成为正式输出文件。
- 用户应确保自己拥有处理和传播片源所需的权利或授权。

## 项目内容

- `SKILL.md`：技能入口和核心制作流程
- `references/`：问卷、写作规范、长片协作、项目格式和质量控制规则
- `scripts/init_project.py`：初始化标准口述影像项目
- `scripts/audit_cues.py`：审计口述时间线和语速
- `scripts/audit_project.py`：检查画面证据、场景覆盖、对白复述、连续性状态和长片质量漂移
- `scripts/build_candidate_slots.py`：生成带对白保护边界的候选口述时段
- `scripts/build_speech_presence.py`：合并对白、transcript、VAD 和对白字幕，生成统一语音占用时间线
- `scripts/plan_density.py` / `scripts/audit_density.py`：生成并审计场景级密度计划
- `scripts/audit_narration_overlap.py`：在稿件阶段和真实 TTS 阶段分类、审计对白交集
- `scripts/import_subtitle_events.py`：导入并关联外语/方言对白的中文字幕事件
- `scripts/record_workflow_override.py`：记录用户对审稿、暂停、批准或其他技能默认门禁的明确覆盖
- `scripts/prepare_density_review.py` / `scripts/accept_density_review.py` / `scripts/audit_density_review.py`：生成预绑定审校请求/模板，原子验收子代理提交并审计逐场景及全片分布
- `scripts/transcribe_media.py`：增量落盘 Faster-Whisper 转写，避免终端输出截断后重复转写
- `scripts/assemble_project.py`：机械汇总分段 cue、证据索引和源片哈希
- `scripts/retime_cue.py`：同步调整合并稿、分段稿、渲染稿和 SRT 时码
- `scripts/record_title_omission.py`：绑定当前脚本/SRT 哈希记录片头片尾省略批准
- `scripts/prepare_incremental_segment_review.py` / `scripts/accept_incremental_segment_review.py` / `scripts/audit_incremental_segment_review.py`：长片逐段累积独立审校与下一段启动门禁
- `scripts/synthesize_narration.py` / `scripts/build_narration_master.py`：合成并建立独立口述母带
- `scripts/mix_audio_description.py`：只在口述实际发声区间轻度压低原声并生成最终混音
- `scripts/measure_mix_audio.py` / `scripts/automated_listening_review.py`：生成信号测量证据；自动分析不能冒充人工听审
- `scripts/build_final_report.py`：汇总混音、测量、听审和容器验证证据
- `scripts/verify_output.py`：检查成片时长、音视频轨和容器

## 许可证

MIT，详见 [LICENSE](LICENSE)。

当前版本：`v0.8.0`。
