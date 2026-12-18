# DevFlow

DevFlow 是用于需求访谈、开发协作和交付审查的个人 Codex 插件。
市场名称为 `devflow`，插件标识为 `dev@devflow`。输入 `$dev` 或 `$devflow` 可查找入口。

- [市场清单](.agents/plugins/marketplace.json)和[插件版本](plugins/dev/.codex-plugin/plugin.json)
- [总入口与使用方式](plugins/dev/skills/dev/SKILL.md)
- [需求说明](SPEC.md)和[设计说明](DESIGN.md)

## 仓库范围

仓库收录插件源文件和[内置默认配置](plugins/dev/skills/dev/references/defaults.json)。
个人默认配置、登录凭据、聊天记录、日志、任务授权和安装缓存仅留在各自设备，不进入仓库。

根目录的 `.gitignore` 只放行当前的源码和文档路径。新增文件类型或目录时，请先核对内容，再调整清单。
