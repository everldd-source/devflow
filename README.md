# DevFlow

DevFlow 是用于需求访谈、开发协作和交付审查的个人 Codex 插件。
市场名称为 `devflow`，插件标识为 `dev@devflow`。输入 `$dev` 或 `$devflow` 可查找入口。

- [市场清单](.agents/plugins/marketplace.json)和[插件版本](plugins/dev/.codex-plugin/plugin.json)
- [总入口与使用方式](plugins/dev/skills/dev/SKILL.md)
- [需求说明](SPEC.md)和[设计说明](DESIGN.md)

## 设备配置模板

三份模板各自独立，按设备选一份，不要叠加。下表以设备尚无个人默认配置为前提。

| 设备 | 协作与节奏 | 增量测试预选 | 自动返工、逐项编译、自动提交 | 文档同步 |
| --- | --- | --- | --- | --- |
| [开发机](profiles/dev.json) | MMD + Auto | 开 | 开 | 开 |
| [测试机](profiles/test.json) | Solo + Step | 开 | 关 | 开 |
| [目标试运行机](profiles/trial.json) | Solo + Step | 关 | 关 | 关 |

模板不会自动写入个人默认配置。明确要求应用时，仅合并所选模板列出的字段，保留其他个人偏好。测试预选不等于授权，测试和外发仍须按任务确认。

测试机和目标试运行机应由设备权限禁止远程推送。目标试运行机还应限制源码写入和外发。Solo、Step 及关闭自动提交都不能代替权限控制。若设备限制与项目强制要求冲突，暂停相关操作。

## 仓库范围

仓库收录插件源文件和[内置默认配置](plugins/dev/skills/dev/references/defaults.json)。
个人默认配置、登录凭据、聊天记录、日志、任务授权和安装缓存仅留在各自设备，不进入仓库。

根目录的 `.gitignore` 只放行当前的源码、模板和文档路径。新增文件类型或目录时，请先核对内容，再调整清单。
