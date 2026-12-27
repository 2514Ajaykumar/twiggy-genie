from uuid import UUID
from pydantic import BaseModel
from app.mcp.server import (
    SearchInput,
    MenuInput,
    CartUpdateInput,
    DishInput,
    OrderInput,
    ReplaceCartInput,
    ConfirmationInput,
    ApprovalInput,
)
from .constraints import Ask

CART = {
    "add_to_cart": CartUpdateInput,
    "update_cart_item": CartUpdateInput,
    "replace_cart_item": ReplaceCartInput,
    "remove_from_cart": DishInput,
    "clear_cart": BaseModel,
}
MODEL = {
    **CART,
    "search_restaurants": SearchInput,
    "get_menu": MenuInput,
    "view_cart": BaseModel,
    "preview_order": BaseModel,
    "latest_order": BaseModel,
    "track_order": OrderInput,
    "cancel_order": OrderInput,
}
INTERNAL = {
    "place_order": ConfirmationInput,
    "checkout_status": ConfirmationInput,
    "approve_order": ApprovalInput,
}


def schema(value):
    if "anyOf" in value:
        choices = [x for x in value["anyOf"] if x.get("type") != "null"]
        if len(choices) != 1:
            raise ValueError("Ambiguous schema")
        return schema(choices[0])
    result = {
        k: v for k, v in value.items() if k in ("type", "enum", "description", "minimum", "maximum")
    }
    if "items" in value:
        result["items"] = schema(value["items"])
    return result


def discover(tools):
    result = {}
    for tool in tools:
        if tool.name not in MODEL:
            continue
        fields = MODEL[tool.name].model_fields
        source = tool.inputSchema
        props = {k: schema(v) for k, v in source.get("properties", {}).items() if k in fields}
        if not set(source.get("required", [])) <= props.keys():
            continue
        params = dict(type="object", properties=props, required=source.get("required", []))
        result[tool.name] = dict(
            name=tool.name, description=tool.description, parameters_json_schema=params
        )
    return result


def validate(name, args):
    model = (MODEL | INTERNAL).get(name)
    if not model or not isinstance(args, dict) or args.keys() - model.model_fields.keys():
        raise Ask("That operation or argument isn't allowed. What would you like to change?")
    if model is BaseModel:
        return {}
    if model is OrderInput:
        UUID(args["order_id"])
    return model.model_validate(args, strict=True).model_dump(exclude_none=True, exclude_unset=True)
