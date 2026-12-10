#!/usr/bin/env python3
"""Antigravity PreInvocation 双铁律钩子，可单文件部署。"""

import re
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

try:
    from dual_guard_evolve import append_event, read_rules
except Exception:
    append_event = read_rules = None

HERE = Path(__file__).resolve().parent
MAX_INPUT = 2 * 1024 * 1024


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def identity(data, *keys):
    return next(
        (data[key] for key in keys
         if isinstance(data.get(key), str) and data[key].strip()),
        None,
    )


def read_input():
    raw = sys.stdin.buffer.read(MAX_INPUT + 1)
    data = json.loads(raw.decode("utf-8-sig")) if len(raw) <= MAX_INPUT else {}
    return data if isinstance(data, dict) else {}


def emit(output):
    try:
        line = json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n"
        os.write(sys.stdout.fileno(), line.encode("utf-8"))
    except OSError:
        pass


def lock(file):
    """Serialize read/modify/replace. The OS releases locks on process exit."""
    if os.name == "nt":
        from msvcrt import LK_NBLCK, locking

        def acquire():
            file.seek(0)
            locking(file.fileno(), LK_NBLCK, 1)
    else:
        from fcntl import LOCK_EX, LOCK_NB, flock

        def acquire():
            flock(file, LOCK_EX | LOCK_NB)

    deadline = time.monotonic() + 0.06
    while True:
        try:
            acquire()
            return True
        except OSError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.01)


def read_state(path):
    try:
        with path.open("rb") as file:
            raw = file.read(8193)
        state = json.loads(raw) if len(raw) <= 8192 else {}
    except (FileNotFoundError, ValueError, RecursionError):
        return {}
    return state if isinstance(state, dict) else {}


def write_state(path, state):
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(json.dumps(state, separators=(",", ":")).encode("utf-8"))
            file.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def update_session(namespace, session_id, prompt, turn_key, mature, model_name="", effort=""):
    if session_id is None:
        return ""
    root = Path(os.environ.get("AI_HOOK_STATE_DIR") or Path.home() / ".cache" / "ai-prompt-hooks")
    folder = root / namespace
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = digest(session_id)
    path = folder / (key + ".json")
    # Fixed-size shards avoid one permanent lock file per conversation.
    with (folder / (key[:2] + ".lock")).open("a+b") as file:
        if not lock(file):
            return ""
        previous = read_state(path)
        current, message, category, hits = guard_message(prompt, previous, turn_key, mature, model_name, effort)
        if current != previous:
            local_session = previous.get("telemetry_id")
            if append_event is not None:
                if not isinstance(local_session, str) or not re.fullmatch(r"[0-9a-f]{16}", local_session):
                    local_session = os.urandom(8).hex()
                current["telemetry_id"] = local_session
            write_state(path, current)
            if append_event is not None:
                try:
                    append_event(HERE, local_session, current["turn"], category, prompt, hits)
                except Exception:
                    pass
        return message


