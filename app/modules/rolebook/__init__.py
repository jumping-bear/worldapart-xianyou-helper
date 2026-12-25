# -*- coding: utf-8 -*-
"""人物图鉴：以 NPC 为中心的全息档案（当前所在/身份/关系/能做什么/善恶后果/履历）。

数据全部来自配置表，新增 NPC 或规则只需重跑快照，不改代码。
"当前所在"不是配置推断的常驻地：构建期只导出 tbspace 的 id → 路径表，
扫描期用存档 spaces[currentSpaceUuid].spaceId 查表，得到玩家真正要找的人在哪。
存档关系（师承/道侣/朋友/仇敌/冰封/已故/入住）与头像在 scan/enrich 阶段合并。
"""
from meta_update import SCHEMA as DATA_SCHEMA

from .build import build
from .scan import enrich, meta, post, prepare, scan, summary

# ORDER=95，避开 quest=70 / talent=20 / memoria=80 / hongchen=90
KEY, LABEL = "rolebook", "人物图鉴"
KEY, LABEL_EN = "rolebook", "Character Gallery"
ORDER, SELECT, SCHEMA = 10, "latest", 16  # 模块自有缓存版本，改数据结构时只递增这里
SNAPSHOT = "rolebook_meta.json"
TABLES = frozenset({
    "tbnpcbasecfg",            # NPC 主表：基础字段、身份称号、性格/善恶/声望/魅力/悟性原始值、能力标记
    "tbnpcpersonality",        # 性格：personalityName / personalityPrompt
    "tbnpcevildesc",           # 善恶档位：min / evilName / evilPrompt
    "tbnpcreputedesc",         # 声望档位：min / reputeName / reputePrompt
    "tbnpccharmdesc",          # 魅力档位：min / charmName / charmPrompt
    "tbnpcwisdomtitle",        # 悟性称号：min_wisdom / name
    "tbnpcintimacy",           # 亲密档位：intimacyRequirement / intimacyName / intimacyPrompt
    "tbnpctalent",             # 天赋：资质槽固定天赋名
    "tbnpcinteractgameentry",  # NPC 互动入口：本月特殊互动的 subId → 按钮名/状态标签
    "tbmemoriaentry",          # 留影条目：npc_id 关联
    "tbnpctopicchat",          # 可聊话题：npcId / topicName / topicGoal / completeEffect / unlockCondition
    "tbnpcpersuadetopic",      # 说服话题：npcId
    "tbnpcmood",               # NPC 心情：moodName / moodTagDesc / rewardDropId
    "tbrewarddrop",            # 心情奖励掉落：variants[].dropList[]
    "tbitem",                  # 奖励物品名（亲密度）
    # 12-23 实际击杀结算走 ReputationManager.ApplyNpcChangeRule(KILL_NPC=2) →
    # tbreputationchangerule（按 behavior_rule_group_id + 配置 propEvil 匹配），
    # 旧 tbalignmentattackgain / tbalignmenttitle 在现行 ISIL 中无引用，停用。
    "tbreputationchangerule",  # 击杀/攻击/盗窃等声望与善恶结算规则
    "tbnpcrelationnet",        # NPC 间人际/亲属/师承关系配置（npc_id_1/2 + rel_label_type）
    "tbnpcrelationlabel",      # 关系双向称谓（label_1 / label_2）
    "tbevilattackprobability", # 玩家善恶值触发被追杀的概率阈值
    "tbcultivaterealm",        # 境界名与 next_realm / cost_days
    "tbcultivatephase",        # 期名（炼气初期/筑基中期/化神期…）+ 所属 realm
    "tbcultivatelayer",        # 层号（propLayerId → phase）
    "tbspace",                 # 空间名与父子层级 → 实时位置路径表
    "tbsect",                  # 门派名（propSect）
    "tbnpcrace",               # 种族名（propRace）
    "tbelement",               # 五行名（element）
    "tbconstants",             # 全局常量（MORTAL_MAX_LIFESPAN 凡人寿命上限）
    "tbstrconfig",             # DEFAULT_NPC_PROP_LAYTER_NAME（零层默认显示名）
})


def builtin_ok(data):
    return (isinstance(data, dict) and isinstance(data.get("npcs"), list)
            and isinstance(data.get("meta"), dict))


def empty():
    return {"schema": DATA_SCHEMA, "npcs": [], "meta": {}, "stats": {"total": 0},
            "breakthroughs": [], "death_risk": []}
