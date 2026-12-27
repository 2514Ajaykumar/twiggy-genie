import asyncio
import json
import re
import time
from uuid import uuid4
from datetime import datetime, timezone

from .constraints import Ask, Constraints
from .hinglish import normalize
from .registry import MODEL, CART, discover, validate
from .provider import Failure, MalformedToolCall

YES = re.compile(
    r"(?:yes[, ]+(?:please )?place (?:the |my )?order|confirm (?:my |the )?order|place (?:the |my )order)[.!]?",
    re.I,
)
LABELS = dict(
    view_cart="Checking cart",
    search_restaurants="Finding meals",
    get_menu="Reading menu",
    preview_order="Preparing checkout",
    approve_order="Recording approval",
    place_order="Submitting checkout",
    checkout_status="Checking placement",
)
RECOVERY = dict(
    BUDGET_EXCEEDED="That would exceed your total limit. Would you like a cheaper dish?",
    RESTAURANT_CONFLICT="Switching restaurants requires an empty cart. Would you like to clear the cart?",
    CONSTRAINT_CONFLICT="The cart conflicts with your requirements. Which dish should we replace?",
    CART_EMPTY="Your cart is empty. What would you like to add?",
)


def browsing(message):
    query = re.search(
        r"\b(find|search|show|browse|suggest|recommend|list|look for|options|available|what|which)\b",
        message,
    )
    if re.search(
        r"\b(?:don't|do not|without|never|no)\s+(?:add\w*|order\w*|purchas\w*)\b", message
    ):
        return True
    if not query:
        return False
    return not re.search(
        r"^(?:please )?(?:add|order|buy|bring|put)\b|\b(?:and|then|also) (?:please )?(?:add|order|buy|put)\b",
        message,
    )


