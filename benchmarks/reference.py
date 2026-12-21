"""Independent integer references for the finite benchmark inputs."""

from bisect import bisect_left
from collections import Counter, deque
from itertools import accumulate, groupby
from math import gcd, isqrt


def modular_sum(n):
    return n * (n + 1) // 2 % 65521


def rolling_hash(n):
    value = 17
    for i in range(1, n + 1):
        value = (value * 31 + i) % 65521
    return value


def collatz(n):
    total = 0
    for i in range(1, n + 1):
        value = i % 500 + 2
        while value != 1:
            value = 3 * value + 1 if value & 1 else value // 2
            total += 1
    return total


def euclid(n):
    return sum(gcd(1 + i % 997, 1 + i % 421) for i in range(1, n + 1))


def branch_sum(n):
    return sum(i % 857 if i % 7 < 3 else -(i % 463) for i in range(1, n + 1))


def fibonacci(n):
    def pair(index):
        if index == 0:
            return 0, 1
        a, b = pair(index // 2)
        c = a * (2 * b - a) % 65521
        d = (a * a + b * b) % 65521
        return (d, (c + d) % 65521) if index & 1 else (c, d)
    return pair(n)[0]


def digit_sum(n):
    return sum(int(digit) for i in range(1, n + 1) for digit in str(i))


def modular_power(n):
    return sum(pow(i % 97 + 2, i % 14 + 1, 65521) for i in range(1, n + 1)) % 65521


def divisor_count(n):
    return sum(
        sum(1 if d * d == i else 2 for d in range(1, isqrt(i) + 1) if i % d == 0)
        for i in range(1, n + 1)
    )


def piecewise(n):
    return sum(
        (i % 127) * (i % 17) if i % 5 == 0 else i % 53 + 17
        for i in range(1, n + 1)
    )


def prime_count(n):
    prime = bytearray(b"\x01") * (n + 1)
    prime[0:2] = b"\x00\x00"
    for divisor in range(2, isqrt(n) + 1):
        if prime[divisor]:
            start = divisor * divisor
            prime[start::divisor] = bytes((n - start) // divisor + 1)
    return sum(prime)


def circle_points(n):
    return sum(isqrt(n * n - x * x) for x in range(1, n + 1))


def integer_root(n):
    return sum(map(isqrt, range(1, n + 1)))


def compositions(n):
    counts = [1] + [0] * n
    for weight in (3, 5, 7):
        for total in range(weight, n + 1):
            counts[total] += counts[total - weight]
    return counts[n]


def interval_coverage(n):
    starts = ((13 * i + 5) % 64 for i in range(n))
    return sum(min(64 - start, (7 * i + 3) % 19) for i, start in enumerate(starts))


def matrix_trace(n):
    def contribution(seed):
        left = [[(seed + 3 * r + 5 * c) % 19 for c in range(4)] for r in range(4)]
        right = [[(2 * seed + 7 * r + c) % 17 for c in range(4)] for r in range(4)]
        return sum(sum(a * b for a, b in zip(row, col)) for row, col in zip(left, zip(*right)))
    return sum(map(contribution, range(n)))


def triangle_count(n):
    return sum(n + 1 - max(i, n - i + 1) for i in range(1, n + 1))


def polynomial_scan(n):
    coefficients = (1, 4, 9, 16, 25)
    return sum(sum(weight * (i % 113)**power
                   for power, weight in enumerate(coefficients)) for i in range(n)) % 65521


def inversion_count(n):
    counts = [0] * 113
    inversions = 0
    for i in range(n):
        value = (7 * i + 3) % 113
        inversions += sum(counts[value + 1:])
        counts[value] += 1
    return inversions


def run_length(n):
    values = ((i // 7 + i % 17) // 3 % 11 for i in range(n))
    return sum(sum(1 for _ in run)**2 for _, run in groupby(values))


def array_reverse(n):
    state = n % 509
    total = 0
    for sweep in range(200):
        values = []
        for i in range(n):
            state = (state * 31 + i + sweep) % 509
            values.append(state)
        total += sum((1 + 17 * i % 13) * x for i, x in enumerate(values[::-17]))
    return total


def histogram(n):
    state = 37
    counts = Counter()
    for _ in range(n):
        state = (state * 73 + 19) % 4093
        counts[state % 64] += 1
    return sum((bucket + 1) * count for bucket, count in counts.items())


def prefix_sum(n):
    total = 0
    for sweep in range(250):
        prefix = list(accumulate(((7 * i + 3 * sweep) % 113 for i in range(n)), initial=0))
        total += sum((prefix[i + 16] - prefix[i]) % 17 for i in range(0, n - 15, 7))
    return total


def binary_search(n):
    values = [i * 3 + i // 7 for i in range(2048)]
    seed = 109
    total = 0
    for _ in range(n):
        seed = (seed * 19 + 5) % 8191
        total += bisect_left(values, seed)
    return total % 1000003


def rotate_window(n):
    window = deque([0] * 127, maxlen=127)
    total = 0
    state = 401
    for _ in range(n):
        state = (state * 53 + 17) % 4093
        window.append(state)
        total += sum(window) > 260000
    return total


def selection_sort(n):
    state = n % 4093
    values = []
    for _ in range(n):
        state = (state * 896 + 37) % 4093
        values.append(state)
    return sum((1 + 7 * i % 17) * x for i, x in enumerate(sorted(values)[::7]))


def linear_probe(n):
    seed = n % 1021
    distinct = 0
    for start in range(0, n, 800):
        keys = set()
        for _ in range(min(800, n - start)):
            seed = (seed * 73 + 41) % 1021
            keys.add(seed % 383 + 1)
        distinct += len(keys)
    return n - distinct


def edit_distance(n):
    left = [(7 * i + n) % 13 for i in range(1, n + 1)]
    right = [(11 * j + 3) % 13 for j in range(1, n + 1)]
    grid = [list(range(n + 1))]
    for i, value in enumerate(left, 1):
        prior = grid[-1]
        row = [i]
        for j, match in enumerate(right, 1):
            row.append(min(prior[j - 1] + (value != match), row[j - 1] + 1, prior[j] + 1))
        grid.append(row)
    return grid[-1][-1]


REFERENCES = {
    "modular_sum": modular_sum, "rolling_hash": rolling_hash, "collatz": collatz,
    "euclid": euclid, "branch_sum": branch_sum, "fibonacci": fibonacci,
    "digit_sum": digit_sum, "modular_power": modular_power,
    "divisor_count": divisor_count, "piecewise": piecewise,
    "prime_count": prime_count, "circle_points": circle_points, "integer_root": integer_root,
    "compositions": compositions, "interval_coverage": interval_coverage,
    "matrix_trace": matrix_trace, "triangle_count": triangle_count,
    "polynomial_scan": polynomial_scan, "inversion_count": inversion_count,
    "run_length": run_length,
    "array_reverse": array_reverse, "histogram": histogram, "prefix_sum": prefix_sum,
    "binary_search": binary_search, "rotate_window": rotate_window,
    "selection_sort": selection_sort, "linear_probe": linear_probe,
    "edit_distance": edit_distance,
}
