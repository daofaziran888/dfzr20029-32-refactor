"""研判台摘录/收稿场景的固定样例文本。

同一段原文会同时出现在三个入口，保证任何一个入口复制出来的文字逐字一致：
- ``seed.py`` 的标注反馈（Vue ``/feedback`` 表格与原文详情）
- ``triage_feature`` 的近期反馈库（静态 ``/desk`` 研判台）
- ``excerpt_store`` 的摘录清单（``/review`` 收稿工作台）

文本中刻意保留字面格式标记（尖括号标签、伪协议、事件属性、Markdown），
用于验证剪贴板只交付 text/plain、富文本粘贴不会执行或导航。
"""
from __future__ import annotations

# 含字面格式标记的反馈：复制结果必须与这里逐字相同（含换行）。
MARKER_TEXT = """含字面格式标记的反馈原文（复制须逐字一致、保留换行）：
1) <b>字面加粗标记</b> 只是尖括号文本，粘贴后不得变粗
2) <a href="javascript:alert(1)">伪导航链接</a> 不得携带可导航地址
3) <img src="x" onerror="alert(1)"> 不得携带可执行脚本
4) [Markdown 链接](https://example.com) 与 **星号强调** 原样保留
5) 实体写法 &lt;script&gt;alert(1)&lt;/script&gt; 原样显示"""

# 两笔不同编号记录共用的预测原文：分别复制，粘贴结果都应等于这段文字。
DUP_TEXT = """两笔记录共用的预测原文：
第一段：App 升级 3.2.1 后登录首页白屏，下拉刷新没有反应。
第二段：用户重启手机、切换网络后仍然复现，已附机型与截图。"""

# 甲的已签段（旧版本，独立证据）。
JIA_SIGNED_TEXT = """甲的已签段：
收到 INBOX-0007 反馈，用户连续反映登录验证码迟迟不到。
已核对发送记录，验证码请求均已提交短信网关，初判为通道延迟而非账号异常。
本段由研判人甲于 2026-12-07 18:20 签署，可独立作为证据。"""

# 乙的更正段（新版本，独立证据）。
YI_CORRECTION_TEXT = """乙的更正段：
更正甲段结论：网关日志 GW-1207 显示验证码延迟系短信通道限流，与账号安全无关。
建议按通道故障跟进并通知值班员复核，暂缓安全事件升级。
本段由复核人乙于 2026-12-08 09:05 更正，为最新版本，可独立作为证据。"""

# 甲/乙同案编号：同一研判事项只容许一个正式引用。
JIA_YI_CASE_ID = "CASE-20261208-001"
JIA_YI_INBOX_REF = "INBOX-0007"
DUP_CASE_ID = "CASE-20261208-DUP"

# 静态研判台（/desk，triage feedback 表）的固定记录 id。
TRIAGE_FIXTURE_IDS = {
    "marker": 9101,
    "dup_a": 9201,
    "dup_b": 9202,
    "jia": 9301,
    "yi": 9302,
}

# Vue 标注反馈模块（workbench modules JSON）的固定行 id。
FEEDBACK_FIXTURE_IDS = {
    "marker": 3,
    "dup_a": 4,
    "dup_b": 5,
    "jia": 6,
    "yi": 7,
}
