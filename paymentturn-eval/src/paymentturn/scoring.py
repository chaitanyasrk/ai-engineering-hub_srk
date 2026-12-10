"""Evaluate the calls in their original turns with DeepEval's exact-match metric."""

import os

from .contracts import Call, Capture, Observation, Suite

# The CLI only needs the local metric. Set these defaults before the SDK initializes.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
os.environ.setdefault("DEEPEVAL_DISABLE_DOTENV", "1")
os.environ.setdefault("DEEPEVAL_FILE_SYSTEM", "READ_ONLY")

from deepeval.metrics import ToolCorrectnessMetric
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, ToolCall, ToolCallParams


class NoJudge(DeepEvalBaseLLM):
    """The SDK constructs a judge at initialization even for deterministic comparisons."""

    def load_model(self):
        return None

    def get_model_name(self):
        return "deterministic-only"

    def generate(self, *args, **kwargs):
        raise RuntimeError("PaymentTurn scoring must run without a model call")

    async def a_generate(self, *args, **kwargs):
        return self.generate(*args, **kwargs)


def tool_calls(calls: list[Call]) -> list[ToolCall]:
    return [ToolCall(name=call.name, input_parameters=call.arguments) for call in calls]


def evaluate(suite: Suite, capture: Capture) -> dict:
    expected_ids = {case.id for case in suite.scenarios}
    if expected_ids != capture.conversations.keys():
        missing = sorted(expected_ids - capture.conversations.keys())
        extra = sorted(capture.conversations.keys() - expected_ids)
        raise ValueError(f"Scenario IDs differ. Missing {missing}, unexpected {extra}")
    metric = ToolCorrectnessMetric(
        model=NoJudge(),
        eval_mode="llm",
        should_exact_match=True,
        strict_mode=True,
        evaluation_params=[ToolCallParams.INPUT_PARAMETERS],
        async_mode=False,
        include_reason=False,
    )
    failures = []
    turn_count = 0
    final_reply_passes = 0
    for case in suite.scenarios:
        observations = capture.conversations[case.id]
        if len(observations) != len(case.turns):
            raise ValueError(
                f"{case.id} expects {len(case.turns)} turns, received {len(observations)}"
            )
        for number, (turn, actual) in enumerate(zip(case.turns, observations, strict=True), 1):
            expected: Observation = turn.expected
            tool_test = LLMTestCase(
                input=turn.user,
                actual_output=actual.reply.model_dump_json(),
                tools_called=tool_calls(actual.calls),
                expected_tools=tool_calls(expected.calls),
            )
            tool_score = metric.measure(tool_test, _show_indicator=False)
            reply_ok = expected.reply == actual.reply
            turn_count += 1
            if number == len(case.turns) and reply_ok:
                final_reply_passes += 1
            if not reply_ok or tool_score != 1:
                failures.append(
                    {
                        "scenario": case.id,
                        "turn": number,
                        "reply_match": reply_ok,
                        "deepeval_tool_score": tool_score,
                        "expected": expected.model_dump(mode="json"),
                        "observed": actual.model_dump(mode="json"),
                    }
                )
    return {
        "scenarios": len(suite.scenarios),
        "turns": turn_count,
        "final_replies_passed": final_reply_passes,
        "turns_passed": turn_count - len(failures),
        "failures": failures,
    }
