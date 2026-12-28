# 离线 HTML 呈现规范与跨页契约

Step 4 主 Agent 规划页面契约及呈现子 Agent 生成 HTML 时读取本文件。

## 1. 分页规则

- 只有 1 个已展开的特性目录（单特性模式或单目录项目）：输出单页 `<target-repo>/docs/atlas/index.html`。
- 有多个已展开目录：输出 `<target-repo>/docs/atlas/index.html`（全景总览），外加每个顶层目录一页 `<target-repo>/docs/atlas/<dir-slug>.html`，页内用 `#<md-slug>` 锚点对应该目录下的各个 `.md` 流程文件。
- 未展开的待测绘模块只出现在 `index.html` 的待展开目录区，不放进侧栏主导航。

## 2. 跨页视觉与导航契约（落盘至 `sources/index.md`）

派发呈现子 Agent 前，主 Agent 先把本轮视觉与导航契约写入 `sources/index.md` frontmatter 的 `presentation:` 字段；增量运行先读取该字段保持跨页一致。页面清单有增删时，按更新后的契约重新生成全部页面。

```yaml
presentation:
  theme:
    bg: "#F8FAFC"
    surface: "#FFFFFF"
    border: "#E2E8F0"
    primary: "#0D9488"
    primary_dark: "#0F766E"
    warn: "#D97706"
    danger: "#DC2626"
    text: "#0F172A"
    muted: "#475569"
    font_sans: "system-ui, -apple-system, sans-serif"
    sidebar_width: "260px"
  pages:
    - file: index.html
      title: 全景总览
      anchors: [overview, architecture, data-foundation, gotchas, quickstart]
    - file: <dir-slug>.html
      title: <顶层目录中文名>
      anchors: [overview, <flow-a-slug>, <flow-b-slug>]
```

主 Agent 可按目标项目视觉特征微调 `theme` 色板，同一项目内的所有页面必须共用同一份 `presentation`。

## 3. 页面制作要求

- 自包含离线单文件：每个 `.html` 内联全部 CSS、原生 JS 和 SVG，不加载任何网络资源（外部字体、脚本、样式或 CDN）。
- 层级侧栏同构：侧栏宽度与配色严格按 `presentation.theme`，顶级菜单只列 `presentation.pages` 中的页面，当前页高亮，点击目录可折叠展开对应二级 `#<anchor>` 锚点，窄屏支持折叠收起。
- 主体版式与手写 SVG：页面主体版式按内容自定；架构拓扑、业务泳道、表 ER 与状态机使用手写内联 SVG 代码，不引入 Mermaid 等运行时渲染库；用短句卡片、对比表与 4 态徽章替代大段纯文本搬运。
- 若运行环境中已安装 `show-me` 技能，呈现子 Agent 可先读取其排版审美原则并与本节契约结合；未安装时直接按本节规则输出。

## 4. 落盘轻量检查与失败修复

不把已生成的 HTML 全文读入上下文。落盘后由主 Agent 或呈现子 Agent 运行以下只读命令验证每个页面：

```bash
# 1. 非空且闭合完整
wc -c docs/atlas/*.html
for f in docs/atlas/*.html; do
  tail -c 200 "$f" | grep -q '</html>' || echo "UNCLOSED: $f"
done

# 2. 抽查页内锚点与跨页相对 href（核对是否全部匹配 presentation.pages）
for f in docs/atlas/*.html; do
  echo "=== $f ==="
  grep -oE 'id="[^"]+"' "$f" | sort -u
  grep -oE 'href="(\./)?[a-zA-Z0-9._-]+\.html(#[a-zA-Z0-9_-]+)?"' "$f" | sort -u
done
```

校验失败时的修复路径：

- 仅缺少单个锚点、闭合标签或写错某条相对 `href`：用 `grep -n` 定位到具体行号，按行局部替换后重跑上述检查；
- 结构严重错乱、侧栏与契约不一致或断链较多：直接让对应页面的呈现子 Agent 按最新 `presentation` 契约重写该页。
