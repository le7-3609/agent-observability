
"""The customer-service agent: a model, five tools, and a loop.

Every LLM call and tool call is also recorded as a Step
(time, tokens, cost, status).
"""

import hashlib
import json
import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from langfuse import propagate_attributes

from agent.config import LIVE, LLM_BACKEND, RELEASE, Clock
from agent.kb import KnowledgeBase
from agent.llm import make_llm
from agent.pricing import cost_details
from agent.prompts import SYSTEM
from agent.tools import TOOLS, ToolContext, ToolError, run_tool
from agent.tracing import get_langfuse


# ---- Settings for step 5 -------------------------------------

MAX_STEPS = 12
REPEAT_GUARD = False
PROMPT_CACHING = False

# -------------------------------------------------------------

_KB = None


def knowledge_base() -> KnowledgeBase:
    global _KB
    if _KB is None:
        _KB = KnowledgeBase()
    return _KB


@dataclass
class Step:
    kind: str
    name: str
    started_at: float
    duration_ms: float
    status: str = "ok"
    error: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cost_usd: float = 0.0
    args: str = ""
    args_hash: str = ""

    # Used by seed_demo.py to rebuild traces
    output: object = None
    usage: dict = field(default_factory=dict)
    ttft: float = 0.0
    n_messages: int = 0


@dataclass
class TurnResult:
    answer: str
    started_at: float
    duration_ms: float
    steps: list[Step]
    trace_id: str | None = None
    stopped_by_guard: bool = False

    @property
    def cost_usd(self) -> float:
        return round(sum(s.cost_usd for s in self.steps), 8)

    @property
    def tool_errors(self) -> int:
        return sum(
            1 for s in self.steps
            if s.kind == "tool" and s.status == "error"
        )


@dataclass
class Conversation:
    user_id: str
    id: str = field(
        default_factory=lambda: "conv_" + uuid.uuid4().hex[:12]
    )
    channel: str = "web"
    messages: list[dict] = field(default_factory=list)
    turns: int = 0


def _ts(t: float) -> datetime:
    return datetime.fromtimestamp(t, tz=timezone.utc)


