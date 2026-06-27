{
  pkgs ? import <nixpkgs> { },
}:

pkgs.mkShellNoCC {
  packages = with pkgs; [
    # *.md
    prettier

    # shell.nix
    nixfmt
  ];
}
