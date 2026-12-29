"""Project the same saved fifth-cycle error onto two nested P1 spaces.

This diagnostic uses exact coarse solves, with neither smoothing nor a new
V-cycle.  It does not modify the iteration history or the recorded solutions.
"""
from pathlib import Path

import numpy as np
from scipy.sparse.linalg import spsolve

from jump_multigrid import VCycle, assemble, prolongation


def sixth_cycle(snapshot):
    """Return the correction added on n=32 before post-smoothing, and the
    n=4 direct solution interpolated to n=32 for comparison."""
    returned = {}

    class RecordedCycle(VCycle):
        def cycle(self, b, u=None, level=0):
            value = super().cycle(b, u, level)
            returned[level] = value
            return value

    A, b, mesh = assemble(32, snapshot['material'], 1e6)
    mg = RecordedCycle(A, 32, 4)
    mg.cycle(b, snapshot['u5'])
    P = mg.levels[0].P
    correction = P @ returned[1]
    for level in mg.levels[1:-1]:
        P = P @ level.P
    coarse = P @ returned[len(mg.levels) - 1]
    full = np.zeros((len(mesh['node']), 2))
    full[mesh['free']] = np.column_stack((correction, coarse))
    return full.T


def project(snapshot):
    """Return (projected correction, fraction of squared A-norm removed)."""
    A, _, mesh = assemble(32, snapshot['material'], 1e6)
    assert np.array_equal(mesh['free'], snapshot['free'])
    assert np.array_equal(mesh['node'], snapshot['node'])
    error = snapshot['error5']
    initial = error @ (A @ error)
    reports = {}
    P = prolongation(16) @ prolongation(8)
    for n in (8, 4):
        if n == 4:
            P = P @ prolongation(4)
        coarse = P.T @ A @ P
        rhs = P.T @ (A @ error)
        c = spsolve(coarse, rhs)
        q = P @ c
        remainder = error - q
        # Energy orthogonality makes ||q||_A^2 equal to the energy decrease.
        fraction = (q @ (A @ q)) / initial
        direct = 1 - (remainder @ (A @ remainder)) / initial
        np.testing.assert_allclose(fraction, direct, rtol=1e-7, atol=1e-9)
        np.testing.assert_allclose(coarse @ c, rhs, rtol=1e-7, atol=1e-10)
        full = np.zeros(len(mesh['node']))
        full[mesh['free']] = q
        reports[n] = (full, fraction)
    return reports


if __name__ == '__main__':
    with np.load(Path(__file__).resolve().parents[1] / 'data/slow_sample.npz') as z:
        for n, (_, fraction) in project(z).items():
            print(f'n={n}: removed {100*fraction:.8f}% of the original error energy')
