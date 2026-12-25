from app.tablekit import _int, _rows, _text


def layer_maps(tables, realms):
    """层数 id → 阶段名 / 境界 id。

    境界只能由「层 → 阶段 → 境界」推出；直接拿阶段 id 当层号查会得到凡人。
    """
    phase_names, phase_realms = {}, {}
    for row in _rows(tables.get("tbcultivatephase")):
        if isinstance(row, dict) and row.get("id") is not None:
            phase_id = str(_int(row["id"]))
            phase_names[phase_id] = _text(row.get("phase_name")) or ""
            phase_realms[phase_id] = _int(row.get("realm"))
    names, layer_realms, layer_numbers = {}, {}, {}
    for row in _rows(tables.get("tbcultivatelayer")):
        if not isinstance(row, dict) or row.get("id") is None:
            continue
        phase_id = str(_int(row.get("phase")))
        realm_id = phase_realms.get(phase_id, 0)
        name = phase_names.get(phase_id) or realms.get(str(realm_id)) or ""
        layer_id = str(_int(row["id"]))
        if name:
            names[layer_id] = name
        if realm_id:
            layer_realms[layer_id] = realm_id
        local = _int(row.get("layer"))
        if local:
            layer_numbers[layer_id] = local
    return names, layer_realms, layer_numbers


def realm_maps(realm_rows, phase_rows, layer_rows, plain=None):
    """从境界/阶段/层配置派生 layer_realms 与 realm_names（视图层不写死境界名与数值）。"""
    plain = plain or (lambda v: str(v or ""))
    realm_names = {}
    for row in realm_rows:
        rid = _int(row.get("id"))
        if rid:
            realm_names[str(rid)] = plain(row.get("realm_name")) or ""
    phase_realms = {str(_int(row.get("id"))): _int(row.get("realm"))
                    for row in phase_rows if row.get("id") is not None}
    layer_realms = {}
    for row in layer_rows:
        if row.get("id") is None:
            continue
        realm_id = phase_realms.get(str(_int(row.get("phase"))), 0)
        if realm_id:
            layer_realms[str(_int(row["id"]))] = realm_id
    return realm_names, layer_realms


def current_realm_id(obj, layer_realms):
    """存档当前层数 -> 境界 id（与 CombatModel / realm.scan 同口径）；不可判定返回 0。"""
    combat = ((obj or {}).get("playerModel") or {}).get("combat") or {}
    layer_id = _int(combat.get("cultivate_layer_id"))
    return _int((layer_realms or {}).get(str(layer_id))) if layer_id else 0
