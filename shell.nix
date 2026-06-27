{
  pkgs ? import <nixpkgs> { },
}:

pkgs.mkShellNoCC {
  packages = with pkgs; [
    # *.md
    prettier

    # shell.nix
    nixfmt

    # *.py
    python314Packages.uv
    python314Packages.ty
    python314Packages.ruff
  ];
}
