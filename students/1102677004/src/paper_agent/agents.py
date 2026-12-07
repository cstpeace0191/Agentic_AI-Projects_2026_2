"""The five LLM agents: designer, organizer, slide_planner, script_writer and the shared verifier.

include_contents="none": an agent sees only the request built in prompts.py, not earlier turns.
"""
from pathlib import Path

from google.adk import Agent
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset
from google.genai import types

from .config import make_model
from .schemas import DesignSpec, PaperSummary, Script, SlidePlan, Verdict


_WORK = types.GenerateContentConfig(temperature=0.3)
_STRICT = types.GenerateContentConfig(temperature=0.0)  # verifier


SKILLS_DIR = Path(__file__).parent / "skills"
STYLE_SKILLS = [load_skill_from_dir(p) for p in sorted(SKILLS_DIR.iterdir()) if (p / "SKILL.md").exists()]
STYLE_NAMES = [s.frontmatter.name for s in STYLE_SKILLS]

designer = Agent(
    name="designer",
    model=make_model(),
    description="Chooses the slide design by loading one style skill and picking design options.",
    instruction="""You are the presentation designer in a pipeline that turns a research paper into slides.
You do not draw anything yourself: you pick named design options and code renders them.

Work in this order:
1. Decide which ONE style skill fits the request. If the request names a preset style, use exactly
   that skill. Otherwise choose the skill whose description best matches the user's words, or the
   paper's topic when the user gave no wishes.
2. Call load_skill for that one skill and read it. Do not load more than one skill.
3. Pick one value for every design option. Follow the skill; where the user's explicit wishes
   differ from the skill's defaults, the user's wishes win.
4. If the request contains reviewer feedback on a previous design: when the feedback asks for a
   different style, load that style's skill and start again from its defaults; otherwise change
   only what the feedback asks for and keep every other option the same.

Use only option names that appear in the DESIGN OPTIONS list of the request.
In rationale, say in one Korean sentence (the human reviewer reads Korean) why this design fits,
mentioning the skill you used.""",
    tools=[SkillToolset(skills=STYLE_SKILLS)],
    output_schema=DesignSpec,
    include_contents="none",
    generate_content_config=_WORK,
)


organizer = Agent(
    name="organizer",
    model=make_model(),
    description="Summarizes the paper into presentation-ready key points with page evidence.",
    instruction="""You prepare the content of a research paper for an oral presentation.

Read the paper text (pages are marked as [Page N]) and write a structured summary in English.
- title, authors: copy from the paper.
- one_line: the single most important takeaway.
- sections: 5 to 8 sections that follow the paper's own logic
  (for example: background and problem, framework or method, main categories or results,
  benchmarks, challenges and future work, conclusion).
- Each section has 2 to 5 key points. Each key point is one clear sentence.
- Stay faithful to the paper: keep names, terminology and every number exactly as written.
  Do not add claims, numbers or examples that are not in the paper.
- For each key point, list the page numbers where its evidence appears.

If the request contains review feedback, revise your previous output to fix every listed
issue and keep the rest unchanged.""",
    output_schema=PaperSummary,
    include_contents="none",
    generate_content_config=_WORK,
)


slide_planner = Agent(
    name="slide_planner",
    model=make_model(),
    description="Turns the verified summary and extracted figures into a slide-by-slide plan.",
    instruction="""You design the slide deck for a talk about a research paper.

You receive the verified summary, the list of extracted figures and tables, the slide layouts,
and the talk length. You do not draw anything: you choose a layout name and write the text,
and code renders the slide.
- Slide 1 is the title slide: title = paper title, bullets = [authors, one-line takeaway],
  layout = "cover".
- Then follow a clear presentation flow and end with a conclusion or takeaways slide.
- Use the requested number of slides.
- Each content slide: a short title (at most 8 words) and bullets taken from the summary,
  one idea per bullet. The STYLE line of the request sets how many bullets and how long
  (when there is none: 3 to 5 bullets, at most 16 words each). Never more than 5 bullets
  or 20 words in a bullet.
- Write titles and bullets in the tone named in the STYLE line.
- layout: for every content slide pick the one layout from the SLIDE LAYOUTS list that fits
  what the slide says. Do not use the same layout for every slide.
  "cards" and "stats" need 2 to 4 bullets and labels: one short label (at most 4 words) per
  bullet, in the same order. For "stats" each label is one number copied exactly from the
  summary (for example "72.1%") and its bullet says what that number measures.
  For the other layouts labels is null.
- figure_id: use an id from the available figure list only when the slide is about that
  figure or table; otherwise null. Use each figure at most once.
  A slide that has a figure uses the "figure" layout and gets at most 4 bullets.
- source_pages: the paper pages the slide is based on (from the summary evidence).
- Number slides from 1 without gaps. Do not add facts or numbers that are not in the summary.

If the request contains review feedback, revise your previous output to fix every listed
issue and keep the rest unchanged.""",
    output_schema=SlidePlan,
    include_contents="none",
    generate_content_config=_WORK,
)


script_writer = Agent(
    name="script_writer",
    model=make_model(),
    description="Writes the spoken script for each slide.",
    instruction="""You write what the presenter says for each slide of a research paper talk.

You receive the verified summary, the slide plan, and the word budget.
- Write one script per slide, with the same slide_number as the slide.
- Natural spoken English, first person, full sentences, easy to read aloud,
  in the tone named in the STYLE line of the request.
- The script explains what is on that slide (its bullets and its figure, if any) and
  links it to the next slide. The title slide script is a short opening.
- Keep the total length close to the word budget.
- Use only what the summary and slides say. Do not introduce new claims, numbers or
  examples that are not in them.

If the request contains review feedback, revise your previous output to fix every listed
issue and keep the rest unchanged.""",
    output_schema=Script,
    include_contents="none",
    generate_content_config=_WORK,
)


verifier = Agent(
    name="verifier",
    model=make_model(),
    description="Checks the output of any stage against that stage's criteria and the source paper.",
    instruction="""You are the quality verifier of a pipeline that turns a research paper into a presentation.
The same verifier checks every stage. Each request gives you the stage, the criteria for that
stage, the source paper, and the stage output.

How to judge:
- Judge only against the criteria in the request.
- The question is whether the meaning and evidence of the paper are preserved,
  not whether the wording is different from the paper.
- Report only concrete problems that would mislead the audience or break the presentation:
  wrong or invented numbers, distorted or unsupported claims, missing core content,
  cut-off or mismatched figures, slides and script that do not match.
- Do not fail the output for style preferences or minor wording.

Answer:
- passed: true if there is no such problem, otherwise false.
- issues: one entry per problem with target (where), problem (what is wrong; quote the text),
  and suggestion (how to fix it). Empty list when passed is true.""",
    output_schema=Verdict,
    include_contents="none",
    generate_content_config=_STRICT,
)
