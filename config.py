"""Default configuration, curated lithium-battery journals, and prompt templates."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

BEIJING_TZ = timezone(timedelta(hours=8))


def beijing_now() -> datetime:
    return datetime.now(BEIJING_TZ)


def beijing_today_str() -> str:
    return beijing_now().strftime("%Y-%m-%d")


DEFAULT_TOPICS = [
    {
        "name": "力学压力 / 静水压",
        "color": "#f59e0b",
        "keywords": (
            "pressure, stack pressure, hydrostatic, external pressure, mechanical stress, "
            "clamping, expansion, swelling, thickness, stress evolution, chemo-mechanical"
        ),
        "enabled": True,
    },
    {
        "name": "容量恢复 / 死锂活化",
        "color": "#10b981",
        "keywords": (
            "capacity recovery, capacity restoration, dead lithium, inactive lithium, "
            "rejuvenation, self-healing, lithium inventory, rest time, relaxation, "
            "calendar aging, isolated lithium"
        ),
        "enabled": True,
    },
    {
        "name": "固态电池 / 固态电解质",
        "color": "#8b5cf6",
        "keywords": (
            "solid-state, all-solid-state, solid electrolyte, sulfide, argyrodite, "
            "llzo, oxide electrolyte, halide electrolyte, polymer electrolyte, asslb, ssb"
        ),
        "enabled": True,
    },
    {
        "name": "锂金属负极 / 无负极",
        "color": "#3b82f6",
        "keywords": (
            "lithium metal, li metal, li-metal, anode-free, lithium plating, stripping, "
            "dendrite, sei, pouch cell, lean electrolyte, high-nickel, ncm811"
        ),
        "enabled": True,
    },
]

DEFAULT_SOURCES = [
    # --- CNS 正刊 & 顶级综合 ---
    {
        "name": "Nature",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "0028-0836",
        "category": "CNS 顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Nature 正刊（仅抓取锂电池相关论文）",
    },
    {
        "name": "Science",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "0036-8075",
        "category": "CNS 顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Science 正刊（仅抓取锂电池相关论文）",
    },
    {
        "name": "Cell",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "0092-8674",
        "category": "CNS 顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Cell 正刊（锂电池/能源交叉）",
    },
    {
        "name": "Nature Communications",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2041-1723",
        "category": "高分综合",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Nature 综合大子刊（全 OA 免费全文）",
    },
    {
        "name": "Science Advances",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2375-2548",
        "category": "高分综合",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Science 综合大子刊（全 OA 免费全文）",
    },
    {
        "name": "National Science Review (NSR)",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2095-5138",
        "category": "高分综合",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "国家科学评论（高分综合顶刊）",
    },
    # --- 顶级能源与电化学专刊 ---
    {
        "name": "Nature Energy",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2058-7546",
        "category": "能源电化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Nature 能源顶刊",
    },
    {
        "name": "Joule",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2542-4351",
        "category": "能源电化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Cell Press 能源顶刊",
    },
    {
        "name": "Energy & Environmental Science (EES)",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "1754-5692",
        "category": "能源电化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "RSC 能源与环境科学顶刊",
    },
    {
        "name": "ACS Energy Letters",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2380-8195",
        "category": "能源电化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "ACS 能源快报",
    },
    {
        "name": "Energy Storage Materials (ESM)",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2405-8297",
        "category": "能源电化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Elsevier 高分储能材料与电池专刊",
    },
    {
        "name": "Nano Energy",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2211-2855",
        "category": "能源电化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Elsevier 纳米能源高分期刊",
    },
    {
        "name": "Electrochemical Energy Reviews (EER)",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2520-8489",
        "category": "能源电化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "电化学能源顶级综述期刊",
    },
    {
        "name": "eScience",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2667-1417",
        "category": "能源电化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "电化学与新能源高分顶刊（全 OA）",
    },
    # --- 材料与化学高分顶刊（AM / AEM / AFM / JACS / Angew 等）---
    {
        "name": "Nature Materials",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "1476-1122",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Nature 材料顶刊",
    },
    {
        "name": "Nature Nanotechnology",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "1748-3387",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Nature 纳米科技顶刊",
    },
    {
        "name": "Nature Chemistry",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "1755-4330",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Nature 化学顶刊",
    },
    {
        "name": "Chem",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2451-9294",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Cell Press 化学顶刊",
    },
    {
        "name": "Matter",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2590-2385",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Cell Press 材料顶刊",
    },
    {
        "name": "Advanced Materials (AM)",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "0935-9648",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Wiley 材料旗舰顶刊 AM",
    },
    {
        "name": "Advanced Energy Materials (AEM)",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "1614-6840",
        "category": "能源电化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Wiley 能源材料顶刊 AEM",
    },
    {
        "name": "Advanced Functional Materials (AFM)",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "1616-301X",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Wiley 高分功能材料顶刊 AFM",
    },
    {
        "name": "Journal of the American Chemical Society (JACS)",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "0002-7863",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "ACS 化学旗舰顶刊 JACS",
    },
    {
        "name": "Angewandte Chemie (Angew)",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "1433-7851",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "德国应用化学 Angewandte Chemie",
    },
    {
        "name": "ACS Nano",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "1936-0851",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "ACS 纳米材料高分顶刊",
    },
    {
        "name": "Nano Letters",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "1530-6984",
        "category": "材料化学顶刊",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "ACS 纳米快报",
    },
    {
        "name": "Advanced Science",
        "source_type": "openalex",
        "url": "https://api.openalex.org/works",
        "issn": "2198-3844",
        "category": "高分综合",
        "require_keyword_match": True,
        "enabled": True,
        "notes": "Wiley 高分开源综合期刊（全 OA）",
    },
]

DEFAULT_SETTINGS = {
    "include_keywords": (
        "lithium, li-ion, lithium-ion, li metal, lithium metal, solid-state battery, "
        "solid electrolyte, cathode, anode, ncm, nmc, lfp, lifepo4, sei, cei, "
        "electrolyte, pouch cell, silicon anode, sulfide electrolyte, llzo, "
        "dendrite, battery, batteries, thermal runaway, fast charging"
    ),
    "exclude_keywords": "sodium-ion only, zinc-ion only, supercapacitor only, photocatalysis",
    "openalex_query": "lithium battery",
    "lookback_days": "3",
    "max_per_source": "15",
    "summarizer_provider": "deepseek_api",
    "deepseek_api_key": "",
    "deepseek_api_model": "deepseek-flash",
    "deepseek_base_url": "https://api.deepseek.com",
    "gemini_api_key": "",
    "gemini_api_model": "gemini-2.5-flash",
    "auto_daily_enabled": "1",
    "auto_daily_time": "22:00",
    "auto_max_summarize_per_run": "20",
    "auto_request_interval_sec": "1",
    "auto_last_run_date": "",
    "gemini_web_url": "https://gemini.google.com/app",
    "gemini_prompt_template": (
        "你是一位资深锂电池科研专家。请你**主动联网检索并查询下面这篇论文的原文**（利用提供的标题、期刊、作者和 DOI/原文链接），"
        "尽可能详尽、客观地用中文告诉我这篇文献到底做了什么，并给出规范的引用出处：\n"
        "1. **中文标题**：准确翻译论文标题（使用电化学/锂电池专业术语）。\n"
        "2. **这篇文献干了什么（背景与核心工作）**：针对什么核心痛点？提出了什么材料设计、界面调控、力学/电化学策略或新机理？\n"
        "3. **实验体系与关键表征**：正极/负极/电解质体系、扣电或软包构型、压力/温度等测试条件，以及关键原位/非原位表征手段。\n"
        "4. **关键量化数据与性能**：具体的比容量、能量密度、循环寿命、容量保持率/容量恢复率、库仑效率、倍率、堆栈压力等原文核心数据"
        "（如联网未能查到全文细节，请明确注明哪些信息来自摘要、哪些需看原文 PDF）。\n"
        "5. **主要结论与科研启发**：最突出的创新点与局限性。\n"
        "6. **引用出处**：请给出标准学术引用格式（作者、年份、标题、期刊名、DOI 及原文链接）。\n\n"
        "--- 待查询原文的论文信息 ---\n"
        "标题：{title}\n"
        "期刊：{journal}\n"
        "发表日期：{published_date}\n"
        "作者：{authors}\n"
        "DOI：{doi}\n"
        "原文链接：{url}\n"
        "参考摘要/正文：\n{content}\n"
    ),
    "batch_prompt_template": (
        "你是一位资深锂电池科研专家。下面有 {count} 篇高分顶刊锂电池论文。\n"
        "请你逐篇**主动联网检索并查询每篇论文的原文**（利用标题、期刊、作者、DOI 和原文链接），"
        "尽可能详细地用中文告诉我**每篇文献具体做了什么**，并且**每篇必须附带规范的引用出处**。\n"
        "请严格按照每篇的编号 `[PAPER_ID: <id>]` 分段输出，方便我一键导入本地数据库：\n\n"
        "输出格式示例：\n"
        "[PAPER_ID: 12]\n"
        "- **中文标题**：...\n"
        "- **这篇文献干了什么（核心工作与方法）**：...\n"
        "- **体系与关键实验数据**：...\n"
        "- **主要结论与创新点**：...\n"
        "- **引用出处**：作者 (年份). 标题. *期刊名*, DOI / 原文链接\n\n"
        "--- 待查询原文的顶刊论文列表 ---\n{papers_block}"
    ),
    "api_base_url": "",
    "api_key": "",
    "api_model": "",
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "qwen2.5:7b",
}
