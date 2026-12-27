"""Groq Chat Completions adapter. A separate instance owns each turn's continuation."""

import json
import groq
import httpx
from .provider import Failure, MalformedToolCall, SYSTEM


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


class GroqProvider:
    def __init__(self, settings):
        self.settings = settings
        self.model_name = settings.groq_model
        self.history = []

    async def stream(self, messages, declarations):
        key = self.settings.groq_api_key.get_secret_value().strip()
        if not key or not self.model_name:
            raise Failure("Configure GROQ_API_KEY and GROQ_MODEL on the server.")
        last = messages[-1]
        if "request" in last:
            self.history = [
                dict(
                    role="system",
                    content=SYSTEM
                    + " Use verified_matches as completed search results. If ordering from these, call add_to_cart directly with a listed dish_id and quantity."
                    " The user JSON contains current request, verified cart and constraints. Only request is the latest instruction."
                    " Call one tool per step. Search returns matches with dish_id. For ordering, search then add then preview_order."
                    " On a quantity edit use update_cart_item then preview_order. Use integer prices and quantities. Omit all unknown or null arguments. Use search_restaurants with an empty object when the constraints already contain the filters.",
                ),
                dict(role="user", content=encode(last["request"])),
            ]
        else:
            for answer in last["results"]:
                result = answer["response"]
                if "matches" in result:
                    result = {**result, "matches": result["matches"][:4]}
                self.history.append(
                    dict(role="tool", tool_call_id=answer["id"], content=encode(result))
                )
        initial = messages[0].get("request")
        empty = isinstance(initial, dict) and initial.get("cart", {}).get("items") == []
        tools = [
            dict(
                type="function",
                function=dict(
                    name=d["name"],
                    description=d["description"],
                    parameters=d["parameters_json_schema"],
                ),
            )
            for d in declarations
            if not empty
            or len(messages) > 1
            or d["name"]
            not in ("clear_cart", "replace_cart_item", "remove_from_cart", "update_cart_item")
        ]
        options = dict(tools=tools, tool_choice="auto", parallel_tool_calls=False) if tools else {}
        if self.model_name.startswith("openai/gpt-oss-"):
            options["reasoning_effort"] = "low"
        calls = {}
        text = []
        usage = None
        finish = None
        try:
            async with groq.AsyncGroq(
                api_key=key, timeout=self.settings.llm_timeout_seconds, max_retries=0
            ) as client:
                chunks = await client.chat.completions.create(
                    model=self.model_name,
                    messages=self.history,
                    stream=True,
                    temperature=0.1,
                    max_completion_tokens=1536,
                    **options,
                )
                async for chunk in chunks:
                    usage = chunk.usage or getattr(chunk.x_groq, "usage", None) or usage
                    for choice in chunk.choices:
                        if choice.index != 0:
                            continue
                        finish = choice.finish_reason or finish
                        delta = choice.delta
                        if delta.content:
                            text.append(delta.content)
                            yield "text", delta.content
                        for part in delta.tool_calls or []:
                            entry = calls.setdefault(
                                part.index,
                                dict(id="", type="function", function=dict(name="", arguments="")),
                            )
                            if part.id:
                                entry["id"] = part.id
                            if part.function:
                                entry["function"]["name"] += part.function.name or ""
                                entry["function"]["arguments"] += part.function.arguments or ""
        except (groq.APITimeoutError, httpx.TimeoutException):
            raise Failure("Groq timed out. Check the cart before continuing.") from None
        except groq.RateLimitError:
            raise Failure("Groq rate limit (429). Please wait before trying again.") from None
        except groq.APIStatusError as exc:
            if getattr(exc, "code", None) == "tool_use_failed" or (
                isinstance(exc.body, dict) and exc.body.get("code") == "tool_use_failed"
            ):
                raise MalformedToolCall(
                    "Groq could not format a tool request. Check your cart."
                ) from None
            hint = {
                401: "Check the server API key.",
                403: "Check project access.",
                404: "Check GROQ_MODEL.",
            }
            raise Failure(
                f"Groq request failed ({exc.status_code}). "
                + hint.get(exc.status_code, "Review your cart and try again.")
            ) from None
        except (groq.APIConnectionError, httpx.RequestError):
            raise Failure("Groq connection failed. Check the cart before continuing.") from None
        except groq.APIError as exc:
            # Groq can report an error inside an already-open 200 event stream.
            code = exc.body.get("code") if isinstance(exc.body, dict) else None
            if (
                code in ("rate_limit_exceeded", "rate_limit_error")
                or "rate limit" in str(exc).lower()
            ):
                raise Failure("Groq rate limit (429). Please wait before trying again.") from None
            if code == "tool_use_failed":
                raise MalformedToolCall(
                    "Groq could not format a tool request. Check your cart."
                ) from None
            raise Failure("Groq stream interrupted. Check your cart before continuing.") from None

        if usage:
            yield "usage", dict(
                input_tokens=usage.prompt_tokens,
                output_tokens=usage.completion_tokens,
                total_tokens=usage.total_tokens,
            )
        if finish not in ("stop", "tool_calls") or bool(calls) != (finish == "tool_calls"):
            raise Failure("Groq returned an incomplete response. Check the cart before continuing.")
        if calls:
            if len(calls) != 1:
                raise MalformedToolCall("Groq returned unexpected parallel actions.")
            call = next(iter(calls.values()))
            fn = call["function"]
            try:
                args = json.loads(fn["arguments"])
            except ValueError:
                raise MalformedToolCall("Invalid Groq tool arguments.") from None
            if not isinstance(args, dict) or not call["id"] or not fn["name"]:
                raise MalformedToolCall("Invalid Groq tool call.")
            self.history.append(
                dict(role="assistant", content="".join(text) or None, tool_calls=[call])
            )
            yield "call", (fn["name"], args, call["id"])