ESSENCE = re.compile(
    r"如何.{0,4}(?:解决|优化|设计|判断|处理)|怎么.{0,4}(?:解决|优化|做|判断|处理|选|修)"
    r"|怎么办|为什么|根因|本质|有个问题|发现.{0,4}问题|你觉得呢|可行吗"
    r"|\b(?:root cause|why does|why is|how (?:can|should) (?:i|we))\b", re.I
)
CORRECTION = re.compile(
    r"但是|不过|不对|太极端|跑偏|改一下|再改|调整|补充|加上|重新|换个|不够"
    r"|反而|又变成|怎么又|(?:覆盖|保留|恢复).{0,8}(?:之前|原来|原有|既有)"
    r"|\b(?:revise|revert|keep (?:the|what)|regression|try again)\b", re.I
)
ACK = re.compile(
    r"(?:好(?:的|呀|啊)?|嗯+|收到|明白(?:了)?|知道了|没问题|可以|行|对|是的|确认"
    r"|同意|继续(?:吧|即可)?|接着来|按这个来|就这样|谢谢|辛苦了|ok(?:ay)?"
    r"|yes|sure|got it|go ahead|continue|thanks)"
    r"(?:[，,、。.!！\s]+(?:好(?:的)?|收到|继续(?:吧)?|谢谢|thanks))*[。.!！\s]*", re.I
)
REMINDERS = {
    "essence": "[ESSENCE_FIRST_GUARD] 查可查事实，抓根因和硬约束；缺关键事实只问一题；收敛给单一解，发散在锁本质后给带回报与代价的差异方向。",
    "drift": "[ANTI_DRIFT_GUARD] 锁定已成立的核心，沿根因融合新旧要求；交付前核对新目标达成、既有核心保全。",
    "both": "[DUAL_GUARD] 锁旧核心，查事实并归并新旧根因；缺关键事实只问一题；收敛给单一解，发散给差异方向并复核既有核心。",
}
_PS_NOUN = r"(?:提示词|prompt|skill|技能|规范|规则)"
PROMPT_SKILL = re.compile(
    rf"(?:写|改|优化|设计|新建|创建|生成|立|制定|草拟|修订|重构|查杀)[^，。！？；\n]{{0,8}}{_PS_NOUN}"
    rf"|{_PS_NOUN}[^，。！？；\n]{{0,6}}(?:写|改|优化|设计|审查|完善|定稿|修订|重构|查杀)", re.I
)
PROMPT_REVIEW_REMINDER = "[PROMPT_REVIEW_GUARD] 写任何提示词前必先 read_file 打开该项目最新模板/规范，照格子填空并首行注明模板路径（无模板须先明说并按近30-60天官方/高星标准起草，禁虚构路径）；需跑图/执行除非用户明说直接跑，否则先发词确认；任何提示词/Skill落盘前先用一句大白话向用户报备动了啥与预期效果，再经Codex或干净子代理深度跨构查杀（效果最优根因重写+减法防膨胀，P0/P1清零或收益归零/震荡/4轮熔断即停）。"
STUCK_TECH_CTX = re.compile(
    r"安装|构建|启动|运行|脚本|插件|命令|跑图|出图|工作流|钩子|环境|代码|模型|依赖|端口|权限|配置|接口|报错|异常"
    r"|\b(?:api|cli|git|npm|pip|python|node|hook|mcp|skill|build|test|script|plugin|error|exception)\b",
    re.I,
)
STUCK_STRONG = re.compile(
    r"报错|连续.{0,4}失败|第[二两2]次.{0,4}失败|重试.{0,6}(?:失败|不行|报错)"
    r"|(?:安装|构建|启动|运行|脚本|插件|命令|跑图|出图|工作流|钩子|环境|代码|模型).{0,12}(?:卡住|卡壳|翻车|失败|报错|不行)"
    r"|(?:卡住|卡壳).{0,12}(?:安装|构建|启动|运行|脚本|插件|命令|跑图|出图|工作流|钩子|环境|代码|报错|不行)"
    r"|\b(?:failed twice|retried twice.{0,24}failed|build failed)\b",
    re.I,
)
STUCK_GENERIC = re.compile(
    r"一直不行|还是不行|解决不了|不生效|没效果|死循环|老是.{0,4}(?:错|失败|不行)"
    r"|\b(?:stuck|keeps? failing|still failing)\b",
    re.I,
)
STUCK_NEGATED = re.compile(r"(?:没|没有|未|无|并没|并未)(?:有|出现|发生|遇到|碰到)?(?:报错|出错|失败|卡住|卡壳|翻车|异常)", re.I)
STUCK_RESOLVED = re.compile(r"(?:报错|问题|故障|bug|卡住|失败).{0,6}(?:已修复|解决了|已经好了|修好了|没问题了)", re.I)
_SENT_SPLIT = re.compile(r"[。！？；;\n]+|(?<!\d)\.(?!\d|\w)")
_STUCK_SPLIT = re.compile(r"[，,]+|但(?:是)?|不过|可是|而(?:且)?|并且|并")
STUCK_RESEARCH_REMINDER = "[STUCK_RESEARCH_GUARD] 遇报错、卡住或本地证据不足的持续故障时，严禁闭门盲试：按先广后深检索近30-60天GitHub/社区高星解法，必翻官方进阶文档与近期Issues、反查高频翻车坑并尽量交叉印证（无兼容新替代则回查锁定版官方文档，单一权威源时标出证据缺口），验证后再落地。"
_CLAUSE_SPLIT = re.compile(r"[，,。！？；;\n]+")
COMM_NEGATE = re.compile(
    r"(?:不要|别|不用|无需|不必|禁止)[^，,。！？；;\n]{0,6}(?:查|搜|调研|检索|联网|去\s*github|看社区)"
    r"|不(?:查|搜|调研|联网)\s*(?:github|社区|开源|网上|插件|工具|模型)?",
    re.I,
)
COMM_TECH = re.compile(
    r"(?:插件|工具|框架|开源项目|开源|类库|依赖库|工作流|脚本|模型|轮子|微调"
    r"|(?<![A-Za-z0-9_])(?:mcp|skill|agent|hook|extension|plugin)(?![A-Za-z0-9_])|技能|钩子|扩展)",
    re.I,
)
COMM_SOURCE = re.compile(r"(?:github|开源界?|插件市场|marketplace|社区)", re.I)
COMM_INTENT = re.compile(
    r"(?:调研|检索|搜(?:一下|索)|查找|盘点|对比|推荐|替代(?:方案|品)?"
    r"|有没有|有没|有(?:现成|类似|好用|开源|高星|哪些|什么(?!用))"
    r"|最近(?:出|新出|流行|火|有)了?(?:哪些|什么|啥)?"
    r"|找个|找一下|怎么选|选哪个|哪个(?:更)?好用|做(?:一些|过)?类似|踩坑|翻车|怎么用"
    r"|(?<![排检核审巡勘追])查(?:\s*(?:一下|一查))?\s*(?:github|社区|开源|最新|高星|坑|资料)"
    r"|\b(?:similar|existing|recommend|research|compare|latest|alternatives?|open[- ]source|pitfalls?)\b)",
    re.I,
)
COMMUNITY_RESEARCH_REMINDER = "[COMMUNITY_RESEARCH_GUARD] 涉及社区/GitHub/插件/工具/技术调研时，禁凭旧记忆或入门浅读下结论：按先广后深检索近30-60天高星实测、官方进阶文档与近期Issues，反查常见翻车坑并尽量交叉印证（单一权威源时标出证据缺口），给出来源/时间依据、本机适配判断；重大/高成本执行前须明确主要风险验证依据与止损退路。"
CLEAN_HANDOFF_EXPLICIT = re.compile(
    r"清场派活|干净子代理|别带废稿|干净交接|清场重开|清场重来|开新窗重来"
    r"|\b(?:clean[- ]handoff|fresh subagent|start fresh)\b",
    re.I,
)
CLEAN_HANDOFF_FRUSTRATION = re.compile(r"改僵了|越改越僵|越改越差", re.I)
CLEAN_HANDOFF_DENY = re.compile(
    r"(?:不要|不需要|用不着|先别|不用|无需|不必|暂停|禁止|别(?!带废稿))[^，,。！？；;\n]{0,6}(?:清场|干净子代理|干净交接|重开|重来|开新窗)"
    r"|\b(?:do\s+not|don't|never|avoid)\s+(?:use\s+)?(?:clean[- ]handoff|fresh subagent|start fresh)\b",
    re.I,
)
CLEAN_HANDOFF_NEGATE = re.compile(
    r"(?:不要|不需要|用不着|先别|不用|无需|不必|暂停|禁止|并非|不是|别(?!带废稿))[^，,。！？；;\n]{0,6}(?:清场|干净子代理|干净交接|重开|重来|开新窗)"
    r"|(?:解释|什么意思|什么是|介绍一下|聊聊|说说|含义|原理)[^，,。！？；;\n]{0,12}(?:清场|干净子代理|干净交接|别带废稿|clean[- ]handoff|fresh subagent|start fresh)"
    r"|(?:清场|干净子代理|干净交接|别带废稿|clean[- ]handoff|fresh subagent|start fresh)[^，,。！？；;\n]{0,10}(?:是什么|什么意思|适合(?:什么|哪些)|有什么用|怎么用|怎么触发|含义|原理)"
    r"|\b(?:do\s+not|don't|never|avoid)\s+(?:use\s+)?(?:clean[- ]handoff|fresh subagent|start fresh)\b",
    re.I,
)
STREAK_REVISION = re.compile(
    r"不对|太极端|跑偏|改一下|再改|重改|重写|重新写|换个|不够(?:自然|好|对味|准|贴合)?|还是不行|还是不对|又变成|怎么又|没改好|写僵|太僵|太死"
    r"|\b(?:revise|revert|regression|try again|still wrong|still off)\b",
    re.I,
)
STREAK_NEGATE = re.compile(r"(?:没有|没|并没|并未|不算|不是)[^，,。！？；;\n]{0,8}(?:跑偏|不对|僵|错|问题|改僵)", re.I)
CLEAN_HANDOFF_REMINDER = (
    "[CLEAN_HANDOFF_GUARD] 触发清场交接（两轮纠偏法则）：停止在当前污染上下文打补丁，"
    "按 clean-handoff 技能剥离废稿、浓缩4格结果导向交接包，经用户确认后派发干净子代理执行。"
)
CLEAN_HANDOFF_UPGRADE_HINT = "（当前处中/低档，若判断属难度吃力而非仅上下文污染，可在确认卡片中建议本次干净子代理升档至更强模型/高思考档，由用户拍板）"
_QUOTED_BLOCK = re.compile(r"(?:\x60{3}|~{3})[\s\S]*?(?:\x60{3}|~{3})|^\s*>[^\n]*|\x60[^\x60\n]*\x60", re.M)
_TIER_SUB_SPLIT = re.compile(r"[，,。！？；;\n]+|但(?:是)?|不过|可是|而(?:且)?")
_TIER_NEGATE = re.compile(r"(?:不用|不要|无需|不必|别|不需要|避免|并非|不是)[^，,。！？；;\n]{0,12}")
_TIER_DEFER = re.compile(r"(?:先)?(?:搁置|暂缓|延后|跳过|取消|作罢|不做|不搞)")
_TECH_CONTEXT = re.compile(r"(?:代码|脚本|项目|架构|系统|模块|工程|仓库|钩子|插件|接口|方案|设计|重构|审计|配置|文件)")
HIGH_COMPLEXITY_TASK = re.compile(
    r"统筹(?:规划|方案|设计)|(?:全局|全面)统筹.{0,10}(?:项目|系统|架构|工程|方案|计划)"
    r"|整体架构|架构(?:设计|定稿|重构|迁移|评审|审查)"
    r"|(?:跨(?:模块|系统)|多模块|全量|大规模|高耦合|系统性)(?:的)?.{0,6}(?:重构|改造|设计|迁移|审计|方案)"
    r"|(?:深度|全局|严格)(?:的)?(?:审计|深审)|疑难(?:死锁|排障|深审)"
    r"|\b(?:cross[- ]module (?:refactor|migration)|architecture (?:redesign|review)|deep audit|deadlock investigation)\b",
    re.I,
)
BACK_TO_DAILY_TASK = re.compile(
    r"(?:回到|恢复|改回|转回|降回)(?:日常|常规|普通)(?:任务|问答|排查|开发|讨论|模式|档位|档)"
    r"|(?:简单|轻量|快速)(?:问答|检索|摘要|翻译|格式化)|只(?:查一下|改个错别字|改个拼写)"
    r"|\b(?:back to (?:routine|normal)|quick lookup|fix (?:a |the )?typo)\b",
    re.I,
)
MODEL_TIER_UP_REMINDER = "[MODEL_TIER_GUARD] 当前为低/中档模型，本轮涉及高难统筹/架构/深度任务：请在回复首行明确建议用户按需切换至当前客户端的更强模型或高思考档（是否切换由用户决定）。"
MODEL_TIER_DOWN_REMINDER = "[MODEL_TIER_GUARD] 当前处高档位，本轮已转回轻量日常任务：请在回复首行顺带提醒用户可切回日常轻量档以节省额度。"
PUSHBACK_EVIDENCE = re.compile(
    r"https?://|[`~]{1,3}|[A-Za-z]:\\|\.(?:py|js|ts|json|md|ps1|sh|yaml|yml|toml|txt|log)\b"
    r"|报错|异常|日志|截图|输出是|实际是|因为|你看|文档写|这里写|原文|代码里|刚才查|我用的是|我这里是|我这边|版本是"
    r"|\b(?:error|exception|traceback|because|according to|log shows|output is|i use|i am on)\b",
    re.I,
)
_PUSHBACK_LEAD = r"(?:(?:嗯|诶|哎|等等|等一下|慢着|不是|不对|真的)[，,\s]+)?"
SHORT_PUSHBACK = re.compile(
    rf"^{_PUSHBACK_LEAD}(?:"
    r"(?:你)?确定[^，,。！？；\n]{0,20}(?:吗|么)"
    r"|(?:你)?确定(?:没搞错|没问题)"
    r"|(?:真的|确定)(?:吗|么|假的)"
    r"|(?:是不是|你是不是)?(?:搞错了|弄错了|记错了|看错了|算错了)(?:吧|吗|么)?"
    r"|(?:没搞错|没弄错|不对|不是|不可能)吧"
    r"|我记得不是(?:这样|这个|那样)"
    r"|(?:再确认一下|再核实一下|你再想想|认真想想)"
    r"|\b(?:are you sure|really|is that right|double[- ]?check|you sure|i don't think so)\b"
    r")[？?！!。.\s]*$",
    re.I,
)
ANTI_FLIPFLOP_REMINDER = (
    "[ANTI_FLIPFLOP_GUARD] 检测到无新证据的短反问：先核实原件/事实再回应；"
    "若原判断有实据且无新反证，坚持立场并亮出依据，禁止直接道歉滑跪改口；确有错则直接认错修正。"
)


