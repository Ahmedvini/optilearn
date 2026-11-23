"""Independent integer references for the finite benchmark inputs."""

from itertools import groupby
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
}
