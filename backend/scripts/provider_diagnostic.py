"""No customer data, no retries, no raw provider errors."""

import json
import logging
import sys
import httpx
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from google import genai
from google.genai import types
from app.core.config import Settings


def classify(exc):
    code = getattr(exc, "code", None)
    msg = str(getattr(exc, "message", "")).lower()
    if "billing" in msg or "free tier" in msg:
        return "billing", "Use a project with generation access or review billing in Google AI Studio."
    if code == 401 or "api key" in msg or "api_key_invalid" in msg:
        return "credentials", "Check the server key and key restrictions."
    if code == 429:
        return "rate_limit", "Check project quota and wait."
    if code in (403, 404):
        return "access", "Check model availability, region and permissions."
    if code in (400, 405, 501) or isinstance(exc, ValueError):
        return "capability", "Check model and schema support for this operation."
    if isinstance(exc, (OSError, httpx.RequestError)):
        return "network", "Check network, proxy and timeout."
    if code is None:
        return "diagnostic", "Check installed SDK compatibility and client configuration."
    return "provider", "Check provider availability."


def diagnose(settings, factory=genai.Client):
    key = settings.gemini_api_key.get_secret_value().strip()
    model = settings.gemini_model.strip()
    report = dict(
        model=model if not key or key not in model else "[redacted]", configured=bool(key and model)
    )
    for stage in ("discovery", "text", "function", "continuation", "stream", "usage"):
        report[stage] = "skipped"
    if not key or not model:
        report["action"] = "Configure GEMINI_API_KEY and GEMINI_MODEL."
        return report
    stage = "discovery"
    stats = {}

    def usage(response):
        if meta := response.usage_metadata:
            stats[stage] = dict(
                input=meta.prompt_token_count,
                output=meta.candidates_token_count,
                total=meta.total_token_count,
            )

    def passed(**kw):
        report[stage] = dict(ok=True, ms=round(1000 * (perf_counter() - start)), **kw)

    start = perf_counter()
    try:
        with factory(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=settings.llm_timeout_seconds * 1000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        ) as client:
            found = any(
                m.name.removeprefix("models/") == model.removeprefix("models/")
                for m in client.models.list()
            )
            passed(listed=found)
            stage = "text"
            start = perf_counter()
            result = client.models.generate_content(model=model, contents="Reply ready.")
            usage(result)
            if not result.text:
                raise ValueError()
            passed(version=result.model_version)
            stage = "function"
            start = perf_counter()
            prompt = types.Content(
                role="user", parts=[types.Part(text="Call get_test_value and report the number.")]
            )
            config = types.GenerateContentConfig(
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                tools=[
                    types.Tool(
                        function_declarations=[
                            types.FunctionDeclaration(
                                name="get_test_value", description="Read a test number"
                            )
                        ]
                    )
                ],
                tool_config=types.ToolConfig(
                    function_calling_config=types.FunctionCallingConfig(mode="ANY")
                ),
            )
            result = client.models.generate_content(model=model, contents=[prompt], config=config)
            usage(result)
            if (
                not result.function_calls
                or len(result.function_calls) != 1
                or result.function_calls[0].name != "get_test_value"
            ):
                raise ValueError()
            passed()
            stage = "continuation"
            start = perf_counter()
            response = types.Part(
                function_response=types.FunctionResponse(
                    name="get_test_value", id=result.function_calls[0].id, response={"value": 731}
                )
            )
            config.tool_config.function_calling_config.mode = "NONE"
            result = client.models.generate_content(
                model=model,
                contents=[
                    prompt,
                    result.candidates[0].content,
                    types.Content(role="user", parts=[response]),
                ],
                config=config,
            )
            usage(result)
            if "731" not in (result.text or ""):
                raise ValueError()
            passed()
            stage = "stream"
            start = perf_counter()
            chunks = 0
            for part in client.models.generate_content_stream(model=model, contents="Reply ready."):
                usage(part)
                chunks += bool(part.text)
            if not chunks:
                raise ValueError()
            passed(chunks=chunks)
    except Exception as exc:
        category, action = classify(exc)
        report[stage] = dict(
            ok=False,
            code=getattr(exc, "code", None),
            category=category,
            action=action,
            ms=round(1000 * (perf_counter() - start)),
        )
    if stats:
        report["usage"] = stats
    return report


async def diagnose_groq(settings):
    from app.agent.groq_provider import GroqProvider
    from app.agent.provider import Failure

    provider = GroqProvider(settings)
    report = {"provider": "groq", "model": provider.model_name}
    declaration = dict(
        name="read_number",
        description="Return a test number",
        parameters_json_schema=dict(type="object", properties={}),
    )
    stage = "text"

    async def probe(message, tools):
        start = perf_counter()
        chunks = []
        calls = []
        info = {}
        async for kind, data in provider.stream([message], tools):
            if kind == "usage":
                info["usage"] = data
            elif kind == "call":
                calls.append(data)
            elif kind == "text":
                chunks.append(data)
        report[stage] = dict(
            **info, ms=round((perf_counter() - start) * 1000), chunks=len(chunks), calls=len(calls)
        )
        return "".join(chunks), calls

    try:
        text, _ = await probe(dict(request={"request": "Say hello in a single short sentence."}), [])
        if not text.strip():
            raise Failure("Missing text.")
        stage = "function"
        _, calls = await probe(
            dict(request={"request": "Use read_number now and report its exact number."}), [declaration]
        )
        if len(calls) != 1 or calls[0][:2] != ("read_number", {}):
            raise Failure("Missing test call.")
        stage = "continuation"
        text, _ = await probe(
            dict(results=[dict(name="read_number", id=calls[0][2], response={"value": 731})]),
            [declaration],
        )
        if "731" not in text:
            raise Failure("Continuation did not use the test result.")
        report["ok"] = True
    except Failure as exc:
        report.update(ok=False, stage=stage, error=str(exc))
    return report


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    settings = Settings()
    if settings.llm_provider == "groq":
        import asyncio

        result = asyncio.run(diagnose_groq(settings))
        print(json.dumps(result))
        sys.exit(0 if result["ok"] else 1)
    report = diagnose(settings)
    print(json.dumps(report, indent=2))
    sys.exit(0 if isinstance(report["stream"], dict) and report["stream"]["ok"] else 1)
