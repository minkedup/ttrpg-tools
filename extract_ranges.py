#!/usr/bin/env python3
"""
Use the provided slices to slice subsets of pages out of a source PDF and into a
new separate PDF.

System Dependencies:
- qpdf
- pdfunite (poppler-utils)
"""

from typing import Iterable, TypeAlias
import os.path
import asyncio
import tempfile
import argparse
import subprocess

PageRange: TypeAlias = tuple[int, int]


async def move_slices_into(
    src_path: str, dst_path: str, slices: Iterable[PageRange]
) -> None:
    """
    Extract the given page range slices from src_path and create a new PDF file
    at dst_path.
    """

    with tempfile.TemporaryDirectory() as tmpdir:
        paths = []

        for i, pages_slice in enumerate(slices):
            slice_path = os.path.join(tmpdir, f"slice_{i}.pdf")
            paths.append(slice_path)

            range_arg = "-".join(map(str, pages_slice))
            subset_cmd = [
                "qpdf",
                src_path,
                "--pages",
                ".",
                range_arg,
                "--",
                slice_path,
            ]

            subset_proc = await asyncio.create_subprocess_exec(
                *subset_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await subset_proc.wait()

            if subset_proc.returncode is not None and subset_proc.returncode != 0:
                raise RuntimeError(f"qpdf return error code {subset_proc.returncode}")

        unite_cmd = ["/usr/bin/pdfunite", *paths, dst_path]

        unite_proc = await asyncio.create_subprocess_exec(
            *unite_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await unite_proc.wait()

        if unite_proc.returncode is not None and unite_proc.returncode != 0:
            raise RuntimeError(f"pdfunite return error code {unite_proc.returncode}")

        subprocess.run(unite_cmd, check=True, capture_output=False)


def main() -> None:
    def _parse_range(value: str) -> tuple[int, int]:
        if "-" not in value:
            raise ValueError("range must be separated by '-'")

        parts = map(str.strip, value.split("-"))
        ints = list(map(int, parts))

        if len(ints) != 2:
            raise ValueError("two number must be specified")

        a, b, *_ = ints

        if a > b:
            raise ValueError("second value must be <= first")

        return tuple([a, b])  # ty: ignore[invalid-return-type]

    parser = argparse.ArgumentParser()
    parser.add_argument("input", help="the pdf file to extract slices from")
    parser.add_argument(
        "-r",
        "--range",
        help="page range in the form idx-idx",
        action="append",
        type=_parse_range,
    )
    parser.add_argument(
        "-o",
        "--output",
        help="output file (default %(default)s)",
        default="combined.pdf",
    )
    args = parser.parse_args()

    asyncio.run(move_slices_into(args.input, args.output, args.range))


if __name__ == "__main__":
    main()
