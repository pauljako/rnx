{
  description = "Overlay rodeo packages on top of NixOS";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.11";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = {
    self,
    nixpkgs,
    flake-utils,
  }:
    flake-utils.lib.eachDefaultSystem (
      system: let
        pkgs = import nixpkgs {inherit system;};

        python = pkgs.python3;

        pname = "rodeonix";

        rodeo-pkg = pkgs.buildGoModule {
          name = "rodeo-pkg";
          version = "0.2.0";
          src = pkgs.fetchFromGitea {
            domain = "git.pauljako.de";
            repo = "rodeo-pkg";
            owner = "rodeo";
            rev = "v0.2.0";
            sha256 = "sha256-2yra0V0EeOWovjaf+LCwJkBNUrm2TG8CqkyMmDJDTdE=";
          };
          vendorHash = "sha256-kIxI1T+yBX4EeAKImJbpDrF9ZZFcXnk6sagBYFR2Kg8=";
        };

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
            substituteInPlace ${pname}/main.py \
            --replace-fail '/run/current-system/sw/bin/rodeo-pkg' '${rodeo-pkg}/bin/rodeo-pkg'
          '';

          postInstall = ''
            wrapProgram $out/bin/rodeonix \
              --run "exec ${pkgs.util-linux}/bin/unshare --mount $out/bin/.rodeonix-wrapped \"\$@\""
          '';
        };
      in {
        packages.default = rodeonix;
        packages.rodeonix = rodeonix;
        packages.rodeo-pkg = rodeo-pkg;
      }
    );
}
