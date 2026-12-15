"""有限元方法 HW3：第 2、6、8 题。运行 python hw3.py，结果写入当前目录。
依赖 NumPy 和 SciPy。无外部网格或专用有限元库。
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
from itertools import combinations, permutations, product
from pathlib import Path
import csv
import numpy as np
from numpy import pi, sin, cos
from scipy.sparse import coo_matrix, bmat, csc_matrix
from scipy.sparse.linalg import spsolve, cg


def mesh(N, d):
    """按坐标递增的所有路径划分方格/立方体，局部顶点编号递增。"""
    grid = np.array(list(product(range(N+1), repeat=d)))
    stride = (N+1)**np.arange(d-1, -1, -1)
    base = grid[(grid < N).all(axis=1)] @ stride
    steps = np.array([np.r_[0, np.cumsum(p)] for p in permutations(stride)])
    cells = (base[:, None, None] + steps).reshape(-1, d+1)
    i, j = np.array(list(combinations(range(d+1), 2))).T
    pairs = np.stack((cells[:, i], cells[:, j]), axis=-1)
    edges, eids = np.unique(pairs.reshape(-1, 2), axis=0, return_inverse=True)
    assert (edges[:, 0] < edges[:, 1]).all()
    bv = ((grid == 0) | (grid == N)).any(axis=1)
    # 两端点同属一个边界超平面，整条棱才位于边界上。
    a, b = grid[edges.T]
    be = ((a == b) & ((a == 0) | (a == N))).any(axis=1)
    return grid/N, cells, edges, eids.reshape(len(cells), -1), bv, be, i, j


def geometry(X):
    J = (X[1:] - X[0]).T
    G = np.linalg.inv(J)
    return np.vstack((-G.sum(axis=0), G)), abs(np.linalg.det(J))


def rule(d, order):
    """Duffy 变换后的张量 Gauss 积分。返回重心坐标及参考单元权重。"""
    z, w = np.polynomial.legendre.leggauss(order)
    ix = np.array(list(product(range(order), repeat=d))).T
    t = (z[ix]+1)/2
    wt = np.prod(w[ix]/2, axis=0)
    L = np.empty((len(wt), d+1))
    left = np.ones_like(wt)
    for k in range(d):
        wt *= left
        L[:, k+1] = left*t[k]
        left *= 1-t[k]
    L[:, 0] = left
    return L, wt


def assemble(rows, cols, local, shape):
    """把每个单元的矩阵相加到全局矩阵中。"""
    r, c = np.broadcast_arrays(rows[:, :, None], cols[:, None, :])
    return coo_matrix((np.asarray(local).ravel(), (r.ravel(), c.ravel())),
                      shape=shape).tocsr()


def scatter(ids, local, n):
    return np.bincount(ids.ravel(), np.asarray(local).ravel(), minlength=n)


def solve(A, rhs):
    sol = spsolve(A.tocsc(), rhs)
    assert np.linalg.norm(A @ sol - rhs) < 1.e-8 * np.linalg.norm(rhs)
    return sol


def constrained(A, rhs, free):
    u = np.zeros_like(rhs)
    u[free] = solve(A[free][:, free], rhs[free])
    return u


# ---------- 2. Morley ----------
def plate_data(X):
    x, y = X.T
    def g(t):
        return t*t*(1-t)**2, 2*t*(1-t)*(1-2*t), 2-12*t+12*t*t
    a, da, dda = g(x)
    b, db, ddb = g(y)
    f = 24*(a+b) + 2*dda*ddb
    # 用 (xx, sqrt(2) xy, yy) 表示对称 Hessian，欧氏积即 Frobenius 积。
    return f, np.column_stack((dda*b, np.sqrt(2)*da*db, a*ddb))


def export_morley(N, P, T, E, ids, normals, free, uh, coefficients):
    """导出全局自由度及每个三角形上的物理坐标多项式，包括边界数据。"""
    with open(f'q2_dofs_N{N}.csv', 'w', newline='', encoding='utf-8') as stream:
        out = csv.writer(stream)
        out.writerow(['id', 'type', 'x', 'y', 'nx', 'ny', 'boundary', 'value'])
        for k, pt in enumerate(P):
            out.writerow([k, 'vertex', *pt, '', '', int(not free[k]), uh[k]])
        for j, edge in enumerate(E):
            k = len(P) + j
            out.writerow([k, 'normal', *P[edge].mean(axis=0), *normals[j],
                          int(not free[k]), uh[k]])
    with open(f'q2_uh_N{N}.csv', 'w', newline='', encoding='utf-8') as stream:
        out = csv.writer(stream)
        out.writerow(['cell', 'x0', 'y0', 'x1', 'y1', 'x2', 'y2',
                      'c00', 'c10', 'c01', 'c20', 'c11', 'c02'])
        for k, (tri, I, C) in enumerate(zip(T, ids, coefficients)):
            X = P[tri]
            # r,s = (x-x0,y-y0) 乘以重心坐标梯度矩阵的转置。
            G = geometry(X)[0][1:]
            c = C @ uh[I]
            linear = G.T @ c[1:3]
            quad = G.T @ np.array([[c[3], c[4]/2], [c[4]/2, c[5]]]) @ G
            # 物理坐标展开 c00 + c10*x + c01*y + c20*x² + c11*xy + c02*y²。
            constant = c[0] - linear @ X[0] + X[0] @ quad @ X[0]
            linear = linear - 2*quad @ X[0]
            out.writerow([k, *X.ravel(), constant, *linear, quad[0,0],
                          2*quad[0,1], quad[1,1]])


def morley(N, order=8, export=False):
    P, T, E, TE, bv, be, i, j = mesh(N, 2)
    nv = len(P)
    ids = np.column_stack((T, nv+TE))
    free = ~np.r_[bv, be]
    nd = len(free)
    tang = P[E[:, 1]] - P[E[:, 0]]
    normals = np.column_stack((-tang[:, 1], tang[:, 0]))
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    L, w = rule(2, order)
    # 局部多项式基 1, r, s, r², rs, s²，其中 r=lambda_1, s=lambda_2 (从 0 编号)
    r, s = L[:, 1:].T
    mon = np.column_stack((np.ones_like(r), r, s, r*r, r*s, s*s))
    mid = (np.eye(3)[i, 1:] + np.eye(3)[j, 1:])/2
    value = np.array([[1,0,0,0,0,0], [1,1,0,1,0,0], [1,0,1,0,0,1]])
    Hs, As, Ds, Fs, dets = [], [], [], [], []
    coefficients = []
    for tri, ed in zip(T, TE):
        X = P[tri]
        G, det = geometry(X)
        a, b = G[1:]
        dr, ds = (normals[ed] @ G[1:].T).T
        rm, sm = mid.T
        deriv = np.column_stack((np.zeros(3), dr, ds, 2*rm*dr,
                                 sm*dr+rm*ds, 2*sm*ds))
        C = np.linalg.inv(np.vstack((value, deriv)))  # 每列是一个对偶基函数
        if export:
            coefficients.append(C)
        Hmon = np.array([2*np.outer(a,a), np.outer(a,b)+np.outer(b,a),
                         2*np.outer(b,b)])
        H = C[3:].T @ np.column_stack((Hmon[:,0,0], np.sqrt(2)*Hmon[:,0,1],
                                        Hmon[:,1,1]))
        lap = H[:,0]+H[:,2]
        As.append(det/2 * (H @ H.T))
        Ds.append(det/2 * np.outer(lap, lap))
        Fs.append((mon @ C).T @ (w*det*plate_data(L @ X)[0]))
        Hs.append(H)
        dets.append(det)
    A = assemble(ids, ids, As, (nd, nd))
    D = assemble(ids, ids, Ds, (nd, nd))
    F = scatter(ids, Fs, nd)
    # 任一内顶点基函数均在 D 的核中。检查顶点对应行及右端相容性。
    vtx = np.flatnonzero(~bv)
    assert np.max(np.abs(D[vtx][:, free].data), initial=0.) < 1.e-9
    # 检验解答中的中心顶点基函数，细网格上它的载荷未必是最大值。
    assert N % 2 == 0
    center = (N//2)*(N+2)
    assert np.allclose(P[center], 0.5)
    load = F[center]
    assert abs(load - (5/N**2 - 12/N**4 + 404/(35*N**6))) < 1.e-12
    assert load > 1.e-10
    uh = constrained(A, F, free)
    if export:
        export_morley(N, P, T, E, ids, normals, free, uh, coefficients)
        residual = np.linalg.norm((A @ uh - F)[free])/np.linalg.norm(F[free])
        print(f'N={N}, uh(1/2,1/2)={uh[center]:.12f}, relative residual={residual:.3e}')
    err = 0.
    for tri, I, H, det in zip(T, ids, Hs, dets):
        diff = plate_data(L @ P[tri])[1] - uh[I] @ H
        err += det * (w @ (diff**2).sum(axis=1))
    return np.sqrt(err), load, int(free.sum())


# ---------- 6. 对称梯度 Stokes ----------
def stokes_data(X):
    x, y = (pi*X).T
    sx, sy, cx, cy = sin(x), sin(y), cos(x), cos(y)
    Sx, Sy, Cx, Cy = sin(2*x), sin(2*y), cos(2*x), cos(2*y)
    f = np.column_stack((2*pi**3*(1-2*Cx)*Sy - pi*sx*cy,
                        -2*pi**3*(1-2*Cy)*Sx - pi*cx*sy))
    grad = pi**2*np.column_stack((Sx*Sy, 2*sx**2*Cy,
                                  -2*sy**2*Cx, -Sx*Sy))
    return f, grad.reshape(-1, 2, 2), cx*cy


def stokes(N, order=8, check_equal=True, export=False):
    P, T, E, TE, bv, be, i, j = mesh(N, 2)
    nv, ns = len(P), len(P)+len(E)
    ids = np.column_stack((T, nv+TE))
    vel = np.column_stack((ids, ns+ids))
    scalar_free = ~np.r_[bv, be]
    free = np.tile(scalar_free, 2)
    L, w = rule(2, order)
    V = np.column_stack((L*(2*L-1), 4*L[:,i]*L[:,j]))
    def grads(G):
        return np.concatenate(((4*L-1)[:,:,None]*G,
               4*(L[:,i,None]*G[j]+L[:,j,None]*G[i])), axis=1)
    As, Bs, Fs, Ms, low = [], [], [], [], []
    for tri in T:
        X = P[tri]
        G, det = geometry(X)
        W = det*w
        D = grads(G)
        dx, dy = D[:,:,0], D[:,:,1]
        xx = dx.T @ (W[:,None]*dx)
        yy = dy.T @ (W[:,None]*dy)
        yx = dy.T @ (W[:,None]*dx)
        # 2 eps(u):eps(v)，速度按分量排列，nu = 1
        As.append(np.block([[2*xx+yy, yx], [yx.T, xx+2*yy]]))
        Bs.append(-L.T @ (W[:,None]*np.hstack((dx,dy))))
        Fs.append((stokes_data(L @ X)[0].T @ (W[:,None]*V)).ravel())
        Ms.append(W @ L)
        low.append(-np.outer(W @ L, G.T.ravel()))
    A = assemble(vel, vel, As, (2*ns, 2*ns))[free][:,free]
    B = assemble(T, vel, Bs, (nv, 2*ns))[:,free]
    F = scatter(vel, Fs, 2*ns)[free]
    m = scatter(T, Ms, nv)
    M = csc_matrix(m[:, None])
    K = bmat([[A, B.T, None], [B, None, M], [None, M.T, None]], format='csc')
    z = solve(K, np.r_[F, np.zeros(nv+1)])
    U = np.zeros(2*ns)
    U[free] = z[:free.sum()]
    U = U.reshape(2, ns)
    p = z[-nv-1:-1]
    assert abs(m @ p) < 1.e-10
    if export:
        # 二次速度在顶点及边中点取值，一次压力在顶点取值。
        nodes = np.vstack((P, P[E].mean(axis=1)))
        with Path(f'q6_solution_N{N}.csv').open('w', newline='', encoding='utf-8') as out:
            writer = csv.writer(out, lineterminator='\n')
            writer.writerow(['node', 'x', 'y', 'u1', 'u2', 'pressure'])
            for k, (x, y) in enumerate(nodes):
                writer.writerow(['vertex' if k < nv else 'midpoint', x, y,
                                 U[0,k], U[1,k], p[k] if k < nv else ''])
    eu, ep = 0., 0.
    for tri, I in zip(T, ids):
        X = P[tri]
        G, det = geometry(X)
        _, du, pr = stokes_data(L @ X)
        eu += det * (w @ ((du - U[:,I] @ grads(G))**2).sum(axis=(1,2)))
        ep += det * (w @ (pr - L @ p[tri])**2)
    if not check_equal:
        return np.sqrt(eu), np.sqrt(ep)
    # 对比 P1/P1，加入零均值条件后检查压力核，不求解奇异系统。
    B1 = assemble(T, np.column_stack((T, T+nv)), low,
                  (nv, 2*nv))[:, np.tile(~bv, 2)]
    test = np.column_stack((B1.toarray(), m))
    nullity = nv - np.linalg.matrix_rank(test, tol=1.e-11)
    color = np.rint(N*P.sum(axis=1)).astype(int) % 3
    q = np.where(color == 0, 2., -1.)
    assert np.max(np.abs(test.T @ q)) < 1.e-12 and nullity > 0
    return np.sqrt(eu), np.sqrt(ep), int(nullity)


# ---------- 8. 最低阶 Nédélec ----------
def maxwell_data(X):
    x, y, z = (pi*X).T
    sx, sy, sz = sin(x), sin(y), sin(z)
    cx, cy, cz = cos(x), cos(y), cos(z)
    u = np.column_stack((sy*sz, sz*sx, sx*sy))
    curl = pi*np.column_stack((sx*(cy-cz), sy*(cz-cx), sz*(cx-cy)))
    return u, curl


def nedelec(N, order=6, export=False):
    P, T, E, TE, _, be, i, j = mesh(N, 3)
    L, w = rule(3, order)
    def basis(X):
        G, det = geometry(X)
        V = L[:,i,None]*G[j] - L[:,j,None]*G[i]  # 积分点、棱、分量
        C = 2*np.cross(G[i], G[j])
        return V, C, det
    As, Fs = [], []
    for tet in T:
        X = P[tet]
        V, C, det = basis(X)
        f = (1+2*pi**2)*maxwell_data(L @ X)[0]
        R = V.transpose(0,2,1).reshape(-1,6)
        mass = R.T @ (np.repeat(w,3)[:,None]*R)
        As.append(det*(mass + C @ C.T/6))
        Fs.append(det*(R.T @ (w[:,None]*f).ravel()))
    A = assemble(TE, TE, As, (len(E),len(E)))
    F = scatter(TE, Fs, len(E))
    if N < 16:
        uh = constrained(A, F, ~be)
    else:
        # 细三维网格采用共轭梯度法，避免稀疏直接分解占用大量内存。
        K, rhs = A[~be][:, ~be], F[~be]
        uh = np.zeros_like(F)
        sol, info = cg(K, rhs, rtol=1.e-11, atol=0., maxiter=5000)
        assert info == 0 and np.linalg.norm(K @ sol - rhs) < 1.e-8*np.linalg.norm(rhs)
        uh[~be] = sol
    if export:
        # 以全局编号递增为正向，保存有向棱积分（含已置零的边界棱）。
        with Path(f'q8_solution_N{N}.csv').open('w', newline='', encoding='utf-8') as out:
            writer = csv.writer(out, lineterminator='\n')
            writer.writerow(['edge', 'start', 'end', 'x0', 'y0', 'z0',
                             'x1', 'y1', 'z1', 'boundary', 'line_integral'])
            for k, (a, b) in enumerate(E):
                writer.writerow([k, a, b, *P[a], *P[b], int(be[k]), uh[k]])
    eu, ec = 0., 0.
    for tet, I in zip(T, TE):
        X = P[tet]
        V, C, det = basis(X)
        u, curl = maxwell_data(L @ X)
        eu += det * (w @ ((u - uh[I] @ V)**2).sum(axis=1))
        ec += det * (w @ ((curl - uh[I] @ C)**2).sum(axis=1))
    return np.sqrt(eu), np.sqrt(ec), int((~be).sum())


def report(name, method, levels, d, errors, details):
    header = ['N', 'h']
    for key in errors:
        header.extend([key, key+'_rate'])
    header.extend(details)
    rows = []
    prev = None
    for N in levels:
        ans = method(N)
        row = [N, np.sqrt(d)/N]
        for k in range(len(errors)):
            rate = '' if prev is None else np.log2(prev[k]/ans[k])
            row.extend([ans[k], rate])
        row.extend(ans[len(errors):])
        rows.append(row)
        prev = ans
    with Path(name+'.csv').open('w', newline='', encoding='utf-8') as out:
        csv.writer(out).writerows([header]+rows)
    print(name, *header)
    for row in rows:
        print('  '.join(f'{x:.9g}' if isinstance(x, (float, np.floating))
                        else str(x or '-') for x in row))


if __name__ == '__main__':
    report('q2_morley', lambda n: morley(n, export=True), (4,8,16), 2, ['broken_Hessian'],
           ['center_vertex_load', 'free_dofs'])
    report('q6_stokes', lambda n: stokes(n, export=True), (4,8,16), 2, ['velocity_H1_semi', 'pressure_L2'],
           ['P1_P1_mean_zero_pressure_nullity'])
    report('q8_nedelec', lambda n: nedelec(n, export=True), (2,4,8,16), 3,
           ['field_L2', 'curl_L2'],
           ['free_edges'])

    # 补充加密。第 6 题在细网格上略过等阶元稠密秩计算。
    import sys
    if '--extra' in sys.argv:
        report('q2_extra', morley, (16,32), 2, ['broken_Hessian'],
               ['center_vertex_load', 'free_dofs'])
        report('q6_extra', lambda n: stokes(n, check_equal=False),
               (16,32,64,128), 2, ['velocity_H1_semi', 'pressure_L2'], [])
