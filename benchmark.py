"""Measure offline archive preparation. No BLE traffic or disk writes."""

import argparse
import functools
import operator
import platform
import statistics
import timeit
from pathlib import Path

import fit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()

    def prepare():
        return fit.load(args.archive)

    def verify_again():
        for image in prepare():
            if functools.reduce(operator.xor, image, 0) != 0:
                raise ValueError("Non-zero XOR across the transmitted image.")

    verify_again()  # Warm the file cache and independently check the stored trailers.
    print(f"Python {platform.python_version()} on {platform.system()}")
    for label, fn in [
        ("Preparation", prepare),
        ("Preparation plus full XOR pass", verify_again),
    ]:
        samples = timeit.repeat(fn, number=1, repeat=5)
        print(
            f"{label} | median of 5 runs | {statistics.median(samples) * 1000:.1f} ms"
        )


if __name__ == "__main__":
    main()
