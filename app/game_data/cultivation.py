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
