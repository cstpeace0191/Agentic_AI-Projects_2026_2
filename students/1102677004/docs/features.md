# Features

## Problem

Preparing a paper presentation takes four kinds of work: reading the PDF, choosing the key points, laying out the slides and writing what to say. An LLM can do each one, but when everything is done in a single pass, an early mistake (a wrong number, a badly cropped figure, a claim the paper does not make) is carried into the final slides without anyone noticing.

This project splits the work into stages and **does not let a stage's output move on until it is verified against the source paper**.

## Main features

1. **PDF extraction (code, no LLM)**: page text with page numbers, a PNG of every page, and figure/table crops found from their captions.
2. **Design by a skill-using agent, approved by a human**: the `designer` agent loads one of five style skills and picks the design. The user sees three sample slides and approves or asks for changes in free text.
3. **Content summary**: 5–8 sections of key points, each with the paper pages that support it.
4. **Slide plan**: for every slide a title, bullets, a layout (`points`, `figure`, `cards`, `stats`) and optionally a figure from the paper.
5. **Script**: one spoken script per slide, sized to the talk length (130 words per minute).
6. **Shared verification with rework**: after each of stages 1–4, code rules and one verifier agent check the output. On failure the issues go back to the same stage (at most 2 retries). If it still fails, the human decides whether to continue or stop.
7. **Output**: `slides.pptx` (script in the speaker notes), `script.md`, and `report.md` listing every stage, attempt, verdict and human decision.
8. **Run log and replay**: every request, output and verdict is saved. The UI can replay a past run without calling the model.

## Usage scenario

1. Open the web UI, upload a paper PDF, pick a style button (or describe the style in words) and press generate.

   ![start screen](images/screen_start.png)

2. Stage 1 runs and is verified. The designer proposes a design; the run pauses for approval.

   ![design approval](images/screen_design_approval.png)

3. Approve, or type what to change (for example "brighter, formal, green"). The designer makes a new sample.
4. Stages 2–4 run. A failed check shows the issue and the stage reworks its output.
5. When done, preview the slides, download the PPTX and the script, and read how each stage was verified.

   ![done screen](images/screen_done.png)

The UI text is Korean. The slides, the script and the verifier's issues are in English.

## Verification in practice

A wrong figure crop (arXiv 2602.14690, page 6): the code crop of Figure 5 also contained Figure 4. The verifier compared the crop with the full page, failed it and returned the correct box. Code re-cropped the figure without another model call and the second check passed.

![wrong crop case](images/case_wrong_crop.png)

A wrong number (arXiv 2412.17481): "10⁶ agents" became "106 agents" in PDF text extraction. The stage 3 verifier caught it and the reworked slide says 10^6.

![106 agents case](images/case_106_agents.png)