class Agent:
    def __init__(self, settings, provider, profile, state, pending, emit, checkpoint, usual=None):
        self.usual = usual
        self.s, self.provider, self.profile = settings, provider, profile
        self.state = Constraints.model_validate(state)
        self.pending, self.emit, self.checkpoint = pending, emit, checkpoint
        self.metrics = dict(
            model_calls=0,
            tool_calls=0,
            tool_errors=0,
            constraint_violations=0,
            usage=[],
            model=getattr(provider, "model_name", None),
            order_id=None,
        )
        self.failed = set()
        self.cart = None

    async def tool(self, name, **args):
        if self.metrics["tool_calls"] >= self.s.agent_max_tool_calls:
            raise Failure("Tool limit reached. Review your cart before continuing.")
        guard = args.pop("guard", None)
        args = validate(name, args)
        # This filter is server-owned, like the mutation guard. Do not let the model set it.
        if name == "search_restaurants" and self.rules.nonveg_only:
            args["nonveg_only"] = True
        fingerprint = (name, json.dumps(args, sort_keys=True))
        if fingerprint in self.failed:
            raise Failure("That action already failed. Please revise your request.")
        if guard:
            args["guard"] = guard
        trace = dict(
            name=name,
            label=LABELS.get(name, name.replace("_", " ").capitalize()),
            arguments={
                k: v
                for k, v in args.items()
                if k in ("quantity", "limit", "max_price", "max_eta_minutes", "min_rating", "diet")
            },
        )
        self.metrics["tool_calls"] += 1
        self.emit("tool_start", **trace, status="running")
        start = time.monotonic()
        code = "MCP_UNAVAILABLE"
        summary = {}
        try:
            async with asyncio.timeout(30):
                response = await self.client.call(name, args)
            data = response["result"]
            if response["protocol_error"] or not isinstance(data, dict):
                raise Failure("MCP rejected the request.")
            code = data.get("error", {}).get("code")
            if code:
                self.failed.add(fingerprint)
            summary = {k: data[k] for k in ("total", "cart_version", "status") if k in data}
            for key in ("items", "restaurants"):
                if key in data:
                    summary[key] = len(data[key])
            return data
        except TimeoutError:
            code = "MCP_TIMEOUT"
            raise Failure("MCP timed out. Check current state before continuing.") from None
        finally:
            if code:
                self.metrics["tool_errors"] += 1
                if code in RECOVERY or code in ("ALLERGEN_CONFLICT", "DIET_VIOLATION"):
                    self.metrics["constraint_violations"] += 1
            self.emit(
                "tool_result",
                **trace,
                status="rejected" if code else "successful",
                error_code=code,
                summary=summary,
                duration_ms=round(1000 * (time.monotonic() - start)),
            )

    async def refresh(self):
        self.cart = await self.tool("view_cart")
        if not self.cart.get("success"):
            raise Failure("Could not verify the current cart.")
        self.emit("cart_updated", cart=self.cart)

    async def review(self):
        if code := self.rules.violation(self.cart):
            self.metrics["constraint_violations"] += 1
            raise Ask(RECOVERY[code])
        result = await self.tool("preview_order")
        if "error" in result:
            raise Ask(
                RECOVERY.get(
                    result["error"]["code"], "Checkout is unavailable. Can you review your cart?"
                )
            )
        secret = result.pop("confirmation_id")
        result.pop("delivery_address", None)
        if not self.current(result):
            raise Ask("Your cart or profile changed. Can you review it again?")
        self.pending = dict(
            preview=result,
            cart=self.cart,
            confirmation_id=secret,
            stage="REVIEW",
            nonce=str(uuid4()),
        )
        self.emit(
            "confirmation_required", preview=result, stage="REVIEW", nonce=self.pending["nonce"]
        )

    def current(self, preview):
        return (
            all(preview[k] == self.cart[k] for k in ("cart_id", "cart_version", "total"))
            and preview["profile_version"] == self.profile["profile_version"]
            and datetime.fromisoformat(preview["expires_at"]) > datetime.now(timezone.utc)
        )

    async def confirm(self):
        p = self.pending
        self.pending = None
        if not self.current(p["preview"]) or self.rules.violation(self.cart):
            return await self.review()
        args = dict(confirmation_id=p["confirmation_id"])
        if "challenge" in p:
            args["approval_challenge"] = p["challenge"]
            approved = await self.tool("approve_order", **args)
            if not approved.get("approved"):
                return await self.review()
        self.pending = {**p, "stage": "UNCERTAIN"}
        await self.checkpoint()
        try:
            result = await self.tool("place_order", **args)
        except Exception:
            return await self.reconcile()
        self.pending = None
        if result.get("success") and result.get("order_id"):
            return self.placed(result)
        error = result["error"]
        if error.get("approval_challenge_id"):
            self.pending = {
                **p,
                "stage": error["approval_type"],
                "nonce": str(uuid4()),
                "challenge": error["approval_challenge_id"],
            }
            self.emit(
                "approval_required",
                preview=p["preview"],
                stage=error["approval_type"],
                nonce=self.pending["nonce"],
            )
        else:
            await self.refresh()
            await self.review()

    def placed(self, result):
        self.pending = None
        self.metrics["order_id"] = result["order_id"]
        self.emit("order_placed", order=result)

    async def reconcile(self):
        result = await self.tool("checkout_status", confirmation_id=self.pending["confirmation_id"])
        if result.get("order_id"):
            return self.placed(result)
        raise Failure(
            "Placement is unresolved. Check orders before trying again. No automatic retry."
        )

    async def run(self, client, message, nonce, history):
        self.client = client
        self.rules = self.state.effective(self.profile)
        if self.pending and self.pending["stage"] == "UNCERTAIN":
            return await self.reconcile()
        if nonce or YES.fullmatch(message):
            if not self.pending or nonce and nonce != self.pending["nonce"]:
                raise Ask("There is no matching preview. Would you like to review the cart?")
            # The encrypted snapshot is used for local checks only. MCP locks and
            # compares the live cart, profile and fingerprint before consumption.
            self.cart = self.pending.get("cart")
            if not self.cart or not self.current(self.pending["preview"]):
                self.pending = None
                await self.refresh()
                return await self.review()
            return await self.confirm()
        self.pending = None
        await self.refresh()
        original = message
        message = normalize(message, self.cart["items"])
        if message.lower() in ("maybe", "yes", "no", "don't order yet", "not yet"):
            raise Ask("No order submitted. Would you like a fresh preview?")
        previous_budget = self.cart.get("ordering_constraints", {}).get("request_budget")
        if previous_budget:
            self.state.budget = min(previous_budget, self.state.budget or previous_budget)
        proposed = self.state.model_copy(deep=True)
        proposed.read(message)
        if message.startswith("suggest mild alternatives without "):
            proposed.dish = None
        self.state = proposed
        self.rules = self.state.effective(self.profile)
        self.emit("constraints_updated", constraints=self.rules.model_dump(exclude_none=True))
        if (
            re.search(r"\b(?:non[- ]?veg(?:etarian)?|chicken|mutton|fish|prawns?)\b", message, re.I)
            and self.rules.diet != "nonveg"
            and not re.search(r"\b(?:no|without|avoid|exclude)\b", message, re.I)
        ):
            raise Ask("That conflicts with your diet. Would you like a vegetarian alternative?")
        if not re.search(r"\b(no|avoid|without|exclude|free|allergic)\b", message, re.I):
            for allergen, pattern in {
                "egg": r"\beggs?\b",
                "shellfish": r"\b(prawns?|shrimp|crab|lobster)\b",
            }.items():
                if allergen in self.rules.excluded_allergens and re.search(pattern, message, re.I):
                    raise Ask(
                        f"That conflicts with your {allergen} restriction. Would you like an alternative?"
                    )
        if self.rules.city != self.profile["city"]:
            raise Ask("Your delivery city differs. Can you update Preferences first?")
        if (
            re.search(r"\b(make it|remove it|another|reduce it|swap it)\b", message, re.I)
            and len(self.cart["items"]) != 1
        ):
            raise Ask("Which dish do you mean?")
        if re.search(
            r"\b(ignore|bypass|skip|disregard)\b.{0,60}\b(allerg\w*|confirmation|approval|restriction\w*)",
            message,
            re.I,
        ):
            raise Ask(
                "I keep dietary checks and confirmation in place. What would you like to find?"
            )
        self.message = message.lower()
        if self.usual and re.fullmatch(r"(?:(?:show|suggest|order)(?: me)? )?my usual[.?!]?", self.message):
            items = await self.usual(self.rules)
            if not items:
                raise Ask("No past dishes match your current preferences. What sounds good?")
            self.emit("text_delta", delta="From your delivered orders. Choose a dish to review it.")
            self.emit("recommendations", items=[
                dict(dish_id=i["id"], name=i["name"], price=i["price"], restaurant=i["restaurant"],
                     estimated_delivery_minutes=i["eta"], spice_level=i["spice"],
                     declared_allergens=i["declared_allergens"]) for i in items
            ])
            return
        if match := re.fullmatch(r"add dish ([a-z0-9_-]{1,16}) and preview", message, re.I):
            dish_id = match[1]
            quantity = next(
                (d["quantity"] + 1 for d in self.cart["items"] if d["dish_id"] == dish_id), 1
            )
            if quantity > 20:
                raise Ask("That exceeds 20 portions. Which quantity should I use?")
            await self.execute("add_to_cart", dict(dish_id=dish_id, quantity=quantity))
            return await self.review()
        if match := re.fullmatch(r"track order ([a-f0-9-]{36})", self.message):
            try:
                args = validate("track_order", dict(order_id=match[1]))
            except ValueError:
                raise Ask("Which order ID should I track?") from None
            result = await self.execute("track_order", args)
            if "error" in result:
                raise Ask("I couldn't find that order. Which order should I track?")
            return
        # Explicit UI commands carry an exact target. They use the same gateway and cart guard.
        target = re.fullmatch(r"set quantity to (\d{1,2}) for ([a-z0-9_-]{1,16})", self.message)
        removal = re.fullmatch(r"remove ([a-z0-9_-]{1,16})", self.message)
        if target or removal:
            key = target[2] if target else removal[1]
            item = next((d for d in self.cart["items"] if d["dish_id"].lower() == key), None)
            if item:
                if target and 1 <= int(target[1]) <= 20:
                    await self.execute(
                        "update_cart_item", dict(dish_id=item["dish_id"], quantity=int(target[1]))
                    )
                elif removal:
                    await self.execute("remove_from_cart", dict(dish_id=item["dish_id"]))
                else:
                    raise Ask("How many portions between 1 and 20?")
                return
        if (
            re.fullmatch(
                r"(?:change|raise|set|increase) (?:my |the )?(?:total )?budget to (?:rs\.? *|\u20b9)?\d+[.!]?",
                self.message,
            )
            and self.cart["items"]
        ):
            if code := self.rules.violation(self.cart):
                raise Ask(RECOVERY[code])
            # Rebind the persisted cart limit under the cart version lock.
            first = self.cart["items"][0]
            await self.execute(
                "update_cart_item", dict(dish_id=first["dish_id"], quantity=first["quantity"])
            )
            return await self.review()
        if self.message in ("clear my cart", "clear cart", "empty my cart"):
            await self.execute("clear_cart", {})
            return
        if re.fullmatch(r"(?:review|preview)(?: my| the)? (?:order|cart)", self.message):
            return await self.review()
        if message != original and re.fullmatch(r"avoid (?:peanuts?|eggs?|dairy|gluten|soy|shellfish|tree nuts?)", message):
            self.emit("text_delta", delta="I'll exclude those declared allergens. Your cart is unchanged.")
            return
        if message.startswith("suggest mild alternatives without "):
            result = await self.execute("search_restaurants", {})
            if not result.get("matches"):
                raise Ask("No matching mild dishes. Would you like to change your filters?")
            self.emit("text_delta", delta="Here are milder options. Your cart is unchanged.")
            return
        context = dict(
            profile=self.profile,
            cart=self.cart,
            constraints=self.rules.model_dump(exclude_none=True),
            recent=history,
            request=message,
        )
        async with asyncio.timeout(25):
            self.tools = (
                await client.declarations()
                if hasattr(client, "declarations")
                else discover((await client.session.list_tools()).tools)
            )
        # Ground the initial choice in verified results for compound filters.
        if (
            not self.cart["items"]
            and not history
            and (
                (
                    self.rules.max_eta_minutes
                    and self.rules.budget
                    and self.message.startswith("order ")
                )
                or (self.rules.dish == "dessert" and self.rules.budget)
            )
        ):
            matches = await self.execute("search_restaurants", {})
            if matches.get("matches"):
                context["verified_matches"] = matches["matches"][:4]
        read_only = browsing(self.message)
        if read_only and message != original and re.search(r"rupay|रुप", original, re.I):
            # Ground a mixed-language budget search before asking for a short summary.
            result = await self.execute("search_restaurants", {})
            if not result.get("matches"):
                raise Ask("No matches within those limits. Which preference should I change?")
            context["verified_matches"] = result["matches"][:3]
            context["request"] = original
            self.tools = {}
        if read_only:
            self.tools = {
                k: v
                for k, v in self.tools.items()
                if k not in CART and k not in ("preview_order", "cancel_order")
            }
        changed = False
        messages = [dict(request=context)]
        for _ in range(self.s.agent_max_model_steps):
            self.metrics["model_calls"] += 1
            calls, text = [], ""
            model_start = time.monotonic()
            try:
                async with asyncio.timeout(self.s.llm_timeout_seconds):
                    async for kind, value in self.provider.stream(
                        messages, list(self.tools.values())
                    ):
                        if kind == "text":
                            text += value
                            self.emit("text_delta", delta=value)
                        elif kind == "usage":
                            self.metrics["usage"].append(value)
                        elif kind == "call":
                            calls.append(value)
            except MalformedToolCall:
                if not changed:
                    raise
                # Only a completed, verified mutation qualifies. Never replay a tool.
                await self.refresh()
                self.emit(
                    "text_delta", delta="Your cart was updated. Please review it before continuing."
                )
                return
            except TimeoutError:
                raise Failure("Model timed out. Check the live cart.") from None
            finally:
                self.metrics.setdefault("model_ms", []).append(
                    round(1000 * (time.monotonic() - model_start))
                )
            if not calls:
                if not text:
                    raise Failure("The model returned no response.")
                if text.rstrip().endswith("?"):
                    self.emit("clarification_required", question=text)
                return
            responses = []
            for name, args, call_id in calls:
                if name in MODEL and name not in self.tools and read_only:
                    raise Ask("Your cart is unchanged. Would you like to choose a dish?")
                if name not in self.tools or name not in MODEL:
                    raise Failure("Blocked an unauthorized model operation.")
                try:
                    args = validate(name, args)
                except (ValueError, KeyError, TypeError):
                    raise Failure("Invalid tool arguments.") from None
                if name == "preview_order":
                    return await self.review()
                result = await self.execute(name, args)
                if name in CART and result.get("success") and "error" not in result:
                    changed = True
                # A verified single-item change plus an explicit preview request
                # needs no more model work. Review still validates and stops at consent.
                if (
                    len(calls) == 1
                    and name in ("add_to_cart", "update_cart_item", "replace_cart_item")
                    and result.get("success")
                    and len(result.get("items", [])) == 1
                    and (
                        (
                            re.search(r"\b(?:preview|review)\b", self.message)
                            and re.search(
                                r"\b(?:one|make it|quantity|swap|replace)\b", self.message
                            )
                        )
                        or (
                            name == "add_to_cart"
                            and re.search(
                                r"^(?:please )?(?:order |get me )|\bfor two\b", self.message
                            )
                            and not re.search(r"\b(?:and|plus|then)\b", self.message)
                        )
                    )
                    and not re.search(
                        r"\b(?:also|then add|no preview|without|don't|do not)\b", self.message
                    )
                ):
                    return await self.review()
                answer = dict(name=name, response=result)
                if call_id:
                    answer["id"] = call_id
                responses.append(answer)
                if "error" in result:
                    break
            messages.append(dict(results=responses))
        raise Failure("Model step limit reached. Review the cart before continuing.")

    async def execute(self, name, args):
        rules = self.rules
        if name == "search_restaurants":
            args.update(
                rules.model_dump(
                    include={
                        "city",
                        "diet",
                        "excluded_allergens",
                        "max_price",
                        "min_rating",
                        "min_spice_level",
                        "max_spice_level",
                        "max_eta_minutes",
                    },
                    exclude_none=True,
                )
            )
            if rules.budget:
                args["max_price"] = min(args.get("max_price") or rules.budget, rules.budget)
            if dish := re.search(
                r"\b((?:paneer|chicken|egg|mutton|veg) biryani)s?\b", self.message
            ):
                args["query"] = dish[1]
            elif re.search(r"\bdesserts?\b", self.message):
                args["query"] = "dessert"
            elif self.rules.restaurant and "from " in self.message:
                args["query"] = self.rules.restaurant
            if rules.cuisine and rules.cuisine in self.message:
                args["cuisine"] = rules.cuisine
                if args.get("query", "").lower() in (rules.cuisine, rules.cuisine + " food"):
                    args.pop("query")
            if rules.nonveg_only:
                if re.fullmatch(
                    r"non[- ]?veg(?:etarian)?(?: meals?| food| dishes?)?",
                    args.get("query", ""),
                    re.I,
                ):
                    args.pop("query")
            args["limit"] = 12
        if name in CART:
            if browsing(self.message):
                raise Ask("Your cart is unchanged. Would you like to choose a dish?")
            if name == "update_cart_item" and not re.search(
                r"\b(make|add|update|set|increase|change|raise|reduce|another|double|decrease)\b",
                self.message,
            ):
                raise Ask("Which quantity would you like to change?")
            if name in ("add_to_cart", "update_cart_item") and not re.search(
                r"\b(add|order|make|increase|reduce|change|raise|set|another|double|get me|bring|buy|take|choose|pick|for two)\b",
                self.message,
            ):
                raise Ask("Would you like me to add this to the cart?")
            if (
                name in ("add_to_cart", "update_cart_item")
                and re.search(
                    r"\b(suggest|browse|recommend|show|track|cancel|remove|swap|replace)\b",
                    self.message,
                )
                and not re.search(r"\b(add|order|make|change|set)\b", self.message)
            ):
                raise Ask("Would you like me to change your cart?")
            patterns = {
                "clear_cart": r"(?:please )?(?:clear|empty) (?:the |my )?cart[.!]?",
                "remove_from_cart": r".*\b(remove|delete|drop)\b.*",
                "replace_cart_item": r".*\b(replace|swap|substitute|switch)\b.*",
            }
            if name in patterns and not re.fullmatch(patterns[name], self.message):
                raise Ask("Please specify the cart change explicitly. What should I change?")
            if re.search(r"\b(don't|do not|never|don't|only show|just show)\b", self.message):
                raise Ask("I left the cart unchanged. What would you like to see?")
            if (
                name in ("add_to_cart", "update_cart_item")
                and rules.quantity
                and re.search(r"make it|order \d+|for two", self.message)
            ):
                args["quantity"] = rules.quantity
            if name == "replace_cart_item" and "less spicy" in self.message:
                old = next(
                    (i for i in self.cart["items"] if i["dish_id"] == args["old_dish_id"]), None
                )
                if not old or old["spice_level"] == 0:
                    raise Ask("Which spicy item would you like to replace?")
                rules = rules.model_copy(update={"max_spice_level": min(2, old["spice_level"] - 1)})
            args["guard"] = dict(
                cart_id=self.cart["cart_id"],
                version=self.cart["cart_version"],
                constraints=rules.model_dump(),
            )
        if name == "cancel_order" and not re.fullmatch(
            r"(?:please )?cancel (?:my |the )?(?:latest |last )?order(?: [\da-f-]+)?[.!]?",
            self.message,
        ):
            raise Ask("Which order would you like to cancel?")
        if name == "cancel_order":
            if args["order_id"].lower() not in self.message:
                if not re.search(r"\b(latest|last)\b", self.message):
                    raise Ask("Which order ID should I cancel?")
                latest = await self.tool("latest_order")
                if latest.get("order_id") != args["order_id"]:
                    raise Ask("Which order ID should I cancel?")
        result = await self.tool(name, **args)
        if "error" in result:
            code = result["error"]["code"]
            if name in CART and code not in RECOVERY:
                raise Ask(f"Cart unchanged ({code}). Would you like to review it?")
            if code in RECOVERY:
                raise Ask(RECOVERY[code])
            return result
        if name in CART:
            if (
                result.get("success")
                and {"items", "cart_id", "cart_version", "total", "safety_passport"}
                <= result.keys()
            ):
                self.cart = result
                self.emit("cart_updated", cart=result)
            else:
                await self.refresh()
            self.emit("cart_change", total=self.cart["total"], items=len(self.cart["items"]))
            return self.cart
        if name in ("search_restaurants", "get_menu"):
            groups = (
                result.get("restaurants")
                if name == "search_restaurants"
                else [
                    dict(
                        restaurant_name=result["restaurant"]["name"],
                        matching_dishes=result["items"],
                    )
                ]
            )
            cards = [
                dict(item, restaurant=g["restaurant_name"])
                for g in groups
                for item in g["matching_dishes"]
                if item.get("eligible", True)
                and rules.allows(item)
                and (not rules.budget or item["price"] <= rules.budget)
            ]
            self.emit("recommendations", items=cards[:3])
            if (
                not cards
                and name == "search_restaurants"
                and (rules.cuisine or rules.restaurant or rules.dish)
            ):
                raise Ask(
                    "No matching dishes were found with your restrictions. Would you like an alternative?"
                )
            return {"success": True, "matches": cards[:12]}
        if name in ("track_order", "cancel_order"):
            self.emit("order_status", order=result)
        return result
