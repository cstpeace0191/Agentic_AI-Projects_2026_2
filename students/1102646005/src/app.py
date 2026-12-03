
from flask import Flask, render_template
from flask_socketio import SocketIO

from simulation import ContainerBallSimulation
from agents import run_multi_agent, interpret_instruction, SummarizationAgent
from memory import MemoryStore

import numpy as np
import os
import time
import re
from queue import Queue, Empty


# ==================================================
# 1. APPLICATION CONFIGURATION
# ==================================================

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "local-development-key")

socketio = SocketIO(app)

simulation = ContainerBallSimulation()
memory_store = MemoryStore()
summarizer = SummarizationAgent()

optimizer_running = False
workflow_delay_seconds = 3.0
feedback_queue = Queue()


def parse_live_feedback(message):
    text = message.lower().strip()

    avoid_match = re.search(
        r"\b(?:avoid|skip|reject|don't use|do not use)\s+(?:action\s*)?([1-4])(?:\s*shakes?)?\b",
        text
    )

    if avoid_match:
        return {
            "type": "avoid_action",
            "action": int(avoid_match.group(1))
        }

    use_match = re.search(
        r"\b(?:use|choose|select|do)\s+(?:action\s*)?([1-4])(?:\s*shakes?)?\b",
        text
    )

    if not use_match:
        use_match = re.search(
            r"\b([1-3])\s+shakes?\s+(?:instead|rather)\b",
            text
        )

    if use_match:
        return {
            "type": "set_action",
            "action": int(use_match.group(1))
        }

    if any(word in text for word in (
        "improve", "better", "not satisfied", "try again",
        "increase the score"
    )):
        return {"type": "improve"}

    return None


def take_feedback():
    latest_feedback = None

    while True:
        try:
            latest_feedback = feedback_queue.get_nowait()
        except Empty:
            break

    return latest_feedback





@socketio.on("workflow_delay")
def set_workflow_delay(data):
    global workflow_delay_seconds
    try:
        workflow_delay_seconds = max(0.0, min(8.0, float(data.get("seconds", 1.5))))
    except (TypeError, ValueError):
        workflow_delay_seconds = 1.5

# ==================================================
# 2. WEB PAGE
# ==================================================

@app.route("/")
def index():
    return render_template("index.html")


# ==================================================
# 3. CHAT MESSAGES
# ==================================================

def send_message(message):

    socketio.emit(
        "chat_message",
        {"message": message}
    )


# ==================================================
# 4. UPDATE SIMULATION VISUALIZATION
# ==================================================

def update_simulation(state):

    simulation.container_state = np.flipud(
        state.copy()
    )

    base64_img = simulation.visualize_container_to_base64()

    socketio.emit(
        "update_image",
        {"base64_img": base64_img}
    )


# ==================================================
# 5. RUN MULTI-AGENT OPTIMIZER
# ==================================================

def run_optimizer(settings):
    print("DEBUG SETTINGS RECEIVED:", repr(settings), flush=True)

    global optimizer_running

    try:

        send_message(
            "Multi-Agent Optimization started."
        )

        send_message(
            "Objective: " + settings["objective"]
        )

        send_message(
            "Starting arrangement: "
            + str(settings["light_rows"]) + " light rows, "
            + str(settings["normal_rows"]) + " normal rows, "
            + str(settings["heavy_rows"]) + " heavy rows."
        )

        send_message(
            "Maximum attempts: "
            + str(settings["max_attempts"])
        )

        send_message(
            "Patience limit: "
            + str(settings["patience"])
        )

        # Receive progress from the optimizer.
        def on_progress(data):

            if "agent_event" in data:
                socketio.emit("agent_status", data["agent_event"])
            socketio.emit("workflow_event", {
                "agent": "Multi-Agent Workflow",
                "status": data.get("stage", "progress"),
                "round": data.get("round"),
                "message": data.get("message", "Workflow progress updated."),
                "score": data.get("score"),
                "result": data.get("result")
            })
            if "state" in data:

                update_simulation(data["state"])

            if "message" in data:

                send_message(data["message"])

            if "diagnostics" in data:

                socketio.emit(
                    "agent_round",
                    data["diagnostics"]
                )

            socketio.sleep(workflow_delay_seconds)

        # Execute optimization with the validated settings.
        results = run_multi_agent(

            max_attempts=settings["max_attempts"],

            patience=settings["patience"],

            light_rows=settings["light_rows"],

            normal_rows=settings["normal_rows"],

            heavy_rows=settings["heavy_rows"],

            on_progress=on_progress,
            memory_store=memory_store,
            feedback_provider=take_feedback
        )

        summary = summarizer.summarize(results)

        send_message(
            "Optimization completed successfully. "
            "Previous-run memory was updated."
        )

        send_message(
            "Initial mixing score: "
            + str(round(results["initial_score"], 4))
        )

        send_message(
            "Best mixing score: "
            + str(round(results["best_score"], 4))
        )

        send_message(
            "Accepted rounds: "
            + str(results["accepted"])
        )

        send_message(
            "Rejected rounds: "
            + str(results["rejected"])
        )

        send_message(
            "Attempts used: "
            + str(results["attempts"])
        )

        send_message(
            "Total simulation evaluations: "
            + str(results["evaluations"])
        )
        memory_report = results.get("memory", {})
        recalled = memory_report.get("recalled_lessons", [])
        updated = memory_report.get("updated_lessons", [])
        send_message("Memory: " + str(len(recalled)) + " active lesson(s) recalled.")
        if recalled:
            for lesson in recalled:
                send_message("Recalled lesson: " + lesson["lesson_text"])
        send_message("Memory: " + str(len(updated)) + " active lesson(s) currently available after this run.")

        send_message(
            "Summary: score changed by "
            + f"{summary['score_change']:+.4f}. "
            + f"Safety: {summary['safety_validation']}."
        )

    except Exception as error:

        import traceback
        traceback.print_exc()

        send_message(
            "Optimization Error: " + str(error)
        )

        print("Optimization Error:", error)

    finally:

        optimizer_running = False


