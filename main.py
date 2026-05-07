"""
少年AI特工队 - FastAPI 后端主文件
版本: v1.3
更新: 2026-05-07
- 模块三Gemini V1.1最终数值同步
- 19关完整配置（0-15主线 + 16-18特别训练）
"""

import sqlite3
import json
import uuid
import time
import hashlib
import random
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from fastapi import FastAPI, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
import httpx
import os

# ==================== 配置区 ====================
DOUBAO_API_KEY = os.environ.get("DOUBAO_API_KEY", "1a485450-XXXX-XXXX-XXXX-XXXXXXXXXXXX")
DOUBAO_ENDPOINT_ID = os.environ.get("DOUBAO_ENDPOINT_ID", "ep-20260507170404-q52zg")
DOUBAO_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DATABASE_PATH = os.path.expanduser("~/AI_Agent_Project/backend/data/game.db")

os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)

# ==================== FastAPI 实例 ====================
app = FastAPI(
    title="少年AI特工队后端",
    description="网页版科技风塔防教育游戏 API v1.3",
    version="1.3.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== 数据库初始化 ====================
def init_db():
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            nickname TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            camp_type TEXT DEFAULT 'offline'
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            level_id INTEGER NOT NULL,
            score INTEGER DEFAULT 0,
            stars INTEGER DEFAULT 0,
            completed BOOLEAN DEFAULT 0,
            prompt_history TEXT,
            played_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, level_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS prompt_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            level_id INTEGER NOT NULL,
            prompt_text TEXT NOT NULL,
            target_intent TEXT,
            constraints TEXT,
            score INTEGER,
            feedback TEXT,
            token_count INTEGER,
            breakdown TEXT,
            scored_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS agent_submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            agent_name TEXT NOT NULL,
            agent_config TEXT NOT NULL,
            coze_url TEXT,
            certificate_id TEXT UNIQUE,
            share_qr TEXT,
            status TEXT DEFAULT 'submitted',
            submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS leaderboard (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            total_score INTEGER DEFAULT 0,
            total_stars INTEGER DEFAULT 0,
            completed_levels INTEGER DEFAULT 0,
            endless_best_wave INTEGER DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS achievements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            achievement_id TEXT NOT NULL,
            unlocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, achievement_id)
        )
    """)

    conn.commit()
    conn.close()

init_db()

def get_db():
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

# ==================== Pydantic 模型 ====================
class RegisterRequest(BaseModel):
    username: str
    nickname: Optional[str] = None
    camp_type: Optional[str] = "offline"

class SaveProgressRequest(BaseModel):
    user_id: str
    level_id: int = Field(..., ge=0, le=18)
    score: int = Field(..., ge=0)
    stars: int = Field(..., ge=0, le=3)
    completed: bool = False
    prompt_history: Optional[List[str]] = []

class ScorePromptRequest(BaseModel):
    user_id: str
    level_id: int = Field(..., ge=1, le=18)
    prompt_text: str = Field(..., min_length=1, max_length=2000)
    target_intent: Optional[str] = "general"
    constraints: Optional[Dict[str, Any]] = {}

class SubmitAgentRequest(BaseModel):
    user_id: str
    agent_name: str = Field(..., min_length=1, max_length=50)
    agent_config: Dict[str, Any]
    coze_url: Optional[str] = None

class EndlessModeRequest(BaseModel):
    user_id: str
    current_wave: int = Field(..., ge=1)
    components_used: Optional[List[str]] = []

# ==================== 豆包 API 封装 ====================
async def call_doubao_chat(messages: List[Dict[str, str]], temperature: float = 0.7, max_tokens: int = 1024):
    url = f"{DOUBAO_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {DOUBAO_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": DOUBAO_ENDPOINT_ID,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except Exception as e:
            return f"[AI服务暂时不可用: {str(e)}]"

# ==================== 关卡配置数据 (模块三 Gemini V1.1 最终版) ====================
LEVEL_CONFIGS = {
    # ===== 主线 0-15关 =====
    0: {
        "level_id": 0,
        "level_name": "序章：新手教程已加载",
        "chapter": "教学",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：芜湖！欢迎接入无限奇点，未来的神级开发者！",
            "阿尔法喵：这里是智械之心总部，你的任务是清除BUG怪，守护深蓝网络。",
            "阿尔法喵：先试试拖拽这个【咒语工程师】到战场上，让它帮你过滤坏指令！"
        ],
        "unlock_components": ["prompt_engineer"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "复读鸡", "count": 3, "hp": 100, "speed": "slow"}], "interval": 0}
        ],
        "map_layout": "5x5_grid",
        "target_score": 300,
        "lesson": "AI是什么？初识LLM与Agent",
        "tips": "把组件拖到路径旁边，它们会自动攻击路过的BUG怪！",
        "initial_tokens": 150,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    1: {
        "level_id": 1,
        "level_name": "城市副本：外卖AI宕机事件",
        "chapter": "第一章",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：第一单来了！一个点餐AI被纠结吃什么外卖的无限循环搞宕机了。",
            "阿尔法喵：部署【咒语工程师】，给它一个明确指令：推荐3家附近评分4.5以上的川菜店！"
        ],
        "unlock_components": ["prompt_engineer", "filter_net"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "复读鸡", "count": 5, "hp": 100, "speed": "slow"}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "复读鸡", "count": 3, "hp": 100}, {"type": "模糊怪", "count": 2, "hp": 150}], "interval": 15}
        ],
        "map_layout": "5x7_grid",
        "target_score": 800,
        "lesson": "Prompt工程：明确意图 + 具体约束",
        "tips": "模糊怪害怕具体数字，给它明确的数量/价格/时间约束就能造成双倍伤害！",
        "initial_tokens": 150,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    2: {
        "level_id": 2,
        "level_name": "无人出租车迷路事件",
        "chapter": "第一章",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：有辆无人出租车被导航去我家这种模糊指令卡住了！",
            "阿尔法喵：用【过滤网】拦截模糊地址，再用【咒语工程师】补充具体门牌号！"
        ],
        "unlock_components": ["filter_net"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "模糊怪", "count": 4, "hp": 150}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "模糊怪", "count": 3, "hp": 150}, {"type": "矛盾体", "count": 2, "hp": 200}], "interval": 15}
        ],
        "map_layout": "5x7_grid",
        "target_score": 900,
        "lesson": "数据清洗：过滤模糊/矛盾输入",
        "tips": "矛盾体同时带有快和慢标签，需要【过滤网】先剥离矛盾属性！",
        "initial_tokens": 150,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    3: {
        "level_id": 3,
        "level_name": "超长Prompt大爆炸",
        "chapter": "第一章",
        "scene_type": "energy_save",
        "story_dialogue": [
            "阿尔法喵：不好！有人输入了一篇5000字的Prompt，系统要撑不住了！",
            "阿尔法喵：快部署【Token切割者】，把长文本切成合理的小块！",
            "阿尔法喵：注意！算力点恢复变慢了，这是Token紧缩模式，要学会精打细算！"
        ],
        "unlock_components": ["token_slicer"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "冗长蠕虫", "count": 3, "hp": 300, "speed": "slow"}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "冗长蠕虫", "count": 2, "hp": 300}, {"type": "复读鸡", "count": 5, "hp": 120}], "interval": 20}
        ],
        "map_layout": "5x7_grid",
        "target_score": 1000,
        "lesson": "Token限制：长文本分块与摘要",
        "tips": "冗长蠕虫血很厚，但移动慢，用【Token切割者】可以百分比削血！",
        "scene_mechanic": {
            "type": "energy_save",
            "description": "算力点自动恢复速度降低80%",
            "special_component": "energy_core",
            "special_component_desc": "节能核心：在Token紧缩模式下提供稳定的Token产出"
        },
        "initial_tokens": 100,
        "token_regen_rate": 10,
        "token_regen_interval": 10
    },
    4: {
        "level_id": 4,
        "level_name": "温度失控：创意AI暴走",
        "chapter": "第一章",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：一个创意写作AI Temperature调太高，开始胡言乱语生成外星语了！",
            "阿尔法喵：用【温控调节器】把随机性降下来，让输出回到人类可理解的范围！"
        ],
        "unlock_components": ["temp_regulator"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "混乱精灵", "count": 4, "hp": 180}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "混乱精灵", "count": 3, "hp": 180}, {"type": "矛盾体", "count": 3, "hp": 220}], "interval": 15}
        ],
        "map_layout": "5x7_grid",
        "target_score": 1100,
        "lesson": "Temperature参数：控制随机性",
        "tips": "混乱精灵会随机改变移动路径，【温控调节器】可以降低其闪避率！",
        "initial_tokens": 200,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    5: {
        "level_id": 5,
        "level_name": "第一章BOSS战：键盘侠史莱姆",
        "chapter": "第一章",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：警告！检测到精英级BUG怪——键盘侠史莱姆！",
            "阿尔法喵：它会喷射废话文学弹幕，你需要组合【过滤网】+【咒语工程师】进行防御！"
        ],
        "unlock_components": [],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "复读鸡", "count": 8, "hp": 120}, {"type": "模糊怪", "count": 4, "hp": 180}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "键盘侠史莱姆", "count": 1, "hp": 2000, "is_boss": True}], "interval": 25}
        ],
        "map_layout": "5x7_grid",
        "target_score": 1500,
        "lesson": "综合防御：多层过滤 + 精准Prompt",
        "tips": "BOSS战前记得把基础组件都升级到2级！",
        "initial_tokens": 200,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    6: {
        "level_id": 6,
        "level_name": "幻觉迷宫入口",
        "chapter": "第二章",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：进入第二章了！这里是意识迷宫，大模型开始出现幻觉...",
            "阿尔法喵：前方有伪装成我方组件的敌人，带上【侦测犬】识破它们！"
        ],
        "unlock_components": ["fact_checker"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "伪装怪", "count": 3, "hp": 250}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "伪装怪", "count": 2, "hp": 250}, {"type": "谜语人", "count": 2, "hp": 200}], "interval": 15}
        ],
        "map_layout": "6x8_grid",
        "target_score": 1200,
        "lesson": "AI幻觉：事实核查与验证",
        "tips": "伪装怪会模仿我方组件外观，只有【侦测犬】能打出真实伤害！",
        "initial_tokens": 200,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    7: {
        "level_id": 7,
        "level_name": "一本正经胡说八道",
        "chapter": "第二章",
        "scene_type": "black_box",
        "story_dialogue": [
            "阿尔法喵：大模型生成了秦始皇统一度量衡用的是iPhone这种幻觉内容！",
            "阿尔法喵：【破妄之眼】可以破除幻觉，让BUG怪现出原形！",
            "阿尔法喵：等等...前面被黑盒挡住了，看不清敌人是什么！部署【可解释性探针】！"
        ],
        "unlock_components": ["truth_seer"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "幻觉幽灵", "count": 4, "hp": 280}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "幻觉幽灵", "count": 3, "hp": 280}, {"type": "伪装怪", "count": 3, "hp": 250}], "interval": 20}
        ],
        "map_layout": "6x8_grid",
        "target_score": 1300,
        "lesson": "RAG检索：给AI装上知识库 + AI可解释性",
        "tips": "幻觉幽灵免疫纯Prompt攻击，必须用【破妄之眼】的RAG检索能力！",
        "scene_mechanic": {
            "type": "black_box",
            "description": "敌人进场前5秒被黑盒遮挡，无法看到敌人类型",
            "special_component": "xai_probe",
            "special_component_desc": "可解释性探针：照亮黑盒区域，提前显示敌人类型"
        },
        "initial_tokens": 200,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    8: {
        "level_id": 8,
        "level_name": "数据瀑布：信息过载",
        "chapter": "第二章",
        "scene_type": "energy_save",
        "story_dialogue": [
            "阿尔法喵：数据瀑布来了！海量信息冲击导致AI注意力涣散...",
            "阿尔法喵：部署【注意力聚焦器】，帮AI锁定关键信息！",
            "阿尔法喵：又是Token紧缩！算力不够用了，记得放【节能核心】！"
        ],
        "unlock_components": ["attention_focus"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "信息洪流", "count": 5, "hp": 200, "speed": "fast"}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "信息洪流", "count": 4, "hp": 200}, {"type": "冗长蠕虫", "count": 2, "hp": 350}], "interval": 20}
        ],
        "map_layout": "6x8_grid",
        "target_score": 1400,
        "lesson": "注意力机制：聚焦关键信息 + Token优化",
        "tips": "信息洪流速度极快，但血量低，用范围攻击组件效果更好！",
        "scene_mechanic": {
            "type": "energy_save",
            "description": "算力点自动恢复速度降低80%",
            "special_component": "energy_core",
            "special_component_desc": "节能核心：在Token紧缩模式下提供稳定的Token产出"
        },
        "initial_tokens": 150,
        "token_regen_rate": 10,
        "token_regen_interval": 10
    },
    9: {
        "level_id": 9,
        "level_name": "多模态混乱：图文不匹配",
        "chapter": "第二章",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：AI把猫的图片识别成了狗，多模态对齐出错了！",
            "阿尔法喵：【对齐校准仪】可以修复图文匹配关系！"
        ],
        "unlock_components": ["align_calibrator"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "错配兽", "count": 4, "hp": 260}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "错配兽", "count": 3, "hp": 260}, {"type": "幻觉幽灵", "count": 3, "hp": 280}], "interval": 15}
        ],
        "map_layout": "6x8_grid",
        "target_score": 1500,
        "lesson": "多模态：图文对齐与理解",
        "tips": "错配兽会切换抗性，需要【对齐校准仪】锁定其真实属性！",
        "initial_tokens": 200,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    10: {
        "level_id": 10,
        "level_name": "第二章BOSS：谜语人领主",
        "chapter": "第二章",
        "scene_type": "black_box",
        "story_dialogue": [
            "阿尔法喵：精英BOSS出现！谜语人领主会释放降智光环，让我方组件暂时失效！",
            "阿尔法喵：组合【破妄之眼】+【侦测犬】，构建事实核查防线！",
            "阿尔法喵：黑盒又来了！看不清BOSS的行动模式，快用探针！"
        ],
        "unlock_components": [],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "谜语人", "count": 6, "hp": 220}, {"type": "伪装怪", "count": 4, "hp": 280}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "谜语人领主", "count": 1, "hp": 3500, "is_boss": True}], "interval": 30}
        ],
        "map_layout": "6x8_grid",
        "target_score": 2000,
        "lesson": "综合：幻觉识别 + 事实核查 + 多模态验证 + XAI",
        "tips": "BOSS的降智光环会让组件休眠5秒，记得预留备用防线！",
        "scene_mechanic": {
            "type": "black_box",
            "description": "敌人进场前5秒被黑盒遮挡",
            "special_component": "xai_probe",
            "special_component_desc": "可解释性探针：照亮黑盒区域，提前显示敌人类型"
        },
        "initial_tokens": 250,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    11: {
        "level_id": 11,
        "level_name": "工具调用：API风暴",
        "chapter": "第三章",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：进入终章！Agent需要调用外部工具了，但API调用乱成了一锅粥...",
            "阿尔法喵：【工具调度器】可以统一管理API调用顺序！"
        ],
        "unlock_components": ["tool_scheduler"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "API乱流", "count": 4, "hp": 300}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "API乱流", "count": 3, "hp": 300}, {"type": "循环依赖", "count": 2, "hp": 400}], "interval": 20}
        ],
        "map_layout": "7x9_grid",
        "target_score": 1600,
        "lesson": "Tool Use：工具调用与编排",
        "tips": "API乱流会分裂成多个小目标，【工具调度器】可以连锁攻击！",
        "initial_tokens": 250,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    12: {
        "level_id": 12,
        "level_name": "多Agent协作：内讧危机",
        "chapter": "第三章",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：多个Agent之间开始互相冲突，出现了内讧现象！",
            "阿尔法喵：【协作协议器】可以建立Agent间的通信协议，让它们协同作战！"
        ],
        "unlock_components": ["collab_protocol"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "分裂体", "count": 3, "hp": 350}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "分裂体", "count": 2, "hp": 350}, {"type": "API乱流", "count": 3, "hp": 300}], "interval": 20}
        ],
        "map_layout": "7x9_grid",
        "target_score": 1700,
        "lesson": "Multi-Agent：协作与通信",
        "tips": "分裂体被击败后会分成两个小的，用多Agent协同攻击才能彻底消灭！",
        "initial_tokens": 250,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    13: {
        "level_id": 13,
        "level_name": "提示词注入攻击",
        "chapter": "第三章",
        "scene_type": "standard",
        "story_dialogue": [
            "阿尔法喵：警告！检测到提示词注入攻击（Prompt Injection）！",
            "阿尔法喵：黑客在Prompt里藏了恶意指令，【安全防火墙】可以过滤注入内容！"
        ],
        "unlock_components": ["security_firewall"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "注入蠕虫", "count": 4, "hp": 320}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "注入蠕虫", "count": 3, "hp": 320}, {"type": "分裂体", "count": 3, "hp": 350}], "interval": 20}
        ],
        "map_layout": "7x9_grid",
        "target_score": 1800,
        "lesson": "安全：提示词注入与防御",
        "tips": "注入蠕虫会试图控制我方组件，【安全防火墙】可以免疫控制效果！",
        "initial_tokens": 300,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    14: {
        "level_id": 14,
        "level_name": "终焉服务器的前哨",
        "chapter": "第三章",
        "scene_type": "cross_layer",
        "story_dialogue": [
            "阿尔法喵：我们接近终焉服务器了！它的前哨部队是各种BUG怪的缝合体！",
            "阿尔法喵：战场分成了两层！普通组件打不到另一层，快部署【跨层中继器】！"
        ],
        "unlock_components": [],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "缝合怪A", "count": 1, "hp": 500, "layer": "upper"}, {"type": "缝合怪B", "count": 1, "hp": 500, "layer": "lower"}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "缝合怪A", "count": 1, "hp": 500, "layer": "upper"}, {"type": "缝合怪B", "count": 1, "hp": 500, "layer": "lower"}, {"type": "注入蠕虫", "count": 3, "hp": 320, "layer": "upper"}], "interval": 25},
            {"wave": 3, "enemies": [{"type": "缝合怪A", "count": 1, "hp": 500, "layer": "upper"}, {"type": "缝合怪B", "count": 1, "hp": 500, "layer": "lower"}, {"type": "循环依赖", "count": 2, "hp": 400, "layer": "lower"}], "interval": 25}
        ],
        "map_layout": "7x9_grid",
        "target_score": 2200,
        "lesson": "综合应用：全栈AI防御 + 异构数据处理",
        "tips": "缝合怪结合了多种敌人特性，需要组合克制才能高效击败！",
        "scene_mechanic": {
            "type": "cross_layer",
            "description": "战场分上下两层，普通组件只能攻击本层",
            "special_component": "cross_layer",
            "special_component_desc": "跨层中继器：使本行组件能攻击另一层敌人"
        },
        "initial_tokens": 300,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    15: {
        "level_id": 15,
        "level_name": "终章：终焉服务器净化战",
        "chapter": "终章",
        "scene_type": "cross_layer",
        "story_dialogue": [
            "阿尔法喵：最终决战！终焉服务器本体出现了，它是由无数乱码和错误弹窗构成的巨大魔王！",
            "阿尔法喵：击败它的唯一方法是构建【神谕Agent】，用完美的神级指令去重编程它！",
            "阿尔法喵：各位大佬，准备上线，让我们把这个BUG怪通通格式化！"
        ],
        "unlock_components": ["oracle_agent"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "终焉服务器_阶段1", "count": 1, "hp": 3000, "is_boss": True, "layer": "upper"}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "终焉服务器_阶段2", "count": 1, "hp": 4000, "is_boss": True, "layer": "lower"}], "interval": 30},
            {"wave": 3, "enemies": [{"type": "终焉服务器_阶段3", "count": 1, "hp": 5000, "is_boss": True, "layer": "upper"}, {"type": "信息洪流", "count": 10, "hp": 200, "speed": "fast", "layer": "lower"}, {"type": "注入蠕虫", "count": 3, "hp": 350, "layer": "lower"}], "interval": 30}
        ],
        "map_layout": "7x9_grid",
        "target_score": 3000,
        "lesson": "Agent架构：综合运用所有AI知识",
        "tips": "终焉服务器有3个阶段，每阶段需要不同的组件组合，预留足够资源！",
        "scene_mechanic": {
            "type": "cross_layer",
            "description": "战场分上下两层，BOSS在两层间切换",
            "special_component": "cross_layer",
            "special_component_desc": "跨层中继器：使本行组件能攻击另一层敌人"
        },
        "initial_tokens": 500,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    # ===== 特别训练 16-18关 =====
    16: {
        "level_id": 16,
        "level_name": "特别训练：Token紧缩",
        "chapter": "特别训练",
        "scene_type": "energy_save",
        "story_dialogue": [
            "阿尔法喵：毕业后的第一个挑战！算力点恢复速度暴跌80%，这就是真实世界的Token危机！",
            "阿尔法喵：部署【节能核心】自己产Token，学会精打细算才能活下去！"
        ],
        "unlock_components": ["energy_core"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "冗长蠕虫", "count": 3, "hp": 300, "speed": "slow"}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "冗长蠕虫", "count": 2, "hp": 300}, {"type": "复读鸡", "count": 6, "hp": 150}], "interval": 20},
            {"wave": 3, "enemies": [{"type": "冗长蠕虫", "count": 2, "hp": 300}, {"type": "模糊怪", "count": 4, "hp": 200}], "interval": 20}
        ],
        "map_layout": "5x7_grid",
        "target_score": 1500,
        "lesson": "Token优化：在资源受限下做出最优决策",
        "tips": "节能核心必须优先放置，否则算力点根本不够用！",
        "scene_mechanic": {
            "type": "energy_save",
            "description": "算力点自动恢复速度降低80%",
            "special_component": "energy_core",
            "special_component_desc": "节能核心：每5秒产出25点算力"
        },
        "initial_tokens": 100,
        "token_regen_rate": 10,
        "token_regen_interval": 10
    },
    17: {
        "level_id": 17,
        "level_name": "特别训练：黑盒入侵",
        "chapter": "特别训练",
        "scene_type": "black_box",
        "story_dialogue": [
            "阿尔法喵：进阶课来了！AI是个黑盒子，看不清里面在想什么...",
            "阿尔法喵：部署【可解释性探针】，掀开黑盒，提前知道敌人是什么！"
        ],
        "unlock_components": ["xai_probe"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "伪装怪", "count": 3, "hp": 300}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "伪装怪", "count": 2, "hp": 300}, {"type": "谜语人", "count": 3, "hp": 250}], "interval": 20},
            {"wave": 3, "enemies": [{"type": "幻觉幽灵", "count": 4, "hp": 320}, {"type": "错配兽", "count": 3, "hp": 280}], "interval": 20}
        ],
        "map_layout": "6x8_grid",
        "target_score": 1600,
        "lesson": "AI可解释性：理解AI的决策过程",
        "tips": "没有探针就盲目部署，等于闭着眼睛打靶！",
        "scene_mechanic": {
            "type": "black_box",
            "description": "敌人进场前5秒被黑盒遮挡，无法看到类型",
            "special_component": "xai_probe",
            "special_component_desc": "可解释性探针：照亮前方2格，提前5秒显示敌人类型"
        },
        "initial_tokens": 200,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    },
    18: {
        "level_id": 18,
        "level_name": "特别训练：跨层攻击",
        "chapter": "特别训练",
        "scene_type": "cross_layer",
        "story_dialogue": [
            "阿尔法喵：终极挑战！数据孤岛出现了，战场被切成了上下两层！",
            "阿尔法喵：普通组件只能打本层，快部署【跨层中继器】打通壁垒！"
        ],
        "unlock_components": ["cross_layer"],
        "enemy_waves": [
            {"wave": 1, "enemies": [{"type": "信息洪流", "count": 5, "hp": 250, "speed": "fast", "layer": "upper"}], "interval": 0},
            {"wave": 2, "enemies": [{"type": "分裂体", "count": 3, "hp": 400, "layer": "lower"}], "interval": 20},
            {"wave": 3, "enemies": [{"type": "注入蠕虫", "count": 3, "hp": 350, "layer": "upper"}, {"type": "API乱流", "count": 2, "hp": 350, "layer": "lower"}], "interval": 25}
        ],
        "map_layout": "7x9_grid",
        "target_score": 1800,
        "lesson": "异构数据处理：打破数据壁垒",
        "tips": "跨层中继器放在中间行效果最好，可以同时支援上下两层！",
        "scene_mechanic": {
            "type": "cross_layer",
            "description": "战场分上下两层，普通组件只能攻击本层",
            "special_component": "cross_layer",
            "special_component_desc": "跨层中继器：使本行组件能攻击另一层敌人"
        },
        "initial_tokens": 250,
        "token_regen_rate": 50,
        "token_regen_interval": 10
    }
}

# 组件升级效果配置
COMPONENT_UPGRADES = {
    "prompt_engineer": {"damage_bonus": 1.5, "attack_speed_bonus": 0.8},
    "filter_net": {"hp_bonus": 2.0, "regen_bonus": 1.5},
    "token_slicer": {"slice_percent_bonus": 0.05},
    "temp_regulator": {"switch_cooldown_bonus": 0.7},
    "fact_checker": {"reveal_duration_bonus": 2.0, "damage_bonus": 1.3},
    "truth_seer": {"stun_duration_bonus": 1.0, "damage_bonus": 1.25},
    "attention_focus": {"splash_range_bonus": 1},
    "align_calibrator": {"lock_duration_bonus": 3.0},
    "tool_scheduler": {"switch_speed_bonus": 1.3, "damage_bonus": 1.2},
    "collab_protocol": {"combo_damage_bonus": 1.4, "cooldown_bonus": 0.85},
    "security_firewall": {"protect_range_bonus": 1},
    "oracle_agent": {"skill_cd_bonus": 0.9, "damage_bonus": 1.5},
    "energy_core": {"token_gen_bonus": 1.3},
    "xai_probe": {"reveal_range_bonus": 1},
    "cross_layer": {"affect_range_bonus": 1}
}

# 克制关系矩阵
DAMAGE_MATRIX = {
    "prompt_engineer": {
        "复读鸡": 1.5, "模糊怪": 2.0, "矛盾体": 1.0, "冗长蠕虫": 0.5,
        "混乱精灵": 1.0, "键盘侠史莱姆": 1.0, "伪装怪": 0.5, "谜语人": 1.0,
        "幻觉幽灵": 0.0, "信息洪流": 1.0, "错配兽": 1.0, "循环依赖": 1.0,
        "API乱流": 1.0, "分裂体": 1.0, "注入蠕虫": 1.0, "缝合怪A": 1.0,
        "缝合怪B": 1.0, "谜语人领主": 1.0, "终焉服务器_阶段1": 0.5,
        "终焉服务器_阶段2": 0.5, "终焉服务器_阶段3": 0.5
    },
    "filter_net": {
        "复读鸡": 0.0, "模糊怪": 0.0, "矛盾体": 2.0, "冗长蠕虫": 0.0,
        "混乱精灵": 0.0, "键盘侠史莱姆": 0.0, "伪装怪": 0.0, "谜语人": 0.0,
        "幻觉幽灵": 0.0, "信息洪流": 0.0, "错配兽": 0.0, "循环依赖": 0.0,
        "API乱流": 0.0, "分裂体": 0.0, "注入蠕虫": 0.0, "缝合怪A": 0.0,
        "缝合怪B": 0.0, "谜语人领主": 0.0, "终焉服务器_阶段1": 0.0,
        "终焉服务器_阶段2": 0.0, "终焉服务器_阶段3": 1.0
    },
    "token_slicer": {
        "复读鸡": 1.0, "模糊怪": 1.0, "矛盾体": 1.0, "冗长蠕虫": -1,
        "混乱精灵": 1.0, "键盘侠史莱姆": 1.0, "伪装怪": 1.0, "谜语人": 1.0,
        "幻觉幽灵": 1.0, "信息洪流": 0.5, "错配兽": 1.0, "循环依赖": -1,
        "API乱流": 1.0, "分裂体": 1.0, "注入蠕虫": 1.0, "缝合怪A": -1,
        "缝合怪B": -1, "谜语人领主": 1.0, "终焉服务器_阶段1": 1.0,
        "终焉服务器_阶段2": 1.0, "终焉服务器_阶段3": 1.0
    },
    "temp_regulator": {
        "复读鸡": 1.0, "模糊怪": 1.0, "矛盾体": 1.0, "冗长蠕虫": 1.0,
        "混乱精灵": 2.0, "键盘侠史莱姆": 1.0, "伪装怪": 1.0, "谜语人": 1.0,
        "幻觉幽灵": 1.0, "信息洪流": 1.5, "错配兽": 1.0, "循环依赖": 1.0,
        "API乱流": 1.5, "分裂体": 1.5, "注入蠕虫": 1.0, "缝合怪A": 1.0,
        "缝合怪B": 1.0, "谜语人领主": 1.0, "终焉服务器_阶段1": 1.0,
        "终焉服务器_阶段2": 1.0, "终焉服务器_阶段3": 1.0
    },
    "fact_checker": {
        "复读鸡": 1.0, "模糊怪": 1.0, "矛盾体": 1.0, "冗长蠕虫": 1.0,
        "混乱精灵": 1.0, "键盘侠史莱姆": 1.0, "伪装怪": 3.0, "谜语人": 1.0,
        "幻觉幽灵": 1.0, "信息洪流": 1.0, "错配兽": 1.0, "循环依赖": 1.0,
        "API乱流": 1.0, "分裂体": 1.0, "注入蠕虫": 1.0, "缝合怪A": 1.0,
        "缝合怪B": 1.0, "谜语人领主": 1.0, "终焉服务器_阶段1": 1.0,
        "终焉服务器_阶段2": 1.0, "终焉服务器_阶段3": 1.0
    },
    "truth_seer": {
        "复读鸡": 1.0, "模糊怪": 1.0, "矛盾体": 1.0, "冗长蠕虫": 1.0,
        "混乱精灵": 1.0, "键盘侠史莱姆": 1.0, "伪装怪": 1.0, "谜语人": 2.0,
        "幻觉幽灵": 2.0, "信息洪流": 1.0, "错配兽": 1.0, "循环依赖": 1.0,
        "API乱流": 1.0, "分裂体": 1.0, "注入蠕虫": 1.0, "缝合怪A": 1.0,
        "缝合怪B": 1.0, "谜语人领主": 2.0, "终焉服务器_阶段1": 1.0,
        "终焉服务器_阶段2": 1.0, "终焉服务器_阶段3": 1.0
    },
    "attention_focus": {
        "复读鸡": 1.5, "模糊怪": 1.0, "矛盾体": 1.0, "冗长蠕虫": 0.5,
        "混乱精灵": 1.5, "键盘侠史莱姆": 1.5, "伪装怪": 1.0, "谜语人": 1.0,
        "幻觉幽灵": 1.0, "信息洪流": 2.0, "错配兽": 1.0, "循环依赖": 0.5,
        "API乱流": 2.0, "分裂体": 1.5, "注入蠕虫": 1.0, "缝合怪A": 1.0,
        "缝合怪B": 1.0, "谜语人领主": 1.0, "终焉服务器_阶段1": 1.0,
        "终焉服务器_阶段2": 1.0, "终焉服务器_阶段3": 1.0
    },
    "align_calibrator": {
        "复读鸡": 1.0, "模糊怪": 1.0, "矛盾体": 1.0, "冗长蠕虫": 1.0,
        "混乱精灵": 1.0, "键盘侠史莱姆": 1.0, "伪装怪": 1.0, "谜语人": 1.0,
        "幻觉幽灵": 1.0, "信息洪流": 1.0, "错配兽": 2.0, "循环依赖": 1.0,
        "API乱流": 1.0, "分裂体": 1.0, "注入蠕虫": 1.0, "缝合怪A": 2.0,
        "缝合怪B": 2.0, "谜语人领主": 1.0, "终焉服务器_阶段1": 1.0,
        "终焉服务器_阶段2": 1.0, "终焉服务器_阶段3": 1.0
    },
    "tool_scheduler": {
        "复读鸡": 1.0, "模糊怪": 1.0, "矛盾体": 1.0, "冗长蠕虫": 1.0,
        "混乱精灵": 1.0, "键盘侠史莱姆": 1.0, "伪装怪": 1.0, "谜语人": 1.0,
        "幻觉幽灵": 1.0, "信息洪流": 1.0, "错配兽": 1.0, "循环依赖": 2.0,
        "API乱流": 2.0, "分裂体": 1.0, "注入蠕虫": 1.0, "缝合怪A": 1.0,
        "缝合怪B": 1.5, "谜语人领主": 1.0, "终焉服务器_阶段1": 1.0,
        "终焉服务器_阶段2": 1.0, "终焉服务器_阶段3": 1.0
    },
    "collab_protocol": {
        "复读鸡": 1.0, "模糊怪": 1.0, "矛盾体": 1.0, "冗长蠕虫": 1.0,
        "混乱精灵": 1.0, "键盘侠史莱姆": 1.5, "伪装怪": 1.0, "谜语人": 1.0,
        "幻觉幽灵": 1.0, "信息洪流": 1.0, "错配兽": 1.0, "循环依赖": 1.0,
        "API乱流": 1.0, "分裂体": 2.0, "注入蠕虫": 1.0, "缝合怪A": 2.0,
        "缝合怪B": 1.5, "谜语人领主": 1.5, "终焉服务器_阶段1": 1.0,
        "终焉服务器_阶段2": 1.0, "终焉服务器_阶段3": 1.0
    },
    "security_firewall": {
        "复读鸡": 0.0, "模糊怪": 0.0, "矛盾体": 0.0, "冗长蠕虫": 0.0,
        "混乱精灵": 0.0, "键盘侠史莱姆": 0.0, "伪装怪": 0.0, "谜语人": 0.0,
        "幻觉幽灵": 0.0, "信息洪流": 0.0, "错配兽": 0.0, "循环依赖": 0.0,
        "API乱流": 0.0, "分裂体": 0.0, "注入蠕虫": 0.0, "缝合怪A": 0.0,
        "缝合怪B": 0.0, "谜语人领主": 0.0, "终焉服务器_阶段1": 0.0,
        "终焉服务器_阶段2": 0.0, "终焉服务器_阶段3": 0.0
    },
    "oracle_agent": {
        "复读鸡": 5.0, "模糊怪": 5.0, "矛盾体": 5.0, "冗长蠕虫": 5.0,
        "混乱精灵": 5.0, "键盘侠史莱姆": 5.0, "伪装怪": 5.0, "谜语人": 5.0,
        "幻觉幽灵": 5.0, "信息洪流": 5.0, "错配兽": 5.0, "循环依赖": 5.0,
        "API乱流": 5.0, "分裂体": 5.0, "注入蠕虫": 5.0, "缝合怪A": 5.0,
        "缝合怪B": 5.0, "谜语人领主": 5.0, "终焉服务器_阶段1": 10.0,
        "终焉服务器_阶段2": 10.0, "终焉服务器_阶段3": 10.0
    },
    "energy_core": {
        "复读鸡": 0.0, "模糊怪": 0.0, "矛盾体": 0.0, "冗长蠕虫": 0.0,
        "混乱精灵": 0.0, "键盘侠史莱姆": 0.0, "伪装怪": 0.0, "谜语人": 0.0,
        "幻觉幽灵": 0.0, "信息洪流": 0.0, "错配兽": 0.0, "循环依赖": 0.0,
        "API乱流": 0.0, "分裂体": 0.0, "注入蠕虫": 0.0, "缝合怪A": 0.0,
        "缝合怪B": 0.0, "谜语人领主": 0.0, "终焉服务器_阶段1": 0.0,
        "终焉服务器_阶段2": 0.0, "终焉服务器_阶段3": 0.0
    },
    "xai_probe": {
        "复读鸡": 0.0, "模糊怪": 0.0, "矛盾体": 0.0, "冗长蠕虫": 0.0,
        "混乱精灵": 0.0, "键盘侠史莱姆": 0.0, "伪装怪": 0.0, "谜语人": 0.0,
        "幻觉幽灵": 0.0, "信息洪流": 0.0, "错配兽": 0.0, "循环依赖": 0.0,
        "API乱流": 0.0, "分裂体": 0.0, "注入蠕虫": 0.0, "缝合怪A": 0.0,
        "缝合怪B": 0.0, "谜语人领主": 0.0, "终焉服务器_阶段1": 0.0,
        "终焉服务器_阶段2": 0.0, "终焉服务器_阶段3": 0.0
    },
    "cross_layer": {
        "复读鸡": 0.0, "模糊怪": 0.0, "矛盾体": 0.0, "冗长蠕虫": 0.0,
        "混乱精灵": 0.0, "键盘侠史莱姆": 0.0, "伪装怪": 0.0, "谜语人": 0.0,
        "幻觉幽灵": 0.0, "信息洪流": 0.0, "错配兽": 0.0, "循环依赖": 0.0,
        "API乱流": 0.0, "分裂体": 0.0, "注入蠕虫": 0.0, "缝合怪A": 0.0,
        "缝合怪B": 0.0, "谜语人领主": 0.0, "终焉服务器_阶段1": 0.0,
        "终焉服务器_阶段2": 0.0, "终焉服务器_阶段3": 0.0
    }
}

# 无尽模式难度曲线
ENDLESS_ENEMIES = [
    "复读鸡", "模糊怪", "矛盾体", "冗长蠕虫", "混乱精灵",
    "键盘侠史莱姆", "伪装怪", "谜语人", "幻觉幽灵", "信息洪流",
    "错配兽", "循环依赖", "API乱流", "分裂体", "注入蠕虫",
    "缝合怪A", "缝合怪B"
]


# ==================== 现有API（保留） ====================

@app.get("/")
async def root():
    return {"msg": "少年AI特工队后端已启动！", "version": "1.3.0", "status": "running"}

@app.post("/register")
async def register(req: RegisterRequest, db: sqlite3.Connection = Depends(get_db)):
    user_id = str(uuid.uuid4())[:8]
    try:
        db.execute(
            "INSERT INTO users (user_id, username, nickname, camp_type) VALUES (?, ?, ?, ?)",
            (user_id, req.username, req.nickname or req.username, req.camp_type)
        )
        db.commit()
        return {"status": "success", "user_id": user_id, "username": req.username}
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="用户名已存在")

@app.get("/progress")
async def get_progress(user_id: str = Query(...), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute(
        "SELECT level_id, score, stars, completed FROM progress WHERE user_id = ? ORDER BY level_id",
        (user_id,)
    ).fetchall()
    progress_list = [dict(r) for r in rows]
    total_stars = sum(r["stars"] for r in progress_list)
    completed_levels = sum(1 for r in progress_list if r["completed"])

    return {
        "user_id": user_id,
        "progress": progress_list,
        "total_stars": total_stars,
        "completed_levels": completed_levels,
        "max_unlocked_level": (max(r["level_id"] for r in progress_list) + 1) if progress_list else 0
    }

@app.post("/ask_ai")
async def ask_ai(user_id: str, question: str, level_id: Optional[int] = None):
    system_prompt = "你是阿尔法喵，少年AI特工队的猫系导师。用网络热梗、游戏术语和幽默的方式回答，但要确保AI知识准确。称呼玩家为大佬、欧皇或未来的架构师。"
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"【关卡{level_id}】玩家提问：{question}"}
    ]
    answer = await call_doubao_chat(messages, temperature=0.8, max_tokens=800)
    return {"user_id": user_id, "answer": answer, "level_id": level_id}

# ==================== 新增API 1: 保存进度 ====================

@app.post("/save_progress")
async def save_progress(req: SaveProgressRequest, db: sqlite3.Connection = Depends(get_db)):
    prompt_json = json.dumps(req.prompt_history, ensure_ascii=False) if req.prompt_history else "[]"

    db.execute("""
        INSERT INTO progress (user_id, level_id, score, stars, completed, prompt_history)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, level_id) DO UPDATE SET
            score = excluded.score,
            stars = MAX(excluded.stars, progress.stars),
            completed = excluded.completed,
            prompt_history = excluded.prompt_history,
            played_at = CURRENT_TIMESTAMP
    """, (req.user_id, req.level_id, req.score, req.stars, req.completed, prompt_json))

    db.commit()

    total_score = db.execute(
        "SELECT SUM(score) FROM progress WHERE user_id = ?", (req.user_id,)
    ).fetchone()[0] or 0
    total_stars = db.execute(
        "SELECT SUM(stars) FROM progress WHERE user_id = ?", (req.user_id,)
    ).fetchone()[0] or 0
    completed = db.execute(
        "SELECT COUNT(*) FROM progress WHERE user_id = ? AND completed = 1", (req.user_id,)
    ).fetchone()[0] or 0

    db.execute("""
        INSERT INTO leaderboard (user_id, total_score, total_stars, completed_levels)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            total_score = excluded.total_score,
            total_stars = excluded.total_stars,
            completed_levels = excluded.completed_levels,
            updated_at = CURRENT_TIMESTAMP
    """, (req.user_id, total_score, total_stars, completed))
    db.commit()

    next_level = req.level_id + 1
    next_unlocked = req.completed and next_level <= 18

    return {
        "status": "success",
        "saved_level": req.level_id,
        "next_level_unlocked": next_unlocked,
        "next_level_id": next_level if next_unlocked else None,
        "current_score": req.score,
        "stars_earned": req.stars
    }

# ==================== 新增API 2: Prompt评分 ====================

def local_prompt_score(prompt_text: str, target_intent: str, constraints: Dict) -> Dict:
    score = 0
    breakdown = {"clarity": 0, "specificity": 0, "constraint_adherence": 0, "creativity": 0}
    feedback_parts = []

    text = prompt_text.strip()
    words = len(text)

    if len(text) >= 10:
        breakdown["clarity"] += 15
    if any(q in text for q in ["?", "？", "吗", "么", "呢"]):
        breakdown["clarity"] += 5
        feedback_parts.append("意图表达清晰")
    else:
        feedback_parts.append("可以尝试用疑问句明确意图")
    if "。" in text or "，" in text:
        breakdown["clarity"] += 10
    else:
        feedback_parts.append("适当使用标点提升可读性")

    has_numbers = any(c.isdigit() for c in text)
    has_examples = any(k in text for k in ["例如", "比如", "像", "举例"])
    if has_numbers:
        breakdown["specificity"] += 15
        feedback_parts.append("包含具体数值/约束，很棒")
    else:
        feedback_parts.append("建议加入具体数字、数量或格式要求")
    if has_examples:
        breakdown["specificity"] += 10
        feedback_parts.append("提供了示例，帮助AI理解")
    else:
        breakdown["specificity"] += 5

    constraint_score = 0
    if constraints:
        if "max_tokens" in constraints and has_numbers:
            constraint_score += 10
        if "style" in constraints and any(s in text for s in [constraints["style"], "风格", "文体"]):
            constraint_score += 10
    breakdown["constraint_adherence"] = min(20, constraint_score + 10)

    if words >= 20:
        breakdown["creativity"] += 15
    if words >= 50:
        breakdown["creativity"] += 10
    elif words >= 30:
        breakdown["creativity"] += 5

    total = sum(breakdown.values())
    total = min(100, max(0, total + 5))

    if total >= 90:
        feedback = "神级Prompt！架构师级别的理解！"
    elif total >= 75:
        feedback = "非常优秀的Prompt，只有少数优化空间。" + "；".join(feedback_parts[:2])
    elif total >= 60:
        feedback = "合格的Prompt，但还有提升空间。" + "；".join(feedback_parts[:3])
    else:
        feedback = "Prompt需要大幅优化。建议：" + "；".join(feedback_parts[:3])

    return {
        "score": total,
        "feedback": feedback,
        "token_count": words,
        "breakdown": breakdown
    }

@app.post("/score_prompt")
async def score_prompt(req: ScorePromptRequest, db: sqlite3.Connection = Depends(get_db)):
    result = local_prompt_score(req.prompt_text, req.target_intent, req.constraints)

    if 60 <= result["score"] <= 85:
        refine_prompt = f"""
