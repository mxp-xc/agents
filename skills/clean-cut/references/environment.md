# 本机与服务器环境

`clean-cut` 准则在卸载软件、下线服务、撤销配置时的落点。

## 做法

- 先停进程和服务，再删除程序、配置、缓存、日志、自启动项、系统登记和 shell 引用。
- 软件自身的配置、工作区和安装包默认删除。
- 修改共享配置（如 Caddyfile、MCP 配置）前可以临时备份，校验通过后删除备份。
- 复查时验证共享这些配置或依赖的使用方仍正常，例如各客户端的 MCP 列表、反代配置校验、同机其他服务的健康检查。需要重启才会消失的内存登记，写明原因。

## 残留位置

用标识（应用名、bundle id、命令名、包名、服务名、端口、域名、路径）在下列位置检索。命中项仅属目标时删除；嵌套在共享配置中的目标条目编辑移除；属共享依赖且无法剥离时保持原样并写明原因；无法确认归属或是否仍被引用时记入存疑清单并附排查依据。

### macOS

- 应用与安装：`/Applications`、`~/Applications`、`~/Downloads` 里的安装包与 DMG；包管理器安装的命令（`brew`、`npm -g`、`pipx`、`uv tool`、`cargo install`），root 拥有的全局安装目录需要 sudo。
- 用户数据：`~/Library/` 下的 `Application Support`、`Preferences`、`Caches`、`Containers`、`Group Containers`、`HTTPStorages`、`WebKit`、`Logs`、`Saved Application State`；`~/.<name>`、`~/.config/<name>`、`~/.local/{bin,share,state}/<name>`。
- 自启动与后台：`~/Library/LaunchAgents`、`/Library/LaunchAgents`、`/Library/LaunchDaemons`、`/Library/PrivilegedHelperTools`；`launchctl print-disabled` 里的启用/禁用覆盖记录；“登录项与扩展”里的后台项目（`sfltool dumpbtm` 查看）。
- 系统扩展与信任：网络扩展和系统扩展（`systemextensionsctl list`）、钥匙串里安装的证书及信任设置、隐私权限（`tccutil reset <service> <bundle id>`）。
- 输入法：`/Library/Input Methods`、`~/Library/Input Methods`，以及 `com.apple.HIToolbox.plist` 的 `AppleEnabledInputSources` 和 `AppleInputSourceHistory`。
- Shell：`~/.zshrc`、`~/.zprofile`、`~/.bashrc` 里的 `PATH`、别名、`source` 行，以及补全文件。
- Agent 与工具配置：每个客户端的 MCP 配置和技能副本（Claude、Codex、Cursor、OpenCode 的 `opencode.jsonc`、Antigravity、Magpie 等）；agent 宿主保存的工作区或仓库关联（如 T3 Code 的本地数据库）。

### Linux 服务器

- 进程与服务：systemd unit 与 timer、`/etc/<name>.env` 一类环境文件、`crontab`、监听端口。
- 容器：容器、镜像、卷、网络、compose 目录。
- 反代与证书：Caddy 或 nginx 的站点块、对应证书、DNS 记录。
- 数据：专用数据库与角色、Redis 键前缀、数据目录。
- 用户环境：rc 文件里的 `PATH`，`~/.config`、`~/.local`、`~/.cache`、`/tmp` 下的同名目录，防火墙或安全组放行的端口。