# ==================================================
# 6. HANDLE CHATBOT INSTRUCTIONS
# ==================================================

@socketio.on("user_message")
def handle_user_message(data):

    global optimizer_running

    user_message = str(
        data.get("message", "")
    ).strip()

    if not user_message:

        send_message(
            "Please enter an instruction."
        )

        return

    if optimizer_running:

        feedback = parse_live_feedback(user_message)

        if feedback is None:
            send_message(
                "During optimization, try: 'Use 2 shakes', "
                "'Avoid 3 shakes', or 'Try to improve the score'."
            )
            return

        feedback_queue.put(feedback)

        if feedback["type"] == "set_action":
            send_message(
                f"Feedback received: use {feedback['action']} shakes "
                "in the next decision round."
            )
        elif feedback["type"] == "avoid_action":
            send_message(
                f"Feedback received: avoid {feedback['action']} shakes "
                "in the next decision round."
            )
        else:
            send_message(
                "Feedback received: continue trying to improve the score."
            )

        return

    try:

        send_message(
            "Instruction Agent is interpreting your request..."
        )

        instruction_started = time.perf_counter()

        socketio.emit("workflow_event", {
            "agent": "Instruction Agent",
            "status": "running",
            "message": "Interpreting and validating your instruction."
        })

        socketio.emit("agent_status", {
            "agent": "Instruction",
            "status": "running",
            "message": "Interpreting the user instruction."
        })

        # Convert natural language into validated settings.
        settings = interpret_instruction(
            user_message
        )

        socketio.emit("workflow_event", {
            "agent": "Instruction Agent",
            "status": "completed",
            "duration_ms": round(
                (time.perf_counter() - instruction_started) * 1000, 2
            ),
            "message": "Instruction interpreted and settings validated."
        })

        socketio.emit("agent_status", {
            "agent": "Instruction",
            "status": "completed",
            "message": "Instruction interpreted and settings validated.",
            "duration_ms": round(
                (time.perf_counter() - instruction_started) * 1000, 2
            )
        })

        send_message(
            "Instruction accepted: "
            + settings["message"]
        )

        send_message(
            "Instruction Agent successfully extracted "
            "the simulation parameters."
        )

        optimizer_running = True

        socketio.start_background_task(
            run_optimizer,
            settings
        )

    except Exception as error:

        send_message(
            "I could not process that instruction: "
            + str(error)
        )

        print("Instruction Error:", error)


# ==================================================
# 7. MANUAL ROW ADDITION
# ==================================================

@socketio.on("add_row")
def handle_add_row(data):

    if optimizer_running:

        send_message(
            "Please wait until optimization finishes."
        )

        return

    try:

        row_num = int(data["rowNum"])

        weight = int(data["weight"])

        if row_num < 1 or row_num > 10:

            send_message(
                "Row count must be between 1 and 10."
            )

            return

        if weight not in [1, 2, 3]:

            send_message(
                "Ball weight must be 1, 2, or 3."
            )

            return

        simulation.add_balls(
            row_num,
            weight
        )

        send_message(
            "Rows added to the simulation."
        )

        base64_img = (
            simulation.visualize_container_to_base64()
        )

        socketio.emit(
            "update_image",
            {"base64_img": base64_img}
        )

    except Exception as error:

        send_message(
            "Could not add rows: " + str(error)
        )


# ==================================================
# 8. MANUAL SHAKING
# ==================================================

@socketio.on("shake")
def handle_shake(data):

    if optimizer_running:

        send_message(
            "Please wait until optimization finishes."
        )

        return

    try:

        shake_times = int(
            data["shakeTimes"]
        )

        if shake_times not in [1, 2, 3, 4]:

            send_message(
                "Shake count must be 1, 2, 3, or 4."
            )

            return

        simulation.shake(
            shake_times
        )

        send_message(
            "Container shaken."
        )

        base64_img = (
            simulation.visualize_container_to_base64()
        )

        socketio.emit(
            "update_image",
            {"base64_img": base64_img}
        )

    except Exception as error:

        send_message(
            "Could not shake container: " + str(error)
        )


# ==================================================
# 9. LOAD EXAMPLE SIMULATIONS
# ==================================================

@socketio.on("set_example")
def handle_set_example(data):

    if optimizer_running:

        send_message(
            "Please wait until optimization finishes."
        )

        return

    try:

        example_num = int(
            data["exampleNum"]
        )

        simulation.use_example(
            example_num
        )

        send_message(
            "Example loaded."
        )

        base64_img = (
            simulation.visualize_container_to_base64()
        )

        socketio.emit(
            "update_image",
            {"base64_img": base64_img}
        )

    except Exception as error:

        send_message(
            "Could not load example: " + str(error)
        )


# ==================================================
# 10. START APPLICATION
# ==================================================

if __name__ == "__main__":

    socketio.run(
        app,
        debug=False,
        allow_unsafe_werkzeug=True
    )
