"""
Use GhostScript to optimize a PDF.

System Dependencies:
- gs
"""

import enum
import asyncio
import argparse


@enum.unique
class PdfVersion(enum.Enum):
    v1_4 = "1.4"
    v1_5 = "1.5"
    v1_7 = "1.7"


@enum.unique
class DistillConfiguration(enum.Enum):
    SCREEN = "screen"
    EBOOK = "ebook"
    PRINTER = "printer"
    PREPRESS = "prepress"
    DEFAULT = "default"


async def run(
    input: str,
    output: str,
    pdf_settings: DistillConfiguration,
    compatibility_level: PdfVersion,
) -> None:
    """
    Use GhostScript to optimize the page.
    """

    command = [
        "gs",
        "-sDEVICE=pdfwrite",
        f"-dCompatibilityLevel={compatibility_level.value}",
        f"-dPDFSETTINGS=/{pdf_settings.value}",
        "-dNOPAUSE",
        "-dQUIET",
        "-dBATCH",
        f"-sOutputFile={output}",
        input,
    ]

    process = await asyncio.create_subprocess_shell(
        " ".join(command),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await process.wait()

    if process.returncode is not None and process.returncode != 0:
        raise RuntimeError(f"cpdf returned {process.returncode}")


def main() -> None:
    """
    Parse Arguments - Drive Splitting.
    """

    parser = argparse.ArgumentParser()
    parser.add_argument("input", help="the pdf file to optimize")
    parser.add_argument("-o", "--output", help="the output file", required=True)
    parser.add_argument(
        "-c",
        "--compat-level",
        help="pdf compatibility level (default %(default)s)",
        type=PdfVersion,
        default="1.4",
    )
    parser.add_argument(
        "-d",
        "--distill",
        help="gs distill configuration (default %(default)s)",
        type=DistillConfiguration,
        default="ebook",
    )
    args = parser.parse_args()

    asyncio.run(run(args.input, args.output, args.distill, args.compat_level))


if __name__ == "__main__":
    main()