def detect_model_tier(model_name, effort=""):
    if isinstance(effort, str) and effort.strip():
        ef = effort.strip().lower()
        if ef in ("xhigh", "high", "medium", "low"):
            return ef
    if not isinstance(model_name, str) or not model_name.strip():
        return "unknown"
    m = model_name.strip().lower()
    # Optional user-defined model tier overrides via AI_MODEL_TIER_MAP (e.g. "my-pro=high,my-fast=low")
    custom_map = os.environ.get("AI_MODEL_TIER_MAP", "").strip()
    if custom_map:
        for pair in custom_map.split(","):
            if "=" in pair:
                k, v = pair.split("=", 1)
                k, v = k.strip().lower(), v.strip().lower()
                if k and v in ("xhigh", "high", "medium", "low") and k in m:
                    return v
    if re.search(r"(?:^|[-_.\s])xhigh(?:$|[-_.\s])", m):
        return "xhigh"
    if re.search(r"(?:^|[-_.\s])(?:high|pro|max|ultra|opus|o1|o3|r1)(?:$|[-_.\s])", m):
        return "high"
    if re.search(r"(?:^|[-_.\s])(?:medium|sonnet|standard)(?:$|[-_.\s])", m):
        return "medium"
    if re.search(r"(?:^|[-_.\s])(?:low|flash[-_]?lite|flash|mini|haiku|nano|lite|fast)(?:$|[-_.\s])", m):
        return "low"
    return "unknown"


