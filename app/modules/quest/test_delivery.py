from .delivery import requirements, with_inventory, delivery_index


def test_delivery_args_and_bag():
    def val(i):
        return ["int", {"value": i}]

    def call(name, *args):
        return {"func": ["index", {"index": ["string", {"value": name}]}], "args": list(args)}

    active = call("npc提交物品", val(8), val(21), val(4))
    assert list(requirements(active)) == [(True, 21, 4, 8)]
    assert list(requirements(call("收集物品", ["variable", {}], val(1)))) == [(False, None, 1, 0)]
    pair = ["list", {"elements": [val(2), val(3)]}]
    assert list(requirements(call("提交物品列表", pair, pair))) == [(True, 2, 2, 0), (True, 3, 3, 0)]
    deliveries = delivery_index({
        "tbquesttype": [{"id": 9, "text": "[Main Story]"}],
        "tbquest": {"rows": [{"id": 7, "type": 9, "objectives": [{"submitFlowId": 2}]},
                             {"id": 8, "type": 9, "objectives": [{"activeFlowId": 3}]}]},
        "tbgameactionflow": [{"id": 2, "action": active},
                             {"id": 3, "action": call("收集物品", val(21), val(4))}]})
    assert list(deliveries) == ["7"]
    result = with_inventory(deliveries, {"bag": {"items": [
        {"item_id": 21, "count": 2}, [1, {"item_id": 21, "num": 1}],
        {"item_id": 21, "count": 6, "is_equipped": True}]}})
    assert result["7"]["targets"][0]["needs"][0]["have"] == 3
    assert "have" not in deliveries["7"]["targets"][0]["needs"][0]


def test_required_commission_excludes_negative_and_alternative_branches():
    from importlib import import_module
    build = import_module("app.modules.quest.build")
    first, other = {"leaf": {"quest": 1}}, {"leaf": {"quest": 2}}
    tree = {"op": "and", "children": [first, {"op": "not", "children": [other]},
                                       {"op": "or", "children": [other, first]}]}
    assert list(build._required_leaves(tree)) == [first["leaf"]]


def test_mixed_bag_slot_keys_and_equipped_items():
    data = {"a": {"targets": [{"needs": [{"id": 7}]}]}}
    player = {"bag": {"items": [[7, {"count": 88}], [2, {"itemId": 7, "isEquipped": True}],
                               [3, {"item_id": 7, "num": 3}]]}}
    assert with_inventory(data, player)["a"]["targets"][0]["needs"][0]["have"] == 3


def test_delivery_status_uses_save_even_for_main_quest():
    from importlib import import_module
    scan = import_module("app.modules.quest.scan").scan
    tasks = {str(k): {"id": k, "targets": []} for k in (1, 2, 3)}
    player = {"questComponent": {"quests": {"1": {"state": 3}, "2": {"state": 1}}}}
    data = scan({"playerModel": player}, {"deliveries": tasks})["deliveries"]
    assert data["1"]["done"] and not data["1"]["active"]
    assert data["2"]["active"] and not data["2"]["done"]
    assert data["3"]["status"] == "unknown"
