"""Layered node/edge description of a workflow, exported for the UI (mirrors the ADK agent tree).

Layout is left-to-right: one column per layer. Edge kinds tell the UI *how* agents interact:
  flow  - output handed on (1->1, fan-out 1->N, fan-in N->1)
  chain - parallel lanes continue independently (i -> i)
  cross - every agent reads every other agent's answer (debate / aggregation exchange)
"""


class Graph:
    NODE_W, NODE_H, STEP_X, STEP_Y = 132, 46, 176, 64

    def __init__(self):
        self.layers: list[list[dict]] = []
        self.edges: list[dict] = []
        self.explain: list[str] = []
        self.add([("input", "Customer feedback", "INPUT", "input")], None)

    def add(self, nodes, mode, block=None):
        layer = [dict(id=i, label=l, role=r, group=g, block=block) for i, l, r, g in nodes]
        if self.layers and mode:
            prev = self.layers[-1]
            for j, n in enumerate(layer):
                srcs = [prev[j]] if mode == "zip" and j < len(prev) else prev
                for s in srcs:
                    kind = "chain" if mode == "zip" else ("cross" if len(prev) > 1 and len(layer) > 1 else "flow")
                    self.edges.append({"from": s["id"], "to": n["id"], "kind": kind})
        self.layers.append(layer)

    def mark_final(self):
        self.layers[-1][0]["group"] = "final"

    def export(self):
        rows = max(len(l) for l in self.layers)
        H = rows * self.STEP_Y + 56
        W = 2 * 90 + (len(self.layers) - 1) * self.STEP_X
        for li, layer in enumerate(self.layers):
            for ni, n in enumerate(layer):
                n["x"] = 90 + li * self.STEP_X
                n["y"] = H / 2 + (ni - (len(layer) - 1) / 2) * self.STEP_Y
                n["layer"] = li
        groups, cur = [], None            # dashed boxes around consecutive layers of the same block
        for li, layer in enumerate(self.layers):
            b = layer[0]["block"]
            if b and cur and cur["label"] == b:
                cur["layers"].append(li)
            elif b:
                cur = {"label": b, "layers": [li]}
                groups.append(cur)
            else:
                cur = None
        out_groups = []
        for g in groups:
            ns = [n for li in g["layers"] for n in self.layers[li]]
            x0, x1 = min(n["x"] for n in ns) - self.NODE_W / 2 - 12, max(n["x"] for n in ns) + self.NODE_W / 2 + 12
            y0, y1 = min(n["y"] for n in ns) - self.NODE_H / 2 - 22, max(n["y"] for n in ns) + self.NODE_H / 2 + 12
            out_groups.append({"label": g["label"], "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0})
        return {"nodes": [n for l in self.layers for n in l], "edges": self.edges, "groups": out_groups,
                "width": W, "height": H, "node_w": self.NODE_W, "node_h": self.NODE_H,
                "layers": [[n["id"] for n in l] for l in self.layers], "explain": self.explain}