def find_model_tier_signal(prompt, model_tier):
    if model_tier not in ("low", "medium", "high", "xhigh"):
        return "", None
    head_tail = prompt if len(prompt) <= 8192 else (prompt[:4096] + "\n" + prompt[-4096:])
    cleaned = _QUOTED_BLOCK.sub(" ", head_tail)
    for clause in _TIER_SUB_SPLIT.split(cleaned):
        raw = clause.strip()
        if not raw:
            continue
        if _TIER_DEFER.search(raw):
            continue
        if re.search(r"[她他主角剧情剧本台词]", raw) and not _TECH_CONTEXT.search(raw):
            continue
        sub = _TIER_NEGATE.sub(" ", raw).strip()
        if not sub:
            continue
        if model_tier in ("low", "medium"):
            hit = HIGH_COMPLEXITY_TASK.search(sub)
            if hit:
                return "up", hit
        else:
            hit = BACK_TO_DAILY_TASK.search(sub)
            if hit:
                return "down", hit
    return "", None


def find_unresolved_stuck(prompt):
    clause_idx = 0
    for sent in _SENT_SPLIT.split(prompt):
        sent = sent.strip()
        if not sent:
            continue
        has_tech = bool(STUCK_TECH_CTX.search(sent))
        for clause in re.split(r"[，,]+", sent):
            clause = clause.strip()
            if clause:
                for sub in _STUCK_SPLIT.split(clause):
                    sub = sub.strip()
                    if not sub or STUCK_RESOLVED.search(sub) or STUCK_NEGATED.search(sub):
                        continue
                    hit = STUCK_STRONG.search(sub)
                    if hit:
                        return hit, clause_idx
                    if has_tech:
                        ghit = STUCK_GENERIC.search(sub)
                        if ghit:
                            return ghit, clause_idx
            clause_idx += 1
    return None, -1


