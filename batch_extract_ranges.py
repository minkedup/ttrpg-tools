#!/usr/bin/env python3
"""
Use the provided range TOML configuration file to slice the source PDF into a
series of other PDFs based off of page ranges.

System Dependencies:
- qpdf
- pdfunite (poppler-utils)

A slice file is used to slice the PDF - it must be of an equivalent TOML format
to the following,

```toml
[[slice]]
name = "out_file_name_without_extension"
ranges = [[start_index, end_index], ...]
```
"""

from typing import TypedDict, Iterable, Sequence, Any
import os.path
import asyncio
import tomllib
import argparse

import extract_ranges as extract


class SliceEntry(TypedDict):
    """
    A range entry to be turned into a slice.
    """

    name: str
    ranges: Sequence[extract.PageRange]


async def run(source: str, outdir: str, entries: Iterable[SliceEntry]) -> None:
    """
    Extract each slice entry into its own file in the output directory.
    """
    assert os.path.isdir(outdir)
    tasks = []

    for entry in entries:
        out_file_name = entry["name"] + ".pdf"
        out_file_path = os.path.join(outdir, out_file_name)

        slices = entry["ranges"]

        task = extract.move_slices_into(source, out_file_path, slices)
        tasks.append(task)

    await asyncio.gather(*tasks)


def _load_slice_file(path: str) -> Sequence[SliceEntry]:
    """
    Load SliceEntry(s) from the slice file - fail fast if there's an issue with
    formatting.
    """

    if not os.path.isfile(path):
        raise RuntimeError(f"slice path '{path}' does not exist")

    with open(path, "rb") as file:
        loaded = tomllib.load(file)

    if ("slice" not in loaded) or (not isinstance(loaded["slice"], list)):
        raise RuntimeError("top-level 'slice' must exist and be an array")

    raw_slice: list[Any] = loaded["slice"]

    for i, item in enumerate(raw_slice):
        if not isinstance(item, dict):
            raise RuntimeError(f"slice[{i}] must be an object")

        if ("name" not in item) or (not isinstance(item["name"], str)):
            raise RuntimeError(f"slice[{i}] must have 'name' and be str")

        if ("ranges" not in item) or (not isinstance(item["ranges"], list)):
            raise RuntimeError(f"slice[{i}] must have 'ranges' and be list")

        raw_ranges = item["ranges"]

        for j, raw_range in enumerate(raw_ranges):
            if not isinstance(raw_range, list):
                raise RuntimeError(f"slice[{i}].ranges[{j}] must be a list")

            if not all(map(lambda v: isinstance(v, int), raw_range)):
                raise RuntimeError(f"slice[{i}].ranges[{j}] must be all ints")

    return raw_slice


def main() -> None:
    """
    Parse arguments and slice file - drive extraction.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "pdf_file", metavar="PDF_FILE", help="the pdf file to extract slices from"
    )
    parser.add_argument(
        "slice_file",
        metavar="SLICE_FILE",
        help="slices definition file",
    )
    parser.add_argument("-o", "--out-dir", help="output directory", required=True)
    args = parser.parse_args()

    slices = _load_slice_file(args.slice_file)
    asyncio.run(run(args.pdf_file, args.out_dir, slices))


if __name__ == "__main__":
    main()
