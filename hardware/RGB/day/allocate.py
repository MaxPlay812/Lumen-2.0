"""Group nearby cathodes and fit the channel order to each QFN (pure numpy)."""
import numpy as np


def _hungarian(cost):
    """Exact Jonker-Volgenant / Kuhn-Munkres assignment for rectangular matrix."""
    a = np.asarray(cost, dtype=float)
    transposed = False
    if a.shape[0] > a.shape[1]:
        a = a.T
        transposed = True
    n, m = a.shape
    u = np.zeros(n + 1)
    v = np.zeros(m + 1)
    p = np.zeros(m + 1, dtype=int)
    way = np.zeros(m + 1, dtype=int)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = np.full(m + 1, np.inf)
        used = np.zeros(m + 1, dtype=bool)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = np.inf
            j1 = 0
            row = a[i0 - 1]
            for j in range(1, m + 1):
                if not used[j]:
                    cur = row[j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    row_ind = np.arange(n)
    col_ind = np.empty(n, dtype=int)
    for j in range(1, m + 1):
        if p[j] != 0:
            col_ind[p[j] - 1] = j - 1
    if transposed:
        order = np.argsort(col_ind)
        return col_ind[order], row_ind[order]
    return row_ind, col_ind


def _cdist(a, b):
    diff = a[:, None, :] - b[None, :, :]
    return np.sqrt(np.sum(diff * diff, axis=2))


def allocate(xy, groups, origins=None):
    """Assign each LED pixel to (bank, sw_row, cs_triplet) minimizing wire length."""
    if origins is None:
        origins = [(-8.75, 0.0), (8.75, 0.0), (0.0, -8.75)]
    result = {}
    for bank, indices in enumerate(groups):
        sign = [1, -1, 1][bank]
        origin = np.array(origins[bank], dtype=float)

        def pin(n):
            edge, t = divmod(n - 1, 15)
            a, d = 3.395, 0.4 * (t - 7)
            return origin + sign * np.array([(a, d), (-d, a), (-a, -d), (d, -a)][edge])

        sw = np.array([pin(i) for i in [*range(32, 38), *range(40, 46)]])
        cs = np.array([pin(i) for i in [15, 16, *range(18, 32), *range(46, 60), 1, 2, 3]]).reshape(11, 3, 2).mean(axis=1)
        pts = np.array([xy[i] for i in indices], dtype=float) * 1.25
        # Balanced capacitated k-means seeded from physical pin centroids.
        centers = cs.copy()
        slots = np.arange(len(indices)) % 11
        for _ in range(10):
            labels = slots[_hungarian(_cdist(pts, centers[slots]) ** 2)[1]]
            centers = np.array([pts[labels == j].mean(axis=0) for j in range(11)])
        columns = _hungarian(_cdist(centers, cs))[1]
        lines = sw.copy()
        for col in np.argsort(_cdist(centers, sw).min(axis=1)):
            members = np.flatnonzero(labels == col)
            row = _hungarian(_cdist(pts[members], lines))[1]
            for i, r in zip(members, row):
                result[indices[i]] = (bank, int(r), int(columns[col]))
            lines[row] = pts[members]
    return result
