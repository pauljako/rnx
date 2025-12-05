{
  description = "Overlay rodeo packages on top of NixOS";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.11";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    {
      self,
      nixpkgs,
      flake-utils,
    }:
    flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = import nixpkgs { inherit system; };

        python = pkgs.python3;

        pname = "rodeonix";

        rodeonix = python.pkgs.buildPythonApplication {
          src = pkgs.lib.cleanSource ./.;

          name = pname;

          format = "pyproject";

          propagatedBuildInputs = with python.pkgs; [
            pip
            setuptools
          ];

          postPatch = ''
            substituteInPlace ${pname}/main.py \
            --replace-fail '/run/current-system/sw/bin/go' '${pkgs.go}/bin/go'
            substituteInPlace ${pname}/main.py \
            --replace-fail '/run/current-system/sw/bin/git' '${pkgs.git}/bin/git'
            substituteInPlace ${pname}/main.py \
            --replace-fail '/run/current-system/sw/bin/mount' '${pkgs.util-linux}/bin/mount'
            substituteInPlace ${pname}/main.py \
            --replace-fail '/run/current-system/sw/bin/chroot' '${pkgs.coreutils}/bin/chroot'
            substituteInPlace ${pname}/main.py \
            --replace-fail '/run/current-system/sw/bin/nix' '${pkgs.nix}/bin/nix'
          '';
        };
      in
      {
        packages.default = rodeonix;
        packages.rodeonix = rodeonix;
      }
    );
}
