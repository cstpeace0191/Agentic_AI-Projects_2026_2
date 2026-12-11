"""The three T2I-Copilot agents and the refinement loop, as plain Python.

Conditions used in the experiments (see docs/ and the paper draft):

    C0  direct      raw prompt -> image model, nothing else
    C1  full        interpreter -> engine -> evaluator loop (automatic mode)
    C2  no_interp   C1 without the Input Interpreter (raw prompt goes to the engine)
    C3  no_loop     C1 with a single pass (no evaluator, no regeneration)
    C4  no_edit     C1 where the engine may only regenerate, never edit
    C5  hitl        C1 where ambiguities are answered by a person
    C6  cost_aware  C1 with the cost-aware stop rule instead of the fixed threshold
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Callable

from . import prompts
from .config import Config
from .llm import LLMBackend, Usage, to_png
from .schemas import Evaluation, GenerationPlan, InterpreterReport

CONDITIONS = ("direct", "full", "no_interp", "no_loop", "no_edit", "hitl", "cost_aware")
CONDITION_IDS = {"direct": "C0", "full": "C1", "no_interp": "C2", "no_loop": "C3",
                 "no_edit": "C4", "hitl": "C5", "cost_aware": "C6"}

# A function that receives the interpreter's ambiguities and returns one answer per question.
HumanFn = Callable[[InterpreterReport], dict[str, str]]


@dataclass
class Round:
    index: int
    action: str
    prompt: str
    evaluation: dict | None
    accepted: bool
    tokens_so_far: int


@dataclass
class Result:
    prompt: str
    condition: str
    image: bytes
    final_round: int
    report: dict | None
    rounds: list[Round] = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    stop_reason: str = ""

    def to_record(self) -> dict:
        return {
            "prompt": self.prompt,
            "condition": self.condition,
            "condition_id": CONDITION_IDS[self.condition],
            "final_round": self.final_round,
            "n_rounds": len(self.rounds),
            "stop_reason": self.stop_reason,
            "report": self.report,
            "rounds": [r.__dict__ for r in self.rounds],
            "usage": self.usage,
        }


class T2ICopilot:
    def __init__(self, llm: LLMBackend, cfg: Config | None = None, human_fn: HumanFn | None = None):
        self.llm = llm
        self.cfg = cfg or Config()
        self.human_fn = human_fn

    # ---- agent 1: Input Interpreter -------------------------------------------------
    def interpret(self, prompt: str, usage: Usage) -> InterpreterReport:
        return self.llm.structured(self.cfg.text_model, prompts.INTERPRETER, f"User prompt:\n{prompt}",
                                   InterpreterReport, None, usage, "interpreter")

    def apply_answers(self, report: InterpreterReport, answers: dict[str, str]) -> InterpreterReport:
        """Fold human (or default) answers into the refined prompt."""
        if not report.ambiguities:
            return report
        notes = []
        for amb in report.ambiguities:
            ans = answers.get(amb.question) or amb.default_resolution
            notes.append(f"{amb.question} -> {ans}")
        clarified = report.model_copy()
        clarified.refined_prompt = report.refined_prompt + " (Clarifications: " + "; ".join(notes) + ")"
        return clarified

    # ---- agent 2: Generation Engine --------------------------------------------------
    def plan(self, prompt: str, report: InterpreterReport, last_eval: Evaluation | None,
             has_image: bool, allow_edit: bool, usage: Usage) -> GenerationPlan:
        if last_eval is None:  # first round: always generate from the refined prompt (no LLM call)
            return GenerationPlan(action="generate", prompt=report.refined_prompt, reason="first round")
        user = json.dumps({
            "original_prompt": prompt,
            "report": report.model_dump(),
            "previous_evaluation": last_eval.model_dump(),
            "previous_image_exists": has_image,
            "editing_allowed": allow_edit,
        }, ensure_ascii=False)
        plan = self.llm.structured(self.cfg.text_model, prompts.ENGINE, user, GenerationPlan, None, usage, "engine")
        if plan.action == "edit" and (not allow_edit or not has_image):
            plan = GenerationPlan(action="generate",
                                  prompt=report.refined_prompt + " Make sure to include: "
                                  + ", ".join(last_eval.missing_elements or last_eval.suggestions),
                                  reason="editing disabled; regenerate with fixes")
        return plan

    def execute(self, plan: GenerationPlan, prev_image: bytes | None, usage: Usage) -> bytes:
        if plan.action == "edit" and prev_image is not None:
            return to_png(self.llm.edit_image(self.cfg.image_model, prev_image, plan.prompt, usage))
        return to_png(self.llm.generate_image(self.cfg.image_model, plan.prompt, usage))

    # ---- agent 3: Quality Evaluator --------------------------------------------------
    def evaluate(self, prompt: str, report: InterpreterReport, image: bytes, usage: Usage) -> Evaluation:
        user = f"Original prompt:\n{prompt}\n\nInterpreter report:\n{report.model_dump_json()}"
        return self.llm.structured(self.cfg.judge_model, prompts.EVALUATOR, user, Evaluation, [image], usage,
                                   "evaluator")

    # ---- orchestration ---------------------------------------------------------------
    def run(self, prompt: str, condition: str = "full") -> Result:
        if condition not in CONDITIONS:
            raise ValueError(f"unknown condition {condition!r}; choose from {CONDITIONS}")
        cfg, usage = self.cfg, Usage()

        if condition == "direct":
            img = to_png(self.llm.generate_image(cfg.image_model, prompt, usage))
            return Result(prompt, condition, img, 1, None,
                          [Round(1, "generate", prompt, None, True, usage.total_tokens)],
                          usage.to_dict(cfg), "direct")

        # Interpreter (skipped in C2).
        if condition == "no_interp":
            report = InterpreterReport(refined_prompt=prompt)
        else:
            report = self.interpret(prompt, usage)
            answers: dict[str, str] = {}
            if condition == "hitl" and report.ambiguities and self.human_fn is not None:
                answers = self.human_fn(report)
            report = self.apply_answers(report, answers)

        allow_edit = condition != "no_edit"
        max_rounds = 1 if condition == "no_loop" else cfg.max_rounds
        rounds: list[Round] = []
        best_img: bytes | None = None
        best_eval: Evaluation | None = None
        best_round = 0
        last_eval: Evaluation | None = None
        prev_img: bytes | None = None
        stop = "max_rounds"

        for r in range(1, max_rounds + 1):
            tokens_before = usage.total_tokens
            plan = self.plan(prompt, report, last_eval, prev_img is not None, allow_edit, usage)
            img = self.execute(plan, prev_img, usage)

            if condition == "no_loop":
                rounds.append(Round(r, plan.action, plan.prompt, None, True, usage.total_tokens))
                best_img, best_round, stop = img, r, "single_pass"
                break

            ev = self.evaluate(prompt, report, img, usage)
            passed = ev.overall >= cfg.score_threshold and ev.main_subject_present

            if condition == "cost_aware" and best_eval is not None:
                gain = ev.overall - best_eval.overall
                rel_cost = (usage.total_tokens - tokens_before) / max(tokens_before, 1)
                worth_it = gain > cfg.noise_delta and rel_cost <= cfg.beta0 + cfg.beta1 * gain
                rounds.append(Round(r, plan.action, plan.prompt, ev.model_dump(), worth_it, usage.total_tokens))
                if not worth_it:
                    stop = "gain_not_worth_cost"
                    break
            else:
                rounds.append(Round(r, plan.action, plan.prompt, ev.model_dump(), True, usage.total_tokens))

            if best_eval is None or ev.overall > best_eval.overall:
                best_img, best_eval, best_round = img, ev, r
            if passed:
                stop = "threshold_passed"
                break
            last_eval, prev_img = ev, img

        assert best_img is not None
        return Result(prompt, condition, best_img, best_round, report.model_dump(), rounds,
                      usage.to_dict(cfg), stop)