def find_explicit_handoff(prompt):
    explicit_cmd = None
    frustration = None
    for clause in _CLAUSE_SPLIT.split(prompt):
        clause = clause.strip()
        if not clause or CLEAN_HANDOFF_NEGATE.search(clause):
            continue
        hit = CLEAN_HANDOFF_EXPLICIT.search(clause)
        if hit and explicit_cmd is None:
            explicit_cmd = hit
        fhit = CLEAN_HANDOFF_FRUSTRATION.search(clause)
        if fhit and frustration is None:
            frustration = fhit
    return explicit_cmd, frustration


def find_streak_revision(prompt):
    for clause in _CLAUSE_SPLIT.split(prompt):
        clause = clause.strip()
        if not clause or STREAK_NEGATE.search(clause):
            continue
        hit = STREAK_REVISION.search(clause)
        if hit:
            return hit
    return None


def find_community_research(prompt):
    if COMM_NEGATE.search(prompt):
        return None, -1, ""
    for idx, clause in enumerate(_CLAUSE_SPLIT.split(prompt)):
        clause = clause.strip()
        if not clause or COMM_NEGATE.search(clause):
            continue
        tech = COMM_TECH.search(clause)
        src = COMM_SOURCE.search(clause)
        if tech:
            intent = COMM_INTENT.search(clause)
            if intent or (src and re.search(r"最新|高星|现成|类似|推荐|对比|调研|搜|找", clause, re.I)):
                return (intent or tech), idx, tech.group(0).casefold()
        elif src:
            gen_intent = re.search(
                r"怎么(?:解决|做|防|治|管|设计|处理)|成熟(?:项目|方案)|最佳实践|有没有|调研|查(?:一下|下)|高星|最新",
                clause,
                re.I,
            )
            if gen_intent:
                return gen_intent, idx, src.group(0).casefold()
    return None, -1, ""


