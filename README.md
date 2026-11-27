# office-documents

一个用于 Linux x86-64 的 Pi 插件。它让助手的 `bash` 直接找到 `docx`、`docx-render`、`soffice`，并提供四个可独立加载的技能。

| 技能 | 用途 |
| --- | --- |
| [docx-cli](skills/docx-cli/SKILL.md) | `.docx` 内容、表格、批注、修订和生成。整个技能目录逐字取自 [docx-cli v0.25.0](https://github.com/kklimuk/docx-cli/tree/e528738ed22d1294be7938d7614525b4a585fa56/skills/docx-cli)，包括原始引用和安装脚本；插件不执行上游安装脚本。 |
| [docx-render](skills/docx-render/SKILL.md) | 将文档生成分页图，打开本次返回的图片验版。 |
| [soffice](skills/soffice/SKILL.md) | 在独立工作区导出 PDF 或转换办公文件，验读本次生成的交付件。 |
| [office-workflow](skills/office-workflow/SKILL.md) | 插件安装、路径、字体和多阶段任务的选择、顺序及验收。 |

## 安装和核验

需要 Pi、Git 及已启用的 Git LFS。GitHub 限制普通 Git 对象的大小；仓库用 LFS 分发 **112,343,360 字节的原样可执行文件**，而不是压缩包、安装器或从第三方即时下载的程序。

```sh
git lfs version
# 如果当前 Git 环境从未启用 LFS，先运行 git lfs install
pi install git:github.com/outmost9271/pi-office-documents
```

重启 Pi 或执行 `/reload`。在**包的检出目录**中运行 `sha256sum -c SHA256SUMS`。如果克隆时跳过了 LFS，请先 `git lfs pull`；未取得可执行文件时，扩展报错，不悄悄调用系统上同名的程序。工作树的 `cli/docx` 就是最终 ELF 文件，不生成、不保留 `.gz` 或 `.zip`。Git LFS 自己可能在 `.git/lfs/objects/` 缓存未压缩对象；那不是运行时依赖。`pi remove git:github.com/outmost9271/pi-office-documents` 移除插件配置。

`PATH` 只在助手每次调用 `bash` 时注入，子进程继承；不改用户的终端启动文件，不覆盖 Pi 的 `bash` 工具实现。外部终端和用户的 `!` 命令不保证具有这个路径。插件增加一段任务路由提示：先静态检查陌生入口，按照实际动作加载技能，再执行。读取技能后会收到单独标识的插件提醒。对于确需执行的 `docx` 任务，`sh "$PI_OFFICE_DOCX_PREFLIGHT"` 在加载后统一检查本机版本、帮助、定位符、结构和所有已公布的子命令帮助。它不是另一个文档处理工具，不读写文档，不访问网络。路由提示和合规评估不是操作系统级沙箱，也不保证任何未来模型永远不漏读。

## 两个容器入口

`docx` 编辑内容不需要容器。预览、转换则需要同一台机器上的引擎和本地镜像。默认使用 Podman；选择 Docker 时在构建和使用时都设置：

```sh
export DOCX_CONTAINER_ENGINE=docker
./build-image  # 在包根目录执行；需联网获取构建依赖
```

引擎不会自动切换或在运行时拉取镜像。可用 `DOCX_RENDER_IMAGE` 覆盖标签（默认 `localhost/docx-render:0.25.0`），`ALPINE_MIRROR` 覆盖构建镜像源。`fonts/` 只用于自行放入有使用授权的字体，不随包分发商业字体。不要把秘密或无关材料放在容器绑定目录里。

- `docx-render`：输入的整个父目录只读挂载，输出目录单独读写。为每次任务选择新目录，读取返回的宿主机绝对路径。`--help` 是包装脚本帮助；`--upstream-help` 会启动容器。LibreOffice 的效果不能代替接收方 Word 实机验收。
- `soffice`：调用时的整个当前目录读写挂载到 `/work`。先进入只含本次材料的目录；输入和输出使用相对路径。包装器原样传参，连 `--help` 也需要镜像。即使退出码为零，仍需逐件核对文件存在、非空、能解析。

## 来源和测试

- `cli/docx`：[发行资源](https://github.com/kklimuk/docx-cli/releases/tag/v0.25.0)，摘要见 `SHA256SUMS`。许可、依赖署名和重建说明见 [vendor/docx](vendor/docx)。
- 两个容器包装器及镜像配方来自原有 [office-documents 技能](https://github.com/outmost9271/office-documents)。
- `tests/pi-smoke.py` 通过本地确定性模型替身驱动**真实 Pi 助手 bash**，无需在线模型或密钥。`tests/cli-smoke.sh` 使用真正的文档容器；不要把模拟引擎的行为评估当作此测试的替代。
- [技能评估方法](evals/README.md) 与 [评估报告](evals/REPORT.md)：四个技能独立评估，最终连续两轮各 20/20 用例通过；原始模型轨迹、工作副本、认证和字体不进入仓库。
