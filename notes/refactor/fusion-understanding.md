# Fusion v2.3.40 · 逐行理解账本

源文件：`apps\负荷曲线批量生成工具 Pro 融合版 (v2.3).py` · 行数 9533

> 格式：`| start-end | symbol | 理解 |`。check_coverage.py 校验区间并集 == 1..N（100%）。

| range | symbol | 理解 |
|---|---|---|
| 1-66 | module-level | imports / 常量 / 注释（待补） |
| 67-80 | def _app_dir | 程序所在目录——与当前工作目录无关。 |
| 81-90 | module-level | imports / 常量 / 注释（待补） |
| 91-108 | def _asset_path | 定位随程序分发的资源（图标等）。 |
| 109-110 | module-level | imports / 常量 / 注释（待补） |
| 111-117 | def _app_icon | 全局应用图标（窗口左上角 + 任务栏都取它）。 |
| 118-216 | module-level | imports / 常量 / 注释（待补） |
| 217-282 | def _check_and_install_dependencies | 检查可选依赖，缺失时尝试自动安装（仅在交互式终端下询问，GUI环境跳过） |
| 283-293 | module-level | imports / 常量 / 注释（待补） |
| 294-297 | def _is_supported_file | v2.3.4fix(J6): 原 Fusion 没有这个函数，_on_files_dropped 不过滤类型， |
| 298-299 | module-level | imports / 常量 / 注释（待补） |
| 300-321 | def _parse_month_num | 从分组月份标识提取 1..12 的月份号；无法识别返回 None。 |
| 322-607 | module-level | imports / 常量 / 注释（待补） |
| 608-647 | class HelpIcon | 小圆形问号：悬停出简述，点击出完整说明。 |
| 648-649 | module-level | imports / 常量 / 注释（待补） |
| 650-654 | def make_help_icon | 工厂函数：给一个 help key，返回可直接 addWidget 的问号图标。 |
| 655-775 | module-level | imports / 常量 / 注释（待补） |
| 776-787 | class ProcessingSignals | (class) |
| 788-789 | module-level | imports / 常量 / 注释（待补） |
| 790-860 | def _dialog_handshake | v2.3.5fix(K4): 保证对话框处理器无论成败都回复一次。 |
| 861-863 | module-level | imports / 常量 / 注释（待补） |
| 864-888 | class ColumnRefreshTask | (class) |
| 889-889 | module-level | imports / 常量 / 注释（待补） |
| 890-917 | class ThreadSafeCache | (class) |
| 918-941 | module-level | imports / 常量 / 注释（待补） |
| 942-995 | class PeriodEditDialog | 时段编辑对话框 |
| 996-997 | module-level | imports / 常量 / 注释（待补） |
| 998-1408 | class GroupPeriodEditDialog | 策略组编辑对话框 |
| 1409-1410 | module-level | imports / 常量 / 注释（待补） |
| 1411-1532 | class ProvinceStrategyEditDialog | 省份策略编辑对话框 |
| 1533-1534 | module-level | imports / 常量 / 注释（待补） |
| 1535-1676 | class ChargeDischargeManagerDialog | 充放策略管理对话框（重构为省份树） |
| 1677-1679 | module-level | imports / 常量 / 注释（待补） |
| 1680-2492 | class MappingDialog | (class) |
| 2493-2498 | module-level | imports / 常量 / 注释（待补） |
| 2499-2697 | class _GroupTreeController | 管理左侧分组树形控件与勾选状态，发射导航和选择变化信号 |
| 2698-2699 | module-level | imports / 常量 / 注释（待补） |
| 2700-2790 | class _PerGroupSettings | 管理分组级倍率与容量自定义值，以及资产级容量字典 |
| 2791-2792 | module-level | imports / 常量 / 注释（待补） |
| 2793-2869 | class PreviewRenderTask | (class) |
| 2870-2870 | module-level | imports / 常量 / 注释（待补） |
| 2871-3017 | class _PreviewRenderScheduler | 管理异步渲染队列、缓存与参数指纹，并负责渲染任务的生命周期 |
| 3018-3021 | module-level | imports / 常量 / 注释（待补） |
| 3022-3070 | def _sanitize_template_settings | 把模板里的字段规范成界面控件能接的类型。 |
| 3071-3072 | module-level | imports / 常量 / 注释（待补） |
| 3073-4674 | class PreviewDialog | (class) |
| 4675-4678 | module-level | imports / 常量 / 注释（待补） |
| 4679-4758 | class PVFeedbackDialog | 光伏返送详情对话框：支持按月份查看每日光伏返送统计 |
| 4759-4760 | module-level | imports / 常量 / 注释（待补） |
| 4761-4868 | class ProfessionalModeDialog | 专业模式选择对话框，适配新策略结构 |
| 4869-4869 | module-level | imports / 常量 / 注释（待补） |
| 4870-5106 | class SimulationConfigDialog | 负荷模拟配置对话框（增强版） |
| 5107-5107 | module-level | imports / 常量 / 注释（待补） |
| 5108-6683 | class ProfessionalWindow | 专业分析窗口（增强版：年份自适应、统一分辨率、负荷模拟优化、容量规划模式选择） |
| 6684-6688 | module-level | imports / 常量 / 注释（待补） |
| 6689-6704 | class _ManagedProcessPool | (class) |
| 6705-6706 | module-level | imports / 常量 / 注释（待补） |
| 6707-6773 | def _execute_plot_tasks | (function) |
| 6774-6776 | module-level | imports / 常量 / 注释（待补） |
| 6777-7280 | class ExportConfirmDialog | (class) |
| 7281-7283 | module-level | imports / 常量 / 注释（待补） |
| 7284-7775 | class ProcessingThread | (class) |
| 7776-7780 | module-level | imports / 常量 / 注释（待补） |
| 7781-7795 | def _is_elevated | 当前进程是否以管理员权限运行。 |
| 7796-7797 | module-level | imports / 常量 / 注释（待补） |
| 7798-7819 | def _relaunch_as_normal | 以普通权限重新启动自己。成功返回 True。 |
| 7820-7821 | module-level | imports / 常量 / 注释（待补） |
| 7822-7824 | def _uipi_blocks_drop | 当前环境是否会被 UIPI 拦掉拖放（即：以管理员运行且平台是 Windows）。 |
| 7825-7826 | module-level | imports / 常量 / 注释（待补） |
| 7827-7858 | def build_light_palette | 显式浅色调色板——不看系统脸色。 |
| 7859-7860 | module-level | imports / 常量 / 注释（待补） |
| 7861-7888 | def build_dark_palette | 深色调色板。补了禁用态与中亮阶——原来没设，深灰底上的 |
| 7889-7890 | module-level | imports / 常量 / 注释（待补） |
| 7891-7999 | def apply_global_stylesheet | (function) |
| 8000-8001 | module-level | imports / 常量 / 注释（待补） |
| 8002-8179 | class FileListWidget | (class) |
| 8180-8181 | module-level | imports / 常量 / 注释（待补） |
| 8182-8216 | class DropOverlay | 拖拽时的全窗口高亮浮层——**只做视觉提示，不接收任何事件**。 |
| 8217-8219 | module-level | imports / 常量 / 注释（待补） |
| 8220-9443 | class MainWindow | (class) |
| 9444-9446 | module-level | imports / 常量 / 注释（待补） |
| 9447-9529 | def main | (function) |
| 9530-9533 | module-level | imports / 常量 / 注释（待补） |
