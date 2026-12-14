"""Saga-style undo for the room-booking agent (tier-3 upgrade, kept apart from agent.py/main.py).

  store.py        durable SQLite ledger: bookings, attendee notices, an operation log
  coordinator.py  write-ahead intents, validator, reverse-order compensation, rollback + rewind
  agent.py        ADK agent with check_availability / reserve_room / notify_attendees, and a scripted model
  app.py          the application loop: ask the agent, confirm or roll back
  demo.py         keyless scenarios S1-S6 -> experiments/results/saga_demo.md
"""