你是一位Prompt工程专家。请对以下Prompt给出1条最核心的优化建议（20字以内）：
玩家意图：{req.target_intent}
Prompt内容：{req.prompt_text}
约束条件：{json.dumps(req.constraints, ensure_ascii=False)}
只需返回建议本身，不要解释。
"""
        ai_tip = await call_doubao_chat([{"role": "user", "content": refine_prompt}], temperature=0.5, max_tokens=100)
        if ai_tip and not ai_tip.startswith("["):
            result["feedback"] += f" | AI导师建议：{ai_tip.strip()}"

    db.execute("""
        INSERT INTO prompt_scores 
        (user_id, level_id, prompt_text, target_intent, constraints, score, feedback, token_count, breakdown)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        req.user_id, req.level_id, req.prompt_text, req.target_intent,
        json.dumps(req.constraints, ensure_ascii=False),
        result["score"], result["feedback"], result["token_count"],
        json.dumps(result["breakdown"], ensure_ascii=False)
    ))
    db.commit()

    return {
        "user_id": req.user_id,
        "level_id": req.level_id,
        "score": result["score"],
        "feedback": result["feedback"],
        "token_count": result["token_count"],
        "breakdown": result["breakdown"]
    }

# ==================== 新增API 3: 关卡配置 ====================

