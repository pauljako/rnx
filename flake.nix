{
  inputs = {
    systems.url = "github:nix-systems/default-linux";
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.11";
    flake-utils.url = "github:numtide/flake-utils";
    flake-utils.inputs.systems.follows = "systems";
  };
  outputs = {
    self,
    nixpkgs,
    flake-utils,
    ...
  }:
    flake-utils.lib.eachDefaultSystem (system: let
      pkgs = import nixpkgs {inherit system;};
      sampleOverlay = {
        # This is a sample overlay providing basic packages. NOTE: Because of NixOS's weird Library Loader, we still need our own version of glibc.
        nix-packages = with pkgs; [bash coreutils];
      };
      rnx = pkgs.buildGoModule {
        name = "rnx";
        vendorHash = null;
        src = pkgs.lib.cleanSource ./.;
        postPatch = ''
          substituteInPlace nix/nix.go \
          --replace-fail '/run/current-system/sw/bin/nix-store' '${pkgs.nix}/bin/nix-store'
          substituteInPlace nix/nix.go \
          --replace-fail '/run/current-system/sw/bin/nix' '${pkgs.nix}/bin/nix'
        '';
      };
    in {
      overlayConfigurations.default = sampleOverlay;
      packages.rnx = rnx;
      packages.default = rnx;
    });
}
