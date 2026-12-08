"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。"""
from __future__ import annotations

from app.routers import excerpts
from app.routers import resource
from app.routers import sentiment_api

# 固定路径的摘录/收稿路由必须排在通用 /api/{module} 动态路由之前。
ROUTERS = [excerpts, resource, sentiment_api]
