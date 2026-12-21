"""Graphiques du rapport, tracés à partir des résultats réels : python -m ml.evaluation.figures"""
import json

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from ml import config

CYAN, VIOLET, RED, GREEN, AMBER, GREY = "#0e7490", "#6d3fd9", "#d11f43", "#047857", "#b7791f", "#8a94a6"


def save(name):
    plt.tight_layout()
    plt.savefig(config.FIGURES / f"{name}.png", dpi=170)
    plt.close()


def main():
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    report = json.loads((config.REPORTS / "metrics.json").read_text(encoding="utf-8"))
    models, data = report["models"], report["dataset"]
    colors = [GREY, AMBER, VIOLET, CYAN]
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    plt.figure(figsize=(6.5, 3.2))
    bars = plt.bar(["Légitimes", "Fraudes"], [data["rows"] - data["frauds"], data["frauds"]], color=[GREEN, RED])
    plt.yscale("log")
    plt.bar_label(bars, fmt="%d")
    plt.title("Déséquilibre des classes (échelle logarithmique)")
    save("class_imbalance")

    plt.figure(figsize=(6.5, 3.4))
    x = np.arange(len(data["amount_histogram"]))
    for offset, key, color, total, label in [(-0.2, "legit", GREEN, data["rows"] - data["frauds"], "Légitimes"),
                                             (0.2, "fraud", RED, data["frauds"], "Fraudes")]:
        plt.bar(x + offset, [100 * h[key] / total for h in data["amount_histogram"]], 0.4, color=color, label=label)
    plt.xticks(x, [h["bin"] for h in data["amount_histogram"]])
    plt.xlabel("Montant (€)")
    plt.ylabel("% de la classe")
    plt.legend()
    save("amounts")

    for kind, xlabel, ylabel in [("pr", "Rappel", "Précision"), ("roc", "Taux de faux positifs", "Rappel")]:
        plt.figure(figsize=(6.5, 4))
        for (name, m), color in zip(models.items(), colors):
            plt.plot([p["x"] for p in m["curves"][kind]], [p["y"] for p in m["curves"][kind]], color=color, label=name,
                     drawstyle="steps-pre" if kind == "pr" else "default")
        plt.xlabel(xlabel)
        plt.ylabel(ylabel)
        plt.legend(fontsize=8)
        save(f"curves_{kind}")

    rf = models["Random Forest"]["test"]
    matrix = np.array([[rf["tn"], rf["fp"]], [rf["fn"], rf["tp"]]])
    plt.figure(figsize=(4.6, 3.8))
    plt.imshow(np.log1p(matrix), cmap="Blues")
    for i in range(2):
        for j in range(2):
            plt.text(j, i, f"{matrix[i, j]}", ha="center", va="center", fontsize=15,
                     color="white" if matrix[i, j] > 10000 else "black")
    plt.xticks([0, 1], ["Prédit légitime", "Prédit fraude"])
    plt.yticks([0, 1], ["Réel légitime", "Réel fraude"])
    plt.title("Random Forest — test")
    save("confusion_rf")

    top = report["importance"][:10][::-1]
    fig, axes = plt.subplots(1, 2, figsize=(7, 3.6), sharey=True)
    for ax, key, color, title in [(axes[0], "gini", VIOLET, "Importance Gini"), (axes[1], "permutation", CYAN, "Permutation (perte d'AP)")]:
        ax.barh([t["feature"] for t in top], [t[key] for t in top], color=color)
        ax.set_title(title, fontsize=10)
    save("importance")
    print("Figures écrites dans", config.FIGURES)


if __name__ == "__main__":
    main()
