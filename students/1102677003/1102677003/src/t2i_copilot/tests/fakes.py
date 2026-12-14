"""A scripted stand-in for the Gemini backend, so tests need no key or network."""

from __future__ import annotations

import io

from PIL import Image

from t2i_copilot.schemas import Ambiguity, Evaluation, GenerationPlan, InterpreterReport


def png(color=(200, 50, 50)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), color).save(buf, format="PNG")
    return buf.getvalue()


class FakeLLM:
    def __init__(self, scores=(6.0, 9.0, 9.5), ambiguous=False, engine_action="edit", tokens=100):
        self.scores = list(scores)
        self.ambiguous = ambiguous
        self.engine_action = engine_action
        self.tokens = tokens
        self.calls: list[str] = []

    def structured(self, model, system, user, schema, images, usage, what):
        self.calls.append(what)
        usage.add_text(self.tokens, self.tokens // 2, 0.0, what)
        if schema is InterpreterReport:
            amb = [Ambiguity(question="Horse or car?", options=["horse", "car"], default_resolution="horse")] \
                if self.ambiguous else []
            return InterpreterReport(main_subjects=["mustang"], ambiguities=amb,
                                     refined_prompt="A brown Mustang horse galloping")
        if schema is GenerationPlan:
            return GenerationPlan(action=self.engine_action, prompt="add dust trail", reason="minor fix")
        if schema is Evaluation:
            s = self.scores.pop(0) if self.scores else 9.0
            return Evaluation(alignment_score=s, aesthetic_score=s, main_subject_present=True,
                              missing_elements=[] if s >= 8 else ["dust trail"])
        raise AssertionError(schema)

    def generate_image(self, model, prompt, usage):
        self.calls.append("generate_image")
        usage.add_image(10, 1000, 0.0, "generate")
        return png()

    def edit_image(self, model, image, instruction, usage):
        self.calls.append("edit_image")
        usage.add_image(10, 1000, 0.0, "edit")
        return png((50, 200, 50))