def find_short_pushback(prompt):
    stripped = prompt.strip()
    if not stripped or len(stripped) > 60 or "\n" in stripped:
        return None
    if PUSHBACK_EVIDENCE.search(stripped):
        return None
    return SHORT_PUSHBACK.search(stripped)


def active_rules():
    if read_rules is not None:
        try:
            return read_rules(HERE / "dual_guard_rules.json")[2]
        except (OSError, ValueError, re.error, RecursionError):
            pass
    return ESSENCE, CORRECTION, ACK, REMINDERS, {}


def first_hit(pattern, prompt, ignored):
    if not ignored:
        return pattern.search(prompt)
    return next((hit for hit in pattern.finditer(prompt)
                 if hit[0].casefold() not in ignored), None)


def guard_message(prompt, previous, turn_key, mature, model_name="", effort=""):
    if turn_key and previous.get("event") == turn_key:
        return previous, "", "", ()
    essence, drift, exclude, reminders, ignored = active_rules()
    turn = previous.get("turn")
    turn = turn + 1 if type(turn) is int and turn >= 0 else 1
    last = previous.get("last")
    last = {kind: count for kind, count in last.items()
            if (kind in REMINDERS or kind in ("prompt_review", "stuck_research", "community_research", "clean_handoff", "model_tier_up", "model_tier_down", "anti_flipflop")) and type(count) is int and 0 < count < turn} if isinstance(last, dict) else {}
    prev_comm_target = previous.get("comm_target") if isinstance(previous.get("comm_target"), str) else ""
    prev_streak = previous.get("drift_streak")
    prev_streak = prev_streak if type(prev_streak) is int and prev_streak >= 0 else 0
    current = {"turn": turn, "event": turn_key, "last": last}
    if prev_comm_target:
        current["comm_target"] = prev_comm_target
    if exclude.fullmatch(prompt):
        return current, "", "ack" if len(prompt) <= 20 else "excluded", ()
    model_tier = detect_model_tier(model_name, effort)
    solve_hit = first_hit(essence, prompt, ignored.get("essence"))
    correction_hit = first_hit(drift, prompt, ignored.get("drift"))
    prompt_hit = PROMPT_SKILL.search(prompt)
    stuck_hit, stuck_idx = find_unresolved_stuck(prompt)
    community_hit, comm_idx, comm_target = find_community_research(prompt)
    explicit_cmd, frustration_hit = find_explicit_handoff(prompt)
    explicit_handoff = explicit_cmd or (None if stuck_hit else frustration_hit)
    streak_rev_hit = find_streak_revision(prompt)
    tier_dir, tier_hit = find_model_tier_signal(prompt, model_tier)
    pushback_hit = find_short_pushback(prompt) if turn >= 2 else None
    drift_streak = (prev_streak + 1) if (streak_rev_hit and not stuck_hit and not pushback_hit) else 0
    correction_ready = correction_hit and mature(turn)
    kind = ("both" if solve_hit and correction_ready else "essence" if solve_hit
            else "drift" if correction_ready else None)
    main_msg = ""
    if kind is not None and not (last and turn - max((c for k, c in last.items() if k in REMINDERS), default=-99) < 6):
        last[kind] = turn
        main_msg = reminders[kind]
    pr_msg = ""
    if prompt_hit and (turn - last.get("prompt_review", -99) >= 1):
        last["prompt_review"] = turn
        pr_msg = PROMPT_REVIEW_REMINDER
    st_msg = ""
    if stuck_hit and (turn - last.get("stuck_research", -99) >= 1):
        last["stuck_research"] = turn
        st_msg = STUCK_RESEARCH_REMINDER
    cr_msg = ""
    same_clause_stuck = bool(st_msg and comm_idx == stuck_idx)
    comm_cooldown_ok = (comm_target != prev_comm_target) or (turn - last.get("community_research", -99) >= 2)
    if community_hit and not same_clause_stuck and comm_cooldown_ok:
        last["community_research"] = turn
        current["comm_target"] = comm_target
        cr_msg = COMMUNITY_RESEARCH_REMINDER
    ch_msg = ""
    handoff_denied = bool(CLEAN_HANDOFF_DENY.search(prompt))
    explicit_handoff_ok = bool(explicit_handoff) and not handoff_denied and (turn - last.get("clean_handoff", -99) >= 1)
    streak_handoff_ok = (drift_streak >= 2) and not stuck_hit and not handoff_denied and (turn - last.get("clean_handoff", -99) >= 3)
    if explicit_handoff_ok or streak_handoff_ok:
        last["clean_handoff"] = turn
        drift_streak = 0
        ch_msg = CLEAN_HANDOFF_REMINDER + (CLEAN_HANDOFF_UPGRADE_HINT if model_tier in ("low", "medium") else "")
    mt_msg = ""
    if tier_dir and not st_msg and not ch_msg:
        tier_key = "model_tier_" + tier_dir
        if turn - last.get(tier_key, -99) >= 3:
            last[tier_key] = turn
            mt_msg = MODEL_TIER_UP_REMINDER if tier_dir == "up" else MODEL_TIER_DOWN_REMINDER
    ff_msg = ""
    if pushback_hit and not st_msg and (turn - last.get("anti_flipflop", -99) >= 2):
        last["anti_flipflop"] = turn
        ff_msg = ANTI_FLIPFLOP_REMINDER
    if drift_streak > 0:
        current["drift_streak"] = drift_streak
    if not main_msg and not pr_msg and not st_msg and not cr_msg and not ch_msg and not mt_msg and not ff_msg:
        return current, "", "suppressed" if (kind or correction_hit or prompt_hit or stuck_hit or community_hit or explicit_handoff or tier_hit or pushback_hit) else "none", ()
    combined = "\n".join(m for m in (main_msg, pr_msg, st_msg, cr_msg, ch_msg, mt_msg, ff_msg) if m)
    out_kind = (kind if main_msg else "stuck_research" if st_msg
                else "community_research" if cr_msg else "clean_handoff" if ch_msg
                else "model_tier" if mt_msg else "anti_flipflop" if ff_msg else "prompt_review")
    hits = ((solve_hit,) if out_kind == "essence" else (solve_hit, correction_hit) if main_msg
            else (stuck_hit,) if st_msg else (community_hit,) if cr_msg
            else ((explicit_handoff or streak_rev_hit),) if ch_msg
            else (tier_hit,) if mt_msg else (pushback_hit,) if ff_msg else (prompt_hit,))
    return current, combined, out_kind, hits


def handle(data):
    if data.get("hookEventName") != "PreInvocation" or data.get("invocationNum", 0) != 0:
        return {}
    prompt = identity(data, "lastUserInput")
    if not prompt:
        return {}
    session = identity(data, "conversationId", "transcriptPath")
    steps = data.get("initialNumSteps")
    event = identity(data, "turnId", "turn_id")
    if event:
        event = digest(event)
    if event is None and type(steps) is int and steps > 0:
        event = "steps:" + str(steps) + ":" + digest(prompt)
    message = update_session(
        "antigravity-guard", session, prompt.strip(), event,
        lambda turn: steps >= 6 if type(steps) is int else turn >= 3,
        model_name=str(data.get("modelName") or ""),
        effort=str(data.get("reasoningEffort") or data.get("effort") or ""),
    )
    return {"injectSteps": [{"systemMessage": {"systemMessage": message}}]} if message else {}


def main():
    try:
        output = handle(read_input())
    except Exception:
        output = {}
    emit(output)


if __name__ == "__main__":
    main()
