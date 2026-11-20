"""Small OLS helpers: Newey-West standard errors and out-of-sample R^2."""

from dataclasses import dataclass

import numpy as np


@dataclass
class OLS:
    names: list[str]
    beta: np.ndarray
    se: np.ndarray
    r2: float
    n: int
    cov: np.ndarray | None = None  # HAC covariance of beta (constant first)

    def lincomb(self, w: dict[str, float]) -> tuple[float, float]:
        """Estimate and HAC standard error of sum(w[name] * beta[name])."""
        a = np.array([w.get(nm, 0.0) for nm in self.names])
        return float(a @ self.beta), float(np.sqrt(a @ self.cov @ a))

    @property
    def t(self) -> np.ndarray:
        return self.beta / self.se

    def predict(self, X: np.ndarray) -> np.ndarray:
        return _with_const(X) @ self.beta


def _with_const(X: np.ndarray) -> np.ndarray:
    return np.column_stack([np.ones(len(X)), X])


def ols_hac(y: np.ndarray, X: np.ndarray, names: list[str], lags: int = 5) -> OLS:
    """OLS with Newey-West (Bartlett kernel) standard errors."""
    Z = _with_const(X)
    beta, *_ = np.linalg.lstsq(Z, y, rcond=None)
    u = y - Z @ beta
    bread = np.linalg.pinv(Z.T @ Z)
    Zu = Z * u[:, None]
    meat = Zu.T @ Zu
    for k in range(1, lags + 1):
        g = Zu[k:].T @ Zu[:-k]
        meat += (1 - k / (lags + 1)) * (g + g.T)
    cov = bread @ meat @ bread
    r2 = 1 - (u @ u) / ((y - y.mean()) @ (y - y.mean()))
    return OLS(["const", *names], beta, np.sqrt(np.diag(cov)), float(r2), len(y), cov)


def oos_r2(y: np.ndarray, pred: np.ndarray, benchmark: np.ndarray) -> float:
    """Campbell-Thompson out-of-sample R^2 of `pred` against a benchmark forecast."""
    return float(1 - ((y - pred) ** 2).sum() / ((y - benchmark) ** 2).sum())
