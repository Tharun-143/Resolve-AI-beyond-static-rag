"""Dependency-free, training-only vocabulary classification baselines."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.casefold())


def macro_f1(truth: list[str], predicted: list[str | None], labels: list[str]) -> dict:
    if len(truth) != len(predicted) or not truth or not labels:
        raise ValueError("Nonempty equal-length truth and prediction lists and labels are required")
    if set(truth) - set(labels) or set(predicted) - set(labels) - {None}:
        raise ValueError("Truth and predictions must use declared labels")
    by_class = {}
    for label in labels:
        tp = sum(y == label and p == label for y, p in zip(truth, predicted))
        fp = sum(y != label and p == label for y, p in zip(truth, predicted))
        fn = sum(y == label and p != label for y, p in zip(truth, predicted))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        by_class[label] = {"support": tp + fn, "precision": precision, "recall": recall, "f1": f1}
    return {"macro_f1": sum(v["f1"] for v in by_class.values()) / len(labels),
            "accuracy": sum(y == p for y, p in zip(truth, predicted)) / len(truth),
            "coverage": sum(p is not None for p in predicted) / len(predicted),
            "by_class": by_class, "n": len(truth)}


class MajorityBaseline:
    def fit(self, labels: list[str]) -> "MajorityBaseline":
        if not labels:
            raise ValueError("Training labels are empty")
        self.label = sorted(Counter(labels).items(), key=lambda item: (-item[1], item[0]))[0][0]
        return self

    def predict(self, texts: list[str]) -> list[str]:
        if not hasattr(self, "label"):
            raise ValueError("Fit before prediction")
        return [self.label] * len(texts)


class TfidfCentroidBaseline:
    """Train-only IDF and class centroids; cosine scores are not probabilities."""

    def fit(self, texts: list[str], labels: list[str]) -> "TfidfCentroidBaseline":
        if not texts or len(texts) != len(labels):
            raise ValueError("Nonempty equal-length texts and labels are required")
        docs = [Counter(tokenize(text)) for text in texts]
        document_frequency = Counter()
        for doc in docs:
            document_frequency.update(doc.keys())
        n = len(docs)
        self.idf = {term: math.log((1 + n) / (1 + df)) + 1
                    for term, df in document_frequency.items()}
        self.labels = sorted(set(labels))
        sums = {label: defaultdict(float) for label in self.labels}
        counts = Counter(labels)
        for doc, label in zip(docs, labels):
            vector = self._vector(doc)
            for term, weight in vector.items():
                sums[label][term] += weight
        self.centroids = {}
        for label in self.labels:
            mean = {term: weight / counts[label] for term, weight in sums[label].items()}
            norm = math.sqrt(sum(weight * weight for weight in mean.values()))
            self.centroids[label] = {term: weight / norm for term, weight in mean.items()} if norm else {}
        return self

    def _vector(self, counts: Counter) -> dict[str, float]:
        weights = {term: (1 + math.log(freq)) * self.idf[term]
                   for term, freq in counts.items() if freq and term in self.idf}
        norm = math.sqrt(sum(weight * weight for weight in weights.values()))
        return {term: weight / norm for term, weight in weights.items()} if norm else {}

    def predict_one(self, text: str) -> dict:
        if not hasattr(self, "centroids"):
            raise ValueError("Fit before prediction")
        vector = self._vector(Counter(tokenize(text)))
        scores = {label: sum(weight * self.centroids[label].get(term, 0.0)
                             for term, weight in vector.items()) for label in self.labels}
        all_zero = all(value == 0 for value in scores.values())
        label = None if all_zero else sorted(scores, key=lambda item: (-scores[item], item))[0]
        return {"label": label, "cosine_scores": scores,
                "all_zero_scores": all_zero,
                "score_note": "Similarity scores are not calibrated probabilities"}

    def predict(self, texts: list[str]) -> list[str | None]:
        return [self.predict_one(text)["label"] for text in texts]


class TfidfLogisticBaseline(TfidfCentroidBaseline):
    """Binary L2 logistic regression with a train-only TF-IDF vocabulary.

    Scores are model probabilities, not empirically calibrated probabilities.
    """

    def __init__(self, positive_label: str, l2: float = 0.1,
                 epochs: int = 400, learning_rate: float = 0.5):
        if l2 < 0 or epochs < 1 or learning_rate <= 0:
            raise ValueError("Invalid logistic optimization setting")
        self.positive_label = positive_label
        self.l2 = l2
        self.epochs = epochs
        self.learning_rate = learning_rate

    def fit(self, texts: list[str], labels: list[str]) -> "TfidfLogisticBaseline":
        if not texts or len(texts) != len(labels) or len(set(labels)) != 2:
            raise ValueError("Binary training requires texts and both classes")
        if self.positive_label not in labels:
            raise ValueError("Positive label absent from training")
        self.labels = sorted(set(labels))
        self.negative_label = next(label for label in self.labels if label != self.positive_label)
        docs = [Counter(tokenize(text)) for text in texts]
        document_frequency = Counter()
        for doc in docs:
            document_frequency.update(doc.keys())
        n = len(docs)
        self.idf = {term: math.log((1 + n) / (1 + df)) + 1
                    for term, df in document_frequency.items()}
        vectors = [self._vector(doc) for doc in docs]
        self.weights = defaultdict(float)
        prevalence = sum(label == self.positive_label for label in labels) / n
        self.intercept = math.log(prevalence / (1 - prevalence))
        for _ in range(self.epochs):
            gradient = defaultdict(float)
            bias_gradient = 0.0
            for vector, label in zip(vectors, labels):
                score = self.intercept + sum(self.weights[term] * value
                                             for term, value in vector.items())
                error = self._sigmoid(score) - (label == self.positive_label)
                bias_gradient += error
                for term, value in vector.items():
                    gradient[term] += error * value
            self.intercept -= self.learning_rate * bias_gradient / n
            for term in self.idf:
                self.weights[term] -= self.learning_rate * (
                    gradient[term] / n + self.l2 * self.weights[term])
        return self

    @staticmethod
    def _sigmoid(score: float) -> float:
        if score >= 0:
            return 1 / (1 + math.exp(-score))
        exp_score = math.exp(score)
        return exp_score / (1 + exp_score)

    def predict_proba(self, texts: list[str]) -> list[float]:
        if not hasattr(self, "weights"):
            raise ValueError("Fit before prediction")
        probabilities = []
        for text in texts:
            vector = self._vector(Counter(tokenize(text)))
            score = self.intercept + sum(self.weights[term] * value
                                         for term, value in vector.items())
            probabilities.append(self._sigmoid(score))
        return probabilities

    def predict(self, texts: list[str], threshold: float = 0.5) -> list[str]:
        if not 0 < threshold < 1:
            raise ValueError("Threshold must be between zero and one")
        return [self.positive_label if probability >= threshold else self.negative_label
                for probability in self.predict_proba(texts)]
