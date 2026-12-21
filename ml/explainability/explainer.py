"""Explications SHAP et exploration des arbres du Random Forest."""
import numpy as np
import pandas as pd
import shap


class ForestExplainer:
    def __init__(self, predictor):
        self.predictor = predictor
        # TreeExplainer calcule les valeurs de Shapley exactes pour les arbres.
        self.explainer = shap.TreeExplainer(predictor.model)

    def _shap_fraud(self, x: pd.DataFrame):
        """Valeurs SHAP de la classe « fraude » : tableau (lignes, variables)."""
        values = self.explainer.shap_values(x)
        base = float(self.explainer.expected_value[1])
        return np.asarray(values)[:, :, 1], base

    def local(self, values: dict, top: int = 10) -> dict:
        """Pourquoi ce score ? base + somme des contributions = score."""
        x = self.predictor.frame([values])
        shap_values, base = self._shap_fraud(x)
        row = shap_values[0]
        order = np.argsort(-np.abs(row))
        contributions = [
            {"feature": self.predictor.features[i], "value": float(x.iloc[0, i]),
             "contribution": float(row[i])}
            for i in order[:top]]
        return {
            "base_value": base,
            "contributions": contributions,
            "others": float(row[order[top:]].sum()),
            "score": float(self.predictor.scores(x)[0]),
        }

    def summary(self, x: pd.DataFrame, top: int = 12) -> dict:
        """Vue globale : importance moyenne |SHAP| et nuage de points par variable."""
        shap_values, base = self._shap_fraud(x[self.predictor.features])
        mean_abs = np.abs(shap_values).mean(axis=0)
        rows = []
        for i in np.argsort(-mean_abs)[:top]:
            column = x[self.predictor.features[i]]
            ranks = column.rank(pct=True).to_numpy()  # couleur : valeur basse -> haute
            rows.append({
                "feature": self.predictor.features[i],
                "mean_abs": float(mean_abs[i]),
                "points": [{"shap": float(s), "rank": float(r)}
                           for s, r in zip(shap_values[:, i], ranks)],
            })
        return {"base_value": base, "sample_size": len(x), "features": rows}

    def tree(self, index: int, values: dict, max_depth: int = 3) -> dict:
        """Structure réelle d'un arbre et chemin suivi par la transaction.

        On affiche les premiers niveaux, plus tout le chemin de la transaction.
        """
        estimator = self.predictor.model.estimators_[index]
        tree = estimator.tree_
        x = self.predictor.frame([values]).to_numpy(dtype=np.float32)
        path = set(int(n) for n in estimator.decision_path(x).indices)

        def build(node: int, depth: int) -> dict:
            leaf = tree.children_left[node] == -1
            proportions = tree.value[node][0]
            proportions = proportions / proportions.sum()
            item = {
                "id": int(node), "depth": depth, "leaf": bool(leaf),
                "on_path": node in path,
                # samples : lignes DISTINCTES du tirage bootstrap arrivées au nœud.
                # weighted_samples : même total en comptant les répétitions et les poids
                # de classe ; fraud_ratio et gini sont calculés avec ces poids.
                "samples": int(tree.n_node_samples[node]),
                "weighted_samples": float(tree.weighted_n_node_samples[node]),
                "fraud_ratio": float(proportions[1]),
                "gini": float(tree.impurity[node]),
                "children": [], "truncated": False,
            }
            if not leaf:
                feature = self.predictor.features[tree.feature[node]]
                item["feature"] = feature
                item["threshold"] = float(tree.threshold[node])
                item["value"] = float(values[feature])
                if depth < max_depth or node in path:
                    item["children"] = [build(tree.children_left[node], depth + 1),
                                        build(tree.children_right[node], depth + 1)]
                else:
                    item["truncated"] = True
            return item

        leaf_id = int(estimator.apply(x)[0])
        leaf_values = tree.value[leaf_id][0]
        return {
            "index": index,
            "n_trees": len(self.predictor.model.estimators_),
            "depth": int(tree.max_depth),
            "node_count": int(tree.node_count),
            "tree_score": float(leaf_values[1] / leaf_values.sum()),
            "root": build(0, 0),
        }

    def votes(self, values: dict) -> dict:
        """Probabilité de chaque arbre ; leur moyenne est le score de la forêt."""
        x = self.predictor.frame([values]).to_numpy(dtype=np.float32)
        probabilities = [float(e.predict_proba(x)[0, 1]) for e in self.predictor.model.estimators_]
        return {"trees": probabilities, "mean": float(np.mean(probabilities))}
