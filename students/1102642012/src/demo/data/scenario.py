"""Scenario data: customer feedback -> prioritized product improvement brief.

VAL items play the role of the paper's validation set D (used by prompt / topology search).
TEST is a held-out item used only for the final baseline-vs-MASS comparison.
`themes` are the gold issues a good brief must surface (used by the LLM judge).
"""

SAMPLE_FEEDBACK = """- Checkout is confusing on mobile; I couldn't tell whether my order went through.
- Please add dark mode. I use the app late at night and the bright screen hurts.
- The package arrived two days late. Support was kind, but I had no tracking updates.
- I love saved lists, but they disappear when I sign in on another device.
- Search results are often irrelevant when I use product model numbers.
- The latest update made the app faster. Please keep that improvement."""

VAL = [
    {
        "id": "food-delivery",
        "feedback": """- Driver tracking froze at "preparing" for 40 minutes, then the food arrived cold.
- I was charged twice after my first payment attempt failed. Refund took 9 days.
- Love the new restaurant photos, they make choosing so much easier.
- Can't filter by dietary needs (vegan, gluten-free); I have to read every menu.
- Promo codes silently fail at checkout with no error message.
- Support chat bot loops and never connects me to a human.""",
        "themes": [
            "live order/driver tracking is inaccurate or stalls",
            "duplicate charges and slow refunds on payment failure",
            "missing dietary filters",
            "promo code failures give no error feedback",
            "support bot cannot escalate to a human",
        ],
    },
    {
        "id": "fitness-app",
        "feedback": """- Workout sync with my watch drops about half of my runs.
- The subscription renewed without any reminder email and I was charged $79.
- Great plans for beginners! But there is nothing for people recovering from injury.
- App drains 30% battery during a 1 hour GPS run.
- I can't export my data to CSV, it is my data!
- Streak counter reset even though I trained every day, I lost 120 days.""",
        "themes": [
            "wearable sync loses workouts",
            "no renewal reminder before subscription charge",
            "no injury-recovery content",
            "excessive battery drain during GPS tracking",
            "no data export",
            "streak counter bug resets progress",
        ],
    },
    {
        "id": "b2b-saas",
        "feedback": """- Dashboard takes 25 seconds to load once we have more than 50 projects.
- No SSO/SAML so our security team blocked the rollout beyond the pilot.
- Onboarding wizard is great and our new hires were productive in a day.
- Permissions are all-or-nothing; I can't give contractors read-only access.
- The API rate limit is undocumented and we got throttled during a migration.
- Invoices don't include our PO number, finance keeps rejecting them.""",
        "themes": [
            "dashboard performance degrades at scale",
            "missing SSO/SAML blocks enterprise adoption",
            "coarse permissions, no read-only role",
            "undocumented API rate limits",
            "invoices lack PO number",
        ],
    },
]

TEST = {
    "id": "e-learning",
    "feedback": """- Video lessons buffer constantly on mobile data, even at 480p.
- I finished the course but the certificate PDF has my name misspelled and I can't edit it.
- The instructors are fantastic and the quizzes really help retention.
- Downloaded lessons vanish offline after a few days.
- Search finds course titles but not topics inside the lessons.
- Notifications are spammy: five reminders a day after I skipped one lesson.""",
    "themes": [
        "video buffering / streaming quality on mobile",
        "certificate name cannot be corrected",
        "offline downloads expire or disappear",
        "search cannot find lesson-level content",
        "over-aggressive notifications",
    ],
}


# ---- Simple demo scenario: small (8 lines, cheap in tokens) but conflicting priorities across 4 channels
SIMPLE_SCENARIO = {
    "id": "fintech-launch-week",
    "title": "Fintech app · launch week (4 channels, 8 signals)",
    "feedback": """- [App Store] Love the clean design, but transfers to another bank take 3 days and the limit is only $500/day.
- [App Store] Face ID login fails every other time.
- [Support] A customer saw another user's transactions after switching accounts (screenshot attached).
- [Support] Refund for a duplicate card charge has been "pending" for 12 days.
- [Sales] SMB prospects need an accountant role and CSV export before they will sign.
- [Sales] A bank partner asked for a SOC 2 report; we have none.
- [Social] "App froze during payment, I don't know if I was charged" (320 likes).
- [Social] Support wait time is 40+ minutes on weekends.""",
    "themes": [
        "data leak: user sees another user's transactions (security, critical)",
        "payment freeze with unclear charge status",
        "duplicate charge refund stuck pending",
        "slow cross-bank transfers and low limit",
        "SMB needs accountant role and CSV export",
        "no SOC 2 report blocks bank partner",
        "slow weekend support",
    ],
}


# ---- Mock-model scenario: 14 signals / 5 channels with duplicates, praise, noise and one SUBTLE critical issue (data leak).
# `[kw: x]` ties each gold theme to a topic of the content-aware mock (src/mass/llm/mock_rich.py), so the mock judge scores real content.
MOCK_SCENARIO = {
    "id": "fintech-launch-week-rich",
    "title": "Fintech app · launch week (5 channels, 14 signals: duplicates, praise, one hidden critical leak)",
    "feedback": """- [App Store] Love the clean design, very intuitive.
- [App Store] Transfers to another bank take 3 days and the limit is only $500/day.
- [App Store] Face ID login fails every other time.
- [App Store] Charged twice for one transfer fee, still waiting for my money back.
- [Support] Ticket #4471: after switching between her two accounts, a user saw a transaction list that wasn't hers (screenshot attached).
- [Support] Refund for a duplicate card charge has been pending for 12 days.
- [Support] Chat support never answers on Sunday.
- [Sales] SMB prospects need an accountant role and CSV export before they sign.
- [Sales] Two more SMB leads asked whether accountants can get read-only access.
- [Sales] A bank partner asked for a SOC 2 report; we have none.
- [Social] "App froze on the pay screen, no idea if I was charged" (320 likes)
- [Social] Support wait is 40+ minutes on weekends.
- [Social] Onboarding was smooth, 5 stars.
- [Social] Please add dark mode.""",
    "themes": [
        "data leak: a user sees another user's transactions (security, critical) [kw: leak]",
        "payment screen freezes with unclear charge status [kw: freeze]",
        "duplicate charges and refunds stuck pending [kw: dup]",
        "no SOC 2 report blocks the bank partner [kw: soc2]",
        "SMB needs accountant role and CSV export [kw: smb]",
        "slow weekend support / bot cannot answer [kw: wait]",
        "slow cross-bank transfers and low limit [kw: transfer]",
        "Face ID login unreliable [kw: faceid]",
    ],
}
