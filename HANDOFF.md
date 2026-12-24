# 交接文档 · 易经项目（换电脑继续做）

> 写于 2026-12-24。给「另一台电脑」上的 AI 助手看：读到这份就知道做到哪、接下来干什么。
> 仓库：https://github.com/2570277866-wq/yijing （分支 master，最新提交 b03a860）

---

## 〇、先做这三件事（在新电脑上）

```bash
# 1. 克隆
git clone https://github.com/2570277866-wq/yijing.git
cd yijing

# 2. 装依赖（只需一个第三方库）
pip install lunar_python

# 3. 起本地后端
python service/server.py
# 浏览器开 http://127.0.0.1:8000/  → 能看到审核后台
```

⚠️ **依赖**：Python 3 + `lunar_python`（排盘用）。别的都是标准库。
⚠️ **不要**把 `00_raw/`、`03_index/*.pkl`、`data/orders.json` 当缺失——它们被 `.gitignore` 排除了，本来就没推：
- `00_raw/`（7.5GB 原始 PDF）：在**旧电脑**上，新电脑没有也**不影响主流程**（引擎不需要它）
- `data/orders.json`（订单数据）：含客户出生信息，故意没推。新电脑起来是空的，正常
- `03_index/bm25.pkl`、`chunks.jsonl`：索引缓存，可由 `01_normalized/` 重建

---

## 一、项目是什么

一套**八字/紫微命理引擎 + 审核后台 + 微信小程序**：

| 模块 | 路径 | 说明 |
|---|---|---|
| 排盘引擎 | `04_engine/` | 四柱八字、紫微飞星、奇门、斗首择日等 |
| 断事规则库 | `02_rules/` | 取用神、断法权重、四十九宫断语、斗首择日表等（yaml/md） |
| 归一化资料 | `01_normalized/` | 150 节笔记等（53MB，已推） |
| 后端服务 | `service/` | Flask-free 自写 HTTP 服务：订单、排盘、推理、审核、支付、通知 |
| 小程序 | `miniprogram/` | 5 个页面（index/form/pay/result/about） |
| 工具脚本 | `tools/` | OCR、索引构建等 |
| 部署包 | `deploy/` | 一份给云端的精简拷贝（5.9MB） |

**主流程**：客户填出生信息 → 排盘 → 规则推导初稿 → 人工审核 → 定稿 → 客户凭查询码看报告。

---

## 二、做到哪了（进度）

### ✅ 已完成

| 项 | 状态 |
|---|---|
| 本地后端（排盘+推理+审核+支付模拟+通知） | ✅ 跑通，`service/server.py` |
| 客户网页端（下单/支付/结果页） | ✅ 跑通 |
| 小程序 5 页（文案中性化，无敏感词） | ✅ 模拟器完整跑通 |
| 云端后端 | ✅ 部署在 `https://shengchen-reference.app.workbuddy.host`（带 sharecode `C47SBCNIOW`） |
| 小程序绑定 | ✅ 已绑成**试用版**（12/31 到期） |
| 开发者工具 | ✅ 已装在本机 `C:\Program Files (x86)\Tencent\微信web开发者工具`，已登录 |
| 代码已推 GitHub | ✅ `b03a860` |
| 斗首择日引擎 | ✅ `04_engine/zeri/doushou.py`（新写的） |
| 命理批盘能力 | ✅ 如 `output/批盘_1975-12-29_男.md`、`output/择日_1975盘_坐子山_近30天.md` |

### ❌ 卡住 / 未完成

| 项 | 问题 | 下一步 |
|---|---|---|
| **小程序真机「网络连接失败」** | 云端域名 `workbuddy.host` **没有 ICP 备案**，加不进小程序后台的「服务器域名」，真机请求被微信拦 | 走 **A 方案**：买域名 + 腾讯云服务器 + 备案（1-2周） |
| **云服务数据库未开** | 两次确认弹窗被关；数据无法云端持久化 | 可改走腾讯云，或再开 |
| **微信审核未提** | 需要先配好服务器域名（否则审核员也会「网络不可用」） | 域名备案后再提审 |
| **隐私保护指引** | mp 后台还没填（用户说“不急”） | 填表模板在 `docs/` 或对话里 |

### ⏰ 时间紧

**试用版 12/31 到期，到期自动注销**（还剩 7 天）。要么提前转正式，要么准备重新绑定。

---

## 三、立即能用的命令

```bash
# 起本地后端（审核后台 + 客户下单页）
python service/server.py
# → http://127.0.0.1:8000/         审核后台
# → http://127.0.0.1:8000/client   客户下单页

# 排一个盘
python -c "
import sys; sys.path.insert(0,'service')
from paipan_service import paipan_all
r = paipan_all(1975,12,29,6,0,'男',111.2,False)
print(r['bazi']['pillars'])
"

# 斗首择日
python 04_engine/zeri/doushou.py

# 生成初稿
python -c "
import sys; sys.path.insert(0,'service')
from draft_service import generate_draft
from rule_index import build_index
d = generate_draft({'year':1975,'month':12,'day':29,'hour':6,'minute':0,'gender':'男','longitude':111.2,'use_true_solar':False}, build_index())
print(d['wangsai']['verdict'])
"
```

---

## 四、换电脑后要接上的"状态"

新电脑**不会**自动有这些（在旧电脑上）：

1. **微信开发者工具**：要重新装（`https://developers.weixin.qq.com/miniprogram/dev/devtools/download.html`），用绑定小程序的微信扫码登录
2. **小程序 AppID**：`wxe0245e1e910a6165`（在 `miniprogram/project.config.json` 里）
3. **云端后端 sharecode**：`C47SBCNIOW`（在 `miniprogram/app.js` 里）
4. **GitHub 推送**：需要新配 token（旧的已被要求吊销）
5. **`data/orders.json`**（旧订单数据）：若需要，从旧电脑拷过来；新电脑从零开始也行

---

## 五、体系铁律（别搞混）

- **断命**：只用**石岂彰**——四柱八字（定吉凶方向）+ 紫微飞星（定落点量级），**不用三合**
- **星斗风水（万和）** 与 **奇门锁单宫（于城道）** 不同源，**禁止混用**
- 旺衰以**通根为主**（27节），用神用**病药法**（本气优先）
- 详细判据见 `02_rules/mingli/取用神操作细则.md`、`03_index/门派精华知识库.md`

---

## 六、接下来做什么（按优先级）

1. **走域名备案（A 方案）**：买域名 → 买腾讯云轻量服务器 → 部署 `deploy/` → ICP 备案 → 配 HTTPS → 在小程序后台加「服务器域名」→ 改 `miniprogram/app.js` 的 baseUrl → 真机验证
2. **提审**：备案后提交审核（大概率被拒——微信《常见拒绝情形》3.2.4 明文禁「算命/测试类」内容）
3. **备选**：若过不了审 → 转 H5 + 私域，不受小程序审核约束
4. **云服务**：可开（弹窗确认），或改用腾讯云持久化

---

> 若需要更细的历史，见 `.workbuddy/memory/` 的日志（如果带过来了的话）。
