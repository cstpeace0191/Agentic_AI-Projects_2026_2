"""
LinkedIn Post Generator Root Agent

This module defines the root agent for the LinkedIn post generation application.
It streams writing and review events from isolated role calls into the ADK graph.
"""

from google.adk.agents import LoopAgent, SequentialAgent
from google.adk.events import Event, EventActions
from google.genai import types

from .live import presentation
from .model import revision_limit
from .refinement_loop import PostDraft
from .review_events import ReviewMessage
from .subagents.parallel_review import parallel_review
from .subagents.post_generator import initial_post_generator
from .subagents.post_refiner import post_refiner
from .subagents.post_reviewer import post_reviewer


class LinkedInPipeline(SequentialAgent):
    async def _run_async_impl(self, ctx):
        parts = ctx.user_content.parts if ctx.user_content else []
        request = "\n".join(p.text for p in parts or [] if p.text).strip()

        async for message in presentation(request):
            actions = EventActions(state_delta=message.state_delta if isinstance(message, ReviewMessage) else {})
            author = (message.author or self.name) if isinstance(message, ReviewMessage) else self.name
            chart = message.chart if isinstance(message, (ReviewMessage, PostDraft)) else None
            if isinstance(message, PostDraft):
                author = initial_post_generator.name if message.number == 0 else post_refiner.name
                actions.state_delta["current_post"] = message.text
                message = message.display()
            part = message if isinstance(message, types.Part) else types.Part(text=message)
            yield Event(invocation_id=ctx.invocation_id, author=author,
                        actions=actions, custom_metadata={"reviewChart": chart} if chart else None,
                        content=types.Content(role="model", parts=[part]))


refinement_loop = LoopAgent(
    name="PostRefinementLoop",
    max_iterations=revision_limit(),
    sub_agents=[
        post_reviewer,
        parallel_review,
        post_refiner,
    ],
    description="Iteratively reviews and refines a LinkedIn post until quality requirements are met",
)


root_agent = LinkedInPipeline(
    name="LinkedInPostGenerationPipeline",
    sub_agents=[
        initial_post_generator,  # Step 1: Generate initial post
        refinement_loop,  # Step 2: Review and refine in a loop
    ],
    description="Generates and refines a LinkedIn post through an iterative review process",
)
