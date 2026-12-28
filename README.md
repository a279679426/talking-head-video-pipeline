# 口播视频制作与交付

**简体中文** · [English](README.en.md) · [项目详情](https://a279679426.github.io/talking-head-video-pipeline.html)

## 口播视频剪到一半，怎么从上次制作步骤继续？

从原片、粗剪或已有字幕开始，记录每一步的素材、风格选择与验收结果，中断后可以从项目状态继续制作。

```mermaid
flowchart LR
  A["素材清点"] --> B["字幕与剪辑"] --> C["关键帧审核"] --> D["动态预览"] --> E["交付检查"]
```

## 快速开始

先用 Bash 和 Python 3 检查环境。准备安装到 Codex 时，在仓库根目录执行 `bash install.sh --codex`，随后打开新会话。

```sh
bash scripts/doctor.sh
```

在素材目录中提出「我已经有粗剪和字幕。先核对时长，给我一段带重点标注的短预览，确认后再做全片」。检查模板中的状态与质量报告。

## 使用说明

粗剪、转写和渲染依赖所选工具及本机环境。保留原文件，先验证预览。移除 Codex 安装可运行 `bash uninstall.sh --codex`。 MIT 许可覆盖仓库自有代码。GSAP 与可选的 Remotion 等组件适用各自许可。

## 相关文件

[SKILL.md](SKILL.md) · [templates/state.template.json](templates/state.template.json) · [templates/QA_REPORT.template.md](templates/QA_REPORT.template.md) · [references/quality-gates.md](references/quality-gates.md) · [许可证](LICENSE) · [详细使用说明](GUIDE.zh-CN.md)