class Agent:

    def __init__(
        self,
        backend: str = LLM_BACKEND,
        clock: Clock = LIVE,
        rng: random.Random | None = None,
        tool_ctx: ToolContext | None = None,
        release: str = RELEASE,
        langfuse=None,
    ):
        self.clock = clock
        self.rng = rng or random.Random()

        self.llm = make_llm(
            backend,
            clock=clock,
            rng=self.rng,
        )

        self.tool_ctx = tool_ctx or ToolContext(
            kb=knowledge_base(),
            clock=clock,
            rng=self.rng,
        )

        self.release = release
        self.lf = (
            langfuse if langfuse is not None
            else get_langfuse()
        )

    # ---- Step 2a: Agent observation -------------------------

    def run_turn(
        self,
        conv: Conversation,
        user_text: str,
    ) -> TurnResult:

        conv.turns += 1
        conv.messages.append({
            "role": "user",
            "content": user_text,
        })

        with propagate_attributes(
            user_id=conv.user_id,
            session_id=conv.id,
            tags=[self.release],
        ):
            with self.lf.start_as_current_observation(
                name="turn",
                as_type="agent",
                input=user_text,
                metadata={
                    "channel": conv.channel,
                    "turn": conv.turns,
                },
            ) as span:

                result = self._loop(conv)

                span.update(output=result.answer)

                result.trace_id = getattr(span, "trace_id", None)

        return result

    # ---- Agent loop -----------------------------------------

    def _loop(self, conv: Conversation) -> TurnResult:

        start = self.clock.now()

        self._steps: list[Step] = []
        self._failures: dict[str, int] = {}

        answer, stopped = "", False

        for _ in range(MAX_STEPS):

            resp = self._call_llm(conv)

            conv.messages.append({
                "role": "assistant",
                "content": resp.content,
            })

            tool_uses = [
                b for b in resp.content
                if b.get("type") == "tool_use"
            ]

            if not tool_uses:
                answer = " ".join(
                    b["text"] for b in resp.content
                    if b.get("type") == "text"
                )
                break

            results = []

            for block in tool_uses:

                name = block["name"]
                args = block["input"]

                output, error = self._exec_tool(name, args)

                results.append({
                    "type": "tool_result",
                    "tool_use_id": block["id"],
                    "content": output,
                    **({"is_error": True} if error else {}),
                })

            conv.messages.append({
                "role": "user",
                "content": results,
            })

        else:
            stopped = True

            answer = (
                "מצטערת, נתקלתי בבעיה ולא הצלחתי להשלים "
                "את הבקשה. אפשר לפנות למוקד בטלפון *8000."
            )

            conv.messages.append({
                "role": "assistant",
                "content": [
                    {"type": "text", "text": answer}
                ],
            })

        end = self.clock.now()

        return TurnResult(
            answer=answer,
            started_at=start,
            duration_ms=round((end - start) * 1000, 1),
            steps=self._steps,
            stopped_by_guard=stopped,
        )

    # ---- Step 2b: Generation observation --------------------

    def _call_llm(self, conv: Conversation):

        t0 = self.clock.now()

        step = Step(
            kind="llm",
            name=self.llm.model,
            started_at=t0,
            duration_ms=0,
            n_messages=len(conv.messages),
        )

        self._steps.append(step)

        with self.lf.start_as_current_observation(
            name="generation",
            as_type="generation",
            input=conv.messages,
            model=self.llm.model,
        ) as gen_span:

            resp = self.llm.complete(
                SYSTEM,
                conv.messages,
                TOOLS,
                cache=PROMPT_CACHING,
            )

            u = resp.usage
            costs = cost_details(resp.model, u)

            step.output = resp.content
            step.usage = u
            step.ttft = resp.ttft

            step.duration_ms = round(
                (self.clock.now() - t0) * 1000, 1
            )

            step.input_tokens = (
                u["input"]
                + u.get("cache_read_input_tokens", 0)
                + u.get("cache_creation_input_tokens", 0)
            )

            step.output_tokens = u["output"]

            step.cache_read_tokens = u.get(
                "cache_read_input_tokens", 0
            )

            step.cost_usd = costs["total"]

            gen_span.update(
                model=resp.model,
                output=resp.content,
                usage_details={
                    "input": u.get("input", 0),
                    "output": u.get("output", 0),
                    "cache_read_input_tokens": u.get(
                        "cache_read_input_tokens", 0
                    ),
                    "cache_creation_input_tokens": u.get(
                        "cache_creation_input_tokens", 0
                    ),
                },
                cost_details=costs,
                metadata={
                    "ttft": resp.ttft,
                },
            )

        return resp

    # ---- Step 2c: Tool observation --------------------------

    def _exec_tool(
        self,
        name: str,
        args: dict,
    ) -> tuple[str, str]:

        """Runs a tool and returns its output and error."""

        args_json = json.dumps(
            args,
            ensure_ascii=False,
            sort_keys=True,
        )

        key = hashlib.sha1(
            f"{name}:{args_json}".encode()
        ).hexdigest()[:12]

        if REPEAT_GUARD and self._failures.get(key, 0) >= 2:

            msg = (
                "blocked: this exact call already failed twice. "
                "Do not retry; tell the customer."
            )

            return msg, msg

        t0 = self.clock.now()

        step = Step(
            kind="tool",
            name=name,
            started_at=t0,
            duration_ms=0,
            args=args_json,
            args_hash=key,
        )

        self._steps.append(step)

        with self.lf.start_as_current_observation(
            name=name,
            as_type="tool",
            input=args,
        ) as tool_span:

            try:
                output = run_tool(self.tool_ctx, name, args)
                error = ""

            except ToolError as e:
                output = f"error: {e}"
                error = str(e)

                self._failures[key] = (
                    self._failures.get(key, 0) + 1
                )

            step.duration_ms = round(
                (self.clock.now() - t0) * 1000, 1
            )

            step.output = output

            if error:
                step.status = "error"
                step.error = error

                tool_span.update(
                    output=output,
                    level="ERROR",
                    status_message=error,
                )

            else:
                tool_span.update(output=output)

        return output, error
