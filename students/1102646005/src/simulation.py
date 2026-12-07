
import base64
from io import BytesIO

import numpy as np
import matplotlib

matplotlib.use('Agg')

import matplotlib.pyplot as plt
import matplotlib.patches as patches


class ContainerBallSimulation:

    def __init__(self, size=(10, 10)):
        self.size = size
        self.container_state = np.zeros(size, dtype=int)
        self.colors = {
            0: 'white',
            1: 'yellow',
            2: 'red',
            3: 'blue'
        }
        self.step_log = []
        self.step_counter = 0

    def to_state(self):
        return {
            "size": [int(value) for value in self.size],
            "container_state": self.container_state.astype(int).tolist(),
            "step_counter": int(self.step_counter),
            "step_log": self.step_log
        }

    @classmethod
    def from_state(cls, state):
        size = tuple(int(value) for value in state.get("size", [10, 10]))
        simulation = cls(size=size)
        grid = np.asarray(state["container_state"], dtype=int)
        if grid.shape != size:
            raise ValueError("Saved working-memory grid has an invalid shape.")
        if not np.isin(grid, [0, 1, 2, 3]).all():
            raise ValueError("Saved working-memory grid contains invalid ball types.")
        simulation.container_state = grid.copy()
        simulation.step_counter = int(state.get("step_counter", 0))
        simulation.step_log = list(state.get("step_log", []))
        return simulation

    def use_example(self, example_num):
        self.container_state = np.zeros(self.size, dtype=int)

        example_rows = {
            1: [(0, 4, 1), (4, 7, 2), (7, 10, 3)],
            2: [(0, 3, 1), (3, 6, 2), (6, 7, 1), (7, 10, 3)],
            3: [(0, 4, 1), (4, 6, 3), (6, 9, 2), (9, 10, 3)],
            4: [(0, 3, 1), (3, 5, 3), (5, 8, 2), (8, 9, 1), (9, 10, 3)],
            5: [(0, 10, 0)]
        }

        rows = example_rows.get(example_num, [])

        for start, end, weight in rows:
            self.container_state[start:end, :] = weight

    def draw_ball(self, ax, center, radius, color):
        circle = patches.Circle(center, radius, color=color, fill=True)
        ax.add_patch(circle)

    def visualize_container(self):
        fig, ax = plt.subplots(figsize=(6, 6))
        offset = 0.5

        for i, row in enumerate(np.flipud(self.container_state.copy())):
            for j, weight in enumerate(row):
                center = (j + offset, self.size[0] - i - offset)
                self.draw_ball(ax, center, offset, self.colors[weight])

        ax.set_xlim(0, self.size[1])
        ax.set_ylim(0, self.size[0])
        ax.set_aspect('equal')
        ax.axis('off')

        plt.show()
        plt.close(fig)

    def visualize_container_to_base64(self):
        fig, ax = plt.subplots(figsize=(6, 6))
        offset = 0.5

        for i, row in enumerate(np.flipud(self.container_state.copy())):
            for j, weight in enumerate(row):
                center = (j + offset, self.size[0] - i - offset)
                self.draw_ball(ax, center, offset, self.colors[weight])

        ax.annotate(
            '',
            xy=(self.size[1] + 1, self.size[0] / 2 - 1),
            xytext=(self.size[1] + 1, self.size[0] / 2 + 1),
            arrowprops=dict(
                facecolor='black',
                shrink=0.05,
                width=1.5,
                headwidth=8
            )
        )

        ax.text(
            self.size[1] + 1.5,
            self.size[0] / 2,
            'Gravity',
            verticalalignment='center',
            fontsize=12
        )

        ax.add_patch(
            patches.Rectangle(
                (0, 0),
                self.size[1],
                self.size[0],
                linewidth=2,
                edgecolor='black',
                facecolor='none'
            )
        )

        ax.set_xlim(-1, self.size[1] + 2)
        ax.set_ylim(-1, self.size[0] + 1)
        ax.set_aspect('equal')
        ax.axis('off')

        buf = BytesIO()
        plt.savefig(buf, format='png')
        plt.close(fig)

        base64_string = base64.b64encode(
            buf.getvalue()
        ).decode('utf-8')

        return base64_string

    def add_balls(self, row_num, weight):
        added = 0
        row_num = int(row_num)

        for row in range(self.size[0]):
            if added >= row_num * self.size[1]:
                break

            for col in range(self.size[1]):
                if self.container_state[row, col] == 0:
                    self.container_state[row, col] = weight
                    added += 1

                    if added >= row_num * self.size[1]:
                        break

        self.step_counter += 1

        current_state = self.get_container_state()
        current_score = self.calculate_mixing_index(current_state)

        previous_score = (
            self.step_log[-1]["mixing_index"]
            if self.step_log
            else 0.0
        )

        step = {
            "step": self.step_counter,
            "action": "add_balls",
            "parameters": {
                "row_number": row_num,
                "unit_of_weight": weight
            },
            "container_state": current_state.tolist(),
            "mixing_index": current_score,
            "delta_mixing_index": current_score - previous_score
        }

        self.step_log.append(step)

    def shake(self, shake_times):
        for _ in range(shake_times):
            for row in range(1, self.size[0]):
                for col in range(self.size[1]):

                    if (
                        self.container_state[row, col] > 0
                        and self.container_state[row - 1, col] > 0
                        and self.container_state[row, col]
                        > self.container_state[row - 1, col]
                    ):

                        weight_light = self.container_state[row - 1, col]
                        weight_heavy = self.container_state[row, col]

                        probability = 1 - (
                            weight_light / weight_heavy
                        )

                        if np.random.random() < probability:
                            (
                                self.container_state[row, col],
                                self.container_state[row - 1, col]
                            ) = (
                                self.container_state[row - 1, col],
                                self.container_state[row, col]
                            )

        self.step_counter += 1

        current_state = self.get_container_state()
        current_score = self.calculate_mixing_index(current_state)

        previous_score = (
            self.step_log[-1]["mixing_index"]
            if self.step_log
            else 0.0
        )

        step = {
            "step": self.step_counter,
            "action": "shake",
            "parameters": {
                "shake_times": shake_times
            },
            "container_state": current_state.tolist(),
            "mixing_index": current_score,
            "delta_mixing_index": current_score - previous_score
        }

        self.step_log.append(step)

    def stop(self):
        self.step_counter += 1

        current_state = self.get_container_state()
        current_score = self.calculate_mixing_index(current_state)

        previous_score = (
            self.step_log[-1]["mixing_index"]
            if self.step_log
            else 0.0
        )

        step = {
            "step": self.step_counter,
            "action": "stop",
            "parameters": {},
            "container_state": current_state.tolist(),
            "mixing_index": current_score,
            "delta_mixing_index": current_score - previous_score
        }

        self.step_log.append(step)

    def execute_steps(self, steps):
        for row_num, weight, shake_times in steps:
            self.add_balls(row_num, weight)

            if shake_times:
                self.shake(shake_times)

        return self.container_state

    def get_container_state(self):
        return np.flipud(self.container_state.copy())

    def get_container_state_in_text(self):
        modified_string = (
            ' ' + str(np.flipud(self.container_state.copy()))[1:-1]
        )

        rows = modified_string.strip().split('\n')

        formatted_rows = [
            f"row {10 - i}: {row.strip()}"
            for i, row in enumerate(rows)
        ]

        return '\n'.join(formatted_rows)

    def get_step_log(self):
        return self.step_log

    def calculate_mixing_index(self, matrix):
        """Calculate local mixing among occupied neighboring cells."""

        mixed_neighbors = 0
        total_neighbors = 0

        rows, columns = matrix.shape

        for i in range(rows):
            for j in range(columns):

                current = matrix[i, j]

                if current == 0:
                    continue

                for di in [-1, 0, 1]:
                    for dj in [-1, 0, 1]:

                        if di == 0 and dj == 0:
                            continue

                        ni = i + di
                        nj = j + dj

                        if 0 <= ni < rows and 0 <= nj < columns:

                            neighbor = matrix[ni, nj]

                            if neighbor != 0:
                                total_neighbors += 1

                                if neighbor != current:
                                    mixed_neighbors += 1

        if total_neighbors == 0:
            return 0.0

        return mixed_neighbors / total_neighbors


if __name__ == "__main__":

    sim = ContainerBallSimulation()

    sim.add_balls(2, 1)
    sim.add_balls(3, 2)
    sim.add_balls(2, 1)
    sim.add_balls(3, 3)

    print(sim.get_container_state())

    sim.shake(1)

    print(sim.get_container_state())

    sim.visualize_container()
