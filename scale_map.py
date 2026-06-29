"""
Scale a gridded battle map depending on hints about its size - also, slice it
into sheets for printing.

System Dependencies:
- cpdf
- pdfinfo (poppler-utils)
"""

from typing import TypeAlias, Literal, Iterable
import re
import math
import os.path
import asyncio
import tempfile
import argparse
import statistics
import dataclasses


@dataclasses.dataclass(frozen=True)
class PdfInfo:
    # Page size: <float> x <float> (width x height)
    page_size: tuple[float, float]
    # Pages: <int>
    pages: int


async def _parse_pdf_info(path: str) -> PdfInfo:
    """
    Use `pdfinfo` to parse PDF information.
    """

    process = await asyncio.create_subprocess_exec(
        "pdfinfo",
        path,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, _ = await process.communicate()

    if process.returncode is not None and process.returncode != 0:
        raise RuntimeError(f"pdfinfo returned {process.returncode}")

    out = stdout.decode("utf-8")

    pages: int | None = None
    page_size: tuple[float, float] | None = None

    for line in out.splitlines():
        strip = line.strip()

        if strip.startswith("Pages:"):
            pages = int(strip[6:].strip())
            continue

        if strip.startswith("Page size:"):
            postfix = strip[10:].strip()
            assert postfix.endswith("pts")

            x_portion = postfix[:-3].strip()

            str_parts = map(str.strip, x_portion.split("x"))
            float_parts = map(float, str_parts)

            parts = list(float_parts)
            assert len(parts) == 2

            page_size = tuple(parts)  # ty: ignore[invalid-assignment]
            continue

    assert pages is not None
    assert page_size is not None

    return PdfInfo(page_size, pages)


async def _scale_page(
    input: str, output: str, x_factor: float, y_factor: float
) -> None:
    """
    Use `cpdf` to scale a page.
    """

    command = [
        "cpdf",
        "-scale-page",
        f'"{x_factor} {y_factor}"',
        input,
        "-o",
        output,
    ]

    process = await asyncio.create_subprocess_shell(
        " ".join(command),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await process.wait()

    if process.returncode is not None and process.returncode != 0:
        raise RuntimeError(f"cpdf returned {process.returncode}")


async def _chop_page(input: str, output: str, x_pages: int, y_pages: int) -> None:
    """
    Use `cpdf` to chop a page into a series of pages.
    """

    command = [
        "cpdf",
        "-chop",
        f'"{x_pages} {y_pages}"',
        input,
        "-o",
        output,
    ]

    process = await asyncio.create_subprocess_shell(
        " ".join(command),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await process.wait()

    if process.returncode is not None and process.returncode != 0:
        raise RuntimeError(f"cpdf returned {process.returncode}")


Dimension: TypeAlias = Literal["vertical"] | Literal["horizontal"]
DimensionShorthand: TypeAlias = Literal["v"] | Literal["h"]

SizeHint: TypeAlias = tuple[float, Dimension | DimensionShorthand]


_PAGE_NAME_SIZES = {
    "usletterportrait": (612, 792),
    "usletterlandscape": (792, 612),
}


async def run(
    input: str,
    output: str,
    square_hints: Iterable[SizeHint],
    target_in_per_square: float,
) -> None:
    """
    Scale the page then chop it dimensionally.
    """
    pdf_info = await _parse_pdf_info(input)

    target_pt_per_square = round(target_in_per_square * 72, 1)

    # Collection of reference existing points per squares.
    pt_per_square_s = []

    for square_amount, hint_dimension in square_hints:
        if hint_dimension.startswith("v"):
            refer_dimension = pdf_info.page_size[1]  # height
        else:
            refer_dimension = pdf_info.page_size[0]  # width

        pt_per_square_s.append(refer_dimension / square_amount)

    # Average the hints for different dimensions and round.
    pt_per_square = round(statistics.mean(pt_per_square_s), 1)

    scale_by = round(target_pt_per_square / pt_per_square, 1)

    next_dim_width, next_dim_height = (
        math.ceil(pdf_info.page_size[0] * scale_by),
        math.ceil(pdf_info.page_size[1] * scale_by),
    )

    page_size_name = (
        "usletterlandscape"
        if pdf_info.page_size[0] > pdf_info.page_size[1]
        else "usletterportrait"
    )
    page_width, page_height = _PAGE_NAME_SIZES[page_size_name]

    print(f"info: expected print page layout: {page_size_name}")

    n_h_pages = math.ceil(next_dim_width / page_width)
    n_v_pages = math.ceil(next_dim_height / page_height)

    with tempfile.TemporaryDirectory() as tmpdir:
        scaled_file_name = os.path.join(tmpdir, "scaled.pdf")

        await _scale_page(input, scaled_file_name, scale_by, scale_by)
        await _chop_page(scaled_file_name, output, n_h_pages, n_v_pages)


_SIZE_HINT_RE = re.compile(r"^([0-9]+(\.[0-9]+)?)(vertical|horizontal|v|h)$")


def main() -> None:
    """
    Parse Arguments - Drive Splitting.
    """

    def _parse_size_hint(value: str) -> SizeHint:
        match = _SIZE_HINT_RE.match(value)
        if match is None:
            raise ValueError("size hint must end with v|h|vertical|horizontal")

        float_part = match[1]
        postfix_part = match[3]

        return (float(float_part), postfix_part)  # ty: ignore[invalid-return-type]

    parser = argparse.ArgumentParser()
    parser.add_argument("input", help="the pdf file to scale and slice")
    parser.add_argument("-o", "--output", help="the output file", required=True)
    parser.add_argument(
        "-p", "--in-per-square", help="inches per square", type=float, required=True
    )
    parser.add_argument(
        "-s",
        "--square-hint",
        action="append",
        help="original size hint",
        required=True,
        type=_parse_size_hint,
    )
    args = parser.parse_args()

    asyncio.run(run(args.input, args.output, args.square_hint, args.in_per_square))


if __name__ == "__main__":
    main()
