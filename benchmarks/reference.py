"""Independent integer references for the finite benchmark inputs."""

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


REFERENCES = {
    "modular_sum": modular_sum, "rolling_hash": rolling_hash, "collatz": collatz,
    "euclid": euclid, "branch_sum": branch_sum, "fibonacci": fibonacci,
    "digit_sum": digit_sum, "modular_power": modular_power,
    "divisor_count": divisor_count, "piecewise": piecewise,
}