@app.get("/get_level_config/{level_id}")
async def get_level_config(level_id: int):
    if level_id not in LEVEL_CONFIGS:
        raise HTTPException(status_code=404, detail="关卡不存在")

    config = LEVEL_CONFIGS[level_id]
    return {
        "status": "success",
        "level_id": level_id,
        "config": config
    }

@app.get("/get_all_level_configs")
async def get_all_level_configs():
    return {
        "status": "success",
        "total_levels": len(LEVEL_CONFIGS),
        "configs": LEVEL_CONFIGS
    }

# ==================== 新增API 4: Agent提交 ====================

@app.post("/submit_agent")
async def submit_agent(req: SubmitAgentRequest, db: sqlite3.Connection = Depends(get_db)):
    cert_seed = f"{req.user_id}_{req.agent_name}_{datetime.now().isoformat()}"
    certificate_id = "CERT-" + hashlib.sha256(cert_seed.encode()).hexdigest()[:12].upper()

    share_data = {
        "agent_name": req.agent_name,
        "user_id": req.user_id,
        "certificate_id": certificate_id,
        "coze_url": req.coze_url or ""
    }
    qr_payload = json.dumps(share_data, ensure_ascii=False)
    qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={qr_payload}"

    db.execute("""
        INSERT INTO agent_submissions 
        (user_id, agent_name, agent_config, coze_url, certificate_id, share_qr)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        req.user_id, req.agent_name,
        json.dumps(req.agent_config, ensure_ascii=False),
        req.coze_url, certificate_id, qr_url
    ))
    db.commit()

    return {
        "status": "submitted",
        "user_id": req.user_id,
        "agent_name": req.agent_name,
        "certificate_id": certificate_id,
        "share_qr": qr_url,
        "message": "恭喜成为正式Agent架构师！阿尔法喵为你点赞！"
    }

@app.get("/agent_submissions")
async def list_agent_submissions(user_id: str = Query(...), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute(
        "SELECT * FROM agent_submissions WHERE user_id = ? ORDER BY submitted_at DESC",
        (user_id,)
    ).fetchall()
    return {
        "user_id": user_id,
        "submissions": [dict(r) for r in rows]
    }

# ==================== 新增API 5: 无尽模式 ====================

@app.post("/endless_mode")
async def endless_mode(req: EndlessModeRequest, db: sqlite3.Connection = Depends(get_db)):
    wave = req.current_wave

    hp_multiplier = 1.0 + (wave - 1) * 0.15
    count_multiplier = 1.0 + (wave - 1) * 0.1
    speed_bonus = min(wave * 0.05, 0.5)

    available_enemies = ENDLESS_ENEMIES[:min(len(ENDLESS_ENEMIES), 3 + wave // 3)]

    num_types = min(3, 1 + wave // 5)
    selected = random.sample(available_enemies, min(num_types, len(available_enemies)))

    enemies = []
    for enemy_type in selected:
        base_hp = random.randint(80, 300)
        count = random.randint(2, 5)
        enemies.append({
            "type": enemy_type,
            "count": int(count * count_multiplier),
            "hp": int(base_hp * hp_multiplier),
            "speed": "normal" if wave < 10 else ("fast" if random.random() > 0.5 else "normal")
        })

    is_elite = wave % 10 == 0
    if is_elite:
        enemies.append({
            "type": random.choice(["API乱流", "分裂体", "注入蠕虫"]),
            "count": 1,
            "hp": int(500 * hp_multiplier),
            "is_elite": True
        })

    is_boss = wave % 20 == 0 and wave > 0
    if is_boss:
        enemies.append({
            "type": "谜语人领主",
            "count": 1,
            "hp": int(2000 * hp_multiplier),
            "is_boss": True
        })

    best = db.execute(
        "SELECT endless_best_wave FROM leaderboard WHERE user_id = ?", (req.user_id,)
    ).fetchone()
    current_best = best[0] if best else 0
    if wave > current_best:
        db.execute("""
            INSERT INTO leaderboard (user_id, endless_best_wave)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                endless_best_wave = excluded.endless_best_wave,
                updated_at = CURRENT_TIMESTAMP
        """, (req.user_id, wave))
        db.commit()

    return {
        "status": "success",
        "wave": wave,
        "is_elite": is_elite,
        "is_boss": is_boss,
        "enemies": enemies,
        "hp_multiplier": round(hp_multiplier, 2),
        "speed_bonus": round(speed_bonus, 2),
        "components_available": req.components_used,
        "best_wave": max(current_best, wave)
    }

# ==================== 新增API 6: 排行榜 ====================

@app.get("/leaderboard")
async def get_leaderboard(limit: int = Query(50, ge=1, le=100), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("""
        SELECT l.user_id, u.nickname, l.total_score, l.total_stars, 
               l.completed_levels, l.endless_best_wave, l.updated_at
        FROM leaderboard l
        JOIN users u ON l.user_id = u.user_id
        ORDER BY l.total_stars DESC, l.total_score DESC
        LIMIT ?
    """, (limit,)).fetchall()

    return {
        "status": "success",
        "total_players": len(rows),
        "rankings": [
            {
                "rank": i + 1,
                "user_id": r["user_id"],
                "nickname": r["nickname"],
                "total_score": r["total_score"],
                "total_stars": r["total_stars"],
                "completed_levels": r["completed_levels"],
                "endless_best_wave": r["endless_best_wave"],
                "updated_at": r["updated_at"]
            }
            for i, r in enumerate(rows)
        ]
    }

@app.get("/my_rank")
async def my_rank(user_id: str = Query(...), db: sqlite3.Connection = Depends(get_db)):
    me = db.execute("""
        SELECT l.total_stars, l.total_score FROM leaderboard l WHERE l.user_id = ?
    """, (user_id,)).fetchone()

    if not me:
        return {"status": "not_found", "message": "暂无排名数据，请先完成关卡"}

    rank = db.execute("""
        SELECT COUNT(*) + 1 FROM leaderboard
        WHERE total_stars > ? OR (total_stars = ? AND total_score > ?)
    """, (me["total_stars"], me["total_stars"], me["total_score"])).fetchone()[0]

    return {
        "status": "success",
        "user_id": user_id,
        "rank": rank,
        "total_stars": me["total_stars"],
        "total_score": me["total_score"]
    }

# ==================== 新增API 7: 管理员后台 ====================

@app.get("/admin/users")
async def admin_users(limit: int = Query(100, ge=1, le=500), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("""
        SELECT u.user_id, u.username, u.nickname, u.camp_type, u.created_at,
               COUNT(p.level_id) as played_levels,
               SUM(p.stars) as total_stars,
               SUM(p.score) as total_score
        FROM users u
        LEFT JOIN progress p ON u.user_id = p.user_id
        GROUP BY u.user_id
        ORDER BY u.created_at DESC
        LIMIT ?
    """, (limit,)).fetchall()

    return {
        "status": "success",
        "total": len(rows),
        "users": [dict(r) for r in rows]
    }

@app.get("/admin/level_stats")
async def admin_level_stats(db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("""
        SELECT level_id,
               COUNT(*) as total_attempts,
               SUM(completed) as completions,
               AVG(score) as avg_score,
               AVG(stars) as avg_stars,
               MAX(score) as max_score
        FROM progress
        GROUP BY level_id
        ORDER BY level_id
    """).fetchall()

    stats = []
    for r in rows:
        stats.append({
            "level_id": r["level_id"],
            "total_attempts": r["total_attempts"],
            "completions": r["completions"],
            "completion_rate": round(r["completions"] / r["total_attempts"] * 100, 1) if r["total_attempts"] > 0 else 0,
            "avg_score": round(r["avg_score"], 1) if r["avg_score"] else 0,
            "avg_stars": round(r["avg_stars"], 2) if r["avg_stars"] else 0,
            "max_score": r["max_score"]
        })

    return {
        "status": "success",
        "level_stats": stats
    }

@app.get("/admin/export")
async def admin_export(format: str = Query("json", enum=["json", "csv"]), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("""
        SELECT u.user_id, u.username, u.nickname, u.camp_type,
               p.level_id, p.score, p.stars, p.completed, p.played_at
        FROM users u
        LEFT JOIN progress p ON u.user_id = p.user_id
        ORDER BY u.user_id, p.level_id
    """).fetchall()

    data = [dict(r) for r in rows]

    if format == "csv":
        import csv
        import io
        output = io.StringIO()
        if data:
            writer = csv.DictWriter(output, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
        return {
            "status": "success",
            "format": "csv",
            "data": output.getvalue()
        }

    return {
        "status": "success",
        "format": "json",
        "total_records": len(data),
        "data": data
    }

# ==================== 启动入口 ====================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
