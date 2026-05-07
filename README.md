# 少年AI特工队 - 后端 API

网页版科技风塔防教育游戏后端服务。

## 技术栈

- Python 3.10+
- FastAPI
- SQLite
- 豆包大模型 API (火山引擎)

## 快速启动

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量（可选，也可直接修改 main.py 中的 DOUBAO_API_KEY）
export DOUBAO_API_KEY="your-api-key"

# 3. 启动服务
cd ~/AI_Agent_Project/backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## API 文档

启动后访问：http://127.0.0.1:8000/docs

## 核心 API 列表

### 用户与进度
- `POST /register` - 用户注册
- `GET /progress?user_id=xxx` - 查询进度
- `POST /save_progress` - 保存关卡进度（自动解锁下一关 + 更新排行榜）

### 关卡与战斗
- `GET /get_level_config/{level_id}` - 获取关卡配置（0-18关）
- `GET /get_all_level_configs` - 获取全部关卡配置
- `POST /endless_mode` - 无尽模式波次生成

### 教学与AI
- `POST /ask_ai` - 阿尔法喵AI辅导（调豆包API）
- `POST /score_prompt` - Prompt评分（本地规则 + 豆包优化建议）

### 成就与社交
- `GET /leaderboard?limit=50` - 全局排行榜
- `GET /my_rank?user_id=xxx` - 个人排名

### Agent发布
- `POST /submit_agent` - 提交Agent作品（生成证书 + 二维码）
- `GET /agent_submissions?user_id=xxx` - 查询提交记录

### 管理员后台
- `GET /admin/users` - 用户列表
- `GET /admin/level_stats` - 关卡通过率统计
- `GET /admin/export?format=json` - 导出数据（支持json/csv）

## 数据库

SQLite 自动创建，路径：`~/AI_Agent_Project/backend/data/game.db`

包含表：
- `users` - 用户信息
- `progress` - 关卡进度
- `prompt_scores` - Prompt评分记录
- `agent_submissions` - Agent提交记录
- `leaderboard` - 排行榜
- `achievements` - 成就系统

## 关卡结构

- **主线**：0-15关（教学 + 3章战役）
- **特别训练**：16-18关（节能模式 / 黑盒模式 / 异构网络）
- **无尽模式**：无限波次，难度递增

## 场景机制

| 场景类型 | 说明 | 出现关卡 |
|:---|:---|:---|
| `standard` | 标准战场 | 0-2, 4-6, 9, 11-13 |
| `energy_save` | 算力点恢复降低80% | 3, 8, 16 |
| `black_box` | 敌人进场前5秒被遮挡 | 7, 10, 17 |
| `cross_layer` | 战场分上下两层 | 14, 15, 18 |

## 部署

### Vercel（推荐前端）

```bash
# 安装 vercel CLI
npm i -g vercel

# 部署
vercel --prod
```

### Render（推荐后端）

1. 推送代码到 GitHub
2. 在 Render 创建 Web Service
3. 设置 Build Command: `pip install -r requirements.txt`
4. 设置 Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

## 开发团队

- 产品经理：首席架构师
- 后端开发：Kimi
- 课程设计：Gemini
- 前端外包：待确定

## 版本历史

- v1.0 - 基础API（注册/进度/ask_ai）
- v1.1 - 新增4个API（save_progress/score_prompt/get_level_config/submit_agent）
- v1.2 - 新增场景机制/特别训练/无尽模式/排行榜/管理员后台
