"""Default (pre-optimization) instruction for each agent role — the a_i of the paper."""
TASK = "Turn raw customer feedback into a prioritized product improvement brief."

ROLE_DEFAULTS = {
    "summarizer": "Condense the raw customer feedback into a compact, de-duplicated list of distinct signals "
                  "(problems, requests, praise). Keep concrete details such as numbers and platforms.",
    "predictor": "You are a product analyst. Read the customer feedback and write a prioritized product "
                 "improvement brief: a numbered list of issues ranked by user impact, each with a one-line "
                 "recommended action. Mention every distinct issue. If a tool evidence table is provided, use its "
                 "categories, frequencies and severities to justify the ranking.",
    "critic": "Critically review the draft brief against the feedback. List issues that are missing, "
              "wrongly prioritized, vague or unsupported. Be specific.",
    "refiner": "Rewrite the brief fixing every problem raised by the critic. Keep it a numbered, prioritized list "
               "with one recommended action per issue.",
    "debator": "You see several analysts' briefs. Compare them, resolve disagreements about priority, keep the "
               "best-supported issues from all of them and output your improved brief.",
    "aggregator": "Merge the analysts' briefs into ONE final prioritized improvement brief. Keep issues most analysts "
                  "agree on, include any well-supported unique issue, rank by user impact, one action each.",
}
ROLE_LABEL = {"summarizer": "Summarizer", "predictor": "Predictor", "critic": "Critic", "refiner": "Refiner",
              "debator": "Debator", "aggregator": "Aggregator"}
TUNABLE = ["predictor", "summarizer", "critic", "debator", "aggregator"]   # refiner stays default
