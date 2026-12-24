# -*- coding: utf-8 -*-
"""兼容导出：任务交付解析已下沉到共享层 ``app.game_data.delivery``。"""
from app.game_data.delivery import _value, delivery_index, requirements, with_inventory

__all__ = ["_value", "delivery_index", "requirements", "with_inventory"]
